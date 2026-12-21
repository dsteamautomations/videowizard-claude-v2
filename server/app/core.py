"""The ledger and gatekeeper: runs, next, output, revise, decide, close, adopt, defects.

Every function takes an open psycopg connection (one transaction per request) and the signed-in user.
Writes on a run are serialised with an advisory lock so `next` is computed on a consistent view.
"""
import hashlib
import json
from datetime import datetime
from uuid import UUID

from psycopg.errors import QueryCanceled
from psycopg.types.json import Json

from .config import settings
from .db import stage_table
from .errors import Problem

UNIT_NONE = ''  # attempts primary key cannot hold NULL


def jsonable(value):
    """Plain JSON types only: datetimes as ISO-8601 with Z, UUIDs as strings. Used for responses and receipts."""
    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, datetime):
        return value.isoformat().replace('+00:00', 'Z')
    if isinstance(value, UUID):
        return str(value)
    return value


# ---------- receipts (idempotency) ----------

def fingerprint(body):
    return hashlib.sha256(json.dumps({k: v for k, v in body.items() if k != 'request_id'}, sort_keys=True, default=str).encode()).hexdigest()


def with_receipt(conn, user, body, fn):
    """Run fn() once per (user, request_id). Same body again → stored response; different body → REQUEST_CONFLICT."""
    fp = fingerprint(body)
    conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', (user['id'] + ':' + body['request_id'],))
    prior = conn.execute('select fingerprint, status, response from vw2_receipts where user_id=%s and request_id=%s',
                         (user['id'], body['request_id'])).fetchone()
    if prior:
        if prior['fingerprint'] != fp:
            raise Problem(409, 'REQUEST_CONFLICT', 'This request id was already used for different work. Use a new request id.')
        return prior['status'], prior['response']
    status, response = fn()
    response = jsonable(response)
    conn.execute('insert into vw2_receipts(user_id, request_id, fingerprint, status, response) values (%s,%s,%s,%s,%s)',
                 (user['id'], body['request_id'], fp, status, Json(response)))
    return status, response


PROCEDURE_KEYS = ('name', 'prompt', 'direction_prompt', 'steps', 'output_shape', 'output_file', 'needs_acceptance', 'paid', 'per_unit', 'cap')   # what the procedure route serves the plugin (every prompt of a stage)


# ---------- runs ----------

def resolve_client(client, rows=None):
    """Exactly one Active directory client by id or exact name, trade name or legal name (case-insensitive); otherwise refuse with candidates."""
    if rows is None:
        from .auth import client_directory
        rows = client_directory()
    term = (client or '').strip().lower()
    matches = [r for r in rows if term and (r['client_id'].lower() == term or r['client_name'].lower() == term
                                            or term in [x.lower() for x in r.get('dba_names') or []] or (r.get('company_legal_name') or '').lower() == term)]   # design/50 D
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise Problem(422, 'CLIENT_UNKNOWN', 'That name belongs to more than one Active client; ask the operator which one.', candidates=[r['client_name'] for r in matches][:10], ambiguous=True)
    containing = [r for r in rows if term and term in r['client_name'].lower()]
    if len(containing) == 1 and not matches:  # design/34 1.17: a partial name that fits exactly one Active client resolves to it
        return containing[0]
    candidates = [r['client_name'] for r in containing][:10]
    raise Problem(422, 'CLIENT_UNKNOWN', 'The client must be one Active client of the directory; ask the operator which one.', candidates=candidates, ambiguous=len(matches) > 1)


def client_runs(conn, client_id, limit=20):
    """Earlier runs for a client, any owner, newest first: code and title only (design/36 1.5, shown at intake)."""
    rows = conn.execute('select code, title from vw2_runs where client_id=%s order by created_at desc limit %s', (client_id, limit)).fetchall()
    return [{'code': r['code'], 'title': r['title']} for r in rows if r['title']]


def last_brief(conn, client_id):
    """What the client said at their latest brief, any owner (design/37 2.2): production values, answers, and the question texts from
    brief.json in storage when it can be read. None when the client has no brief yet. Shown as recommendations, never as answers."""
    row = conn.execute('''select r.code, o.summary, o.files from vw2_stage_outputs o join vw2_runs r on r.id = o.run_id
                          where r.client_id=%s and o.stage='brief' and o.unit is null and not o.stale order by o.created_at desc limit 1''', (client_id,)).fetchone()
    if not row:
        return None
    summary = row['summary'] or {}
    questions = []
    ref = next((f for f in (row['files'] or []) if f.get('name') == 'brief.json' and f.get('key')), None)
    if ref:
        try:
            from .storage import storage
            doc = json.loads(storage().get(ref['key']).decode('utf-8'))
            questions = [{'id': q.get('id'), 'question': q.get('question')} for q in doc.get('questions') or [] if isinstance(q, dict) and q.get('id')]
        except Exception:  # noqa: BLE001  the question texts are a convenience; a storage hiccup must never block a start
            questions = []
    return {'run': row['code'], 'production': summary.get('production') or {}, 'answers': summary.get('answers') or {}, 'questions': questions}


def last_voice(conn, client_id):
    """The client's narrator last time (design/39 4.2): from the most recent run with a current voice output. None when there is none."""
    row = conn.execute('''select r.code, o.summary from vw2_stage_outputs o join vw2_runs r on r.id = o.run_id
                          where r.client_id=%s and o.stage='voice' and o.unit is null and not o.stale order by o.created_at desc limit 1''', (client_id,)).fetchone()
    if not row:
        return None
    s = row['summary'] or {}
    return {'run': row['code'], 'voice_id': s.get('voice_id'), 'name': s.get('name'), 'model_id': s.get('model_id'), 'settings': s.get('settings') or {},
            'choice_note': s.get('choice_note') or ''}


def library_chapters(conn, client_id, limit=8):
    """SK, 23 Nov 2026 (VW-25): the chapter names the client's stored footage carries: the chapters of the briefs of the films whose clips are in
    the client's library, newest first. The brief reuses a name when a chapter of the new film means the same, so a stored study fits the new
    film by chapter. [] for a client with no library."""
    if not client_id:
        return []
    rows = conn.execute("""select r.code, o.summary->'production'->'process_stages' as chapters from vw2_stage_outputs o join vw2_runs r on r.id = o.run_id
                           where r.client_id=%s and o.stage='brief' and o.unit is null and not o.stale
                             and exists (select 1 from vw2_library l where l.client_id = r.client_id and l.films @> to_jsonb(r.code))
                           order by o.created_at desc limit %s""", (client_id, limit)).fetchall()
    return [{'run': r['code'], 'chapters': list(r['chapters'])} for r in rows if r['chapters']]


def last_category(conn, client_id):
    """design/192 (intake 2): the category this client's newest film recorded, to recommend at intake; None when no film of theirs recorded one."""
    row = conn.execute("select film->'category'->>'value' as category from vw2_runs where client_id=%s and film->'category'->>'value' is not null "
                       'order by created_at desc limit 1', (client_id,)).fetchone()
    return row['category'] if row else None


def client_rules(conn, client_id):
    """Rules learned from master rejections for this client (design/37 2.3)."""
    rows = conn.execute('select rule, source_run, created_at from vw2_client_rules where client_id=%s order by id', (client_id or '',)).fetchall()
    return [{'rule': r['rule'], 'source_run': r['source_run'], 'at': str(r['created_at'])} for r in rows]


def analysis_waivers(conn, run):
    """Risk flags the operator waived for this run: from the latest analysis job's policy (on the job row after start; in the stored
    request after a re-solve)."""
    row = conn.execute("select request from vw2_jobs where run_id=%s and stage='analysis' and request->>'kind' = 'analysis' order by created_at desc limit 1",
                       (run['id'],)).fetchone()
    if not row:
        return []
    req = row['request'] or {}
    policy = req.get('policy')
    if policy is None and req.get('request_key'):
        try:
            from .storage import storage
            policy = json.loads(storage().get(req['request_key']).decode('utf-8')).get('policy') or {}
        except Exception:  # noqa: BLE001
            policy = {}
    return [str(w) for w in (policy or {}).get('waived_risk_flags') or []]


def effective_rules(conn, run, outputs):
    """One answer for every stage that applies rules (design/37 2.7): the brief's rules minus the waived flags (matched inside the rule text,
    as the solver matches flags), plus the rules learned for the client. Before analysis there are no waivers."""
    brief_o = next((o for o in outputs if o['stage'] == 'brief' and o['unit'] is None), None)
    production = ((brief_o['summary'] if brief_o else None) or {}).get('production') or {}
    brief_rules = [str(r) for r in production.get('brand_and_safety_rules') or []]
    waived = analysis_waivers(conn, run)
    brief_effective = [r for r in brief_rules if not any(w and w.lower() in r.lower() for w in waived)]
    learned = client_rules(conn, run.get('client_id') or '')
    return {'brief_rules': brief_rules, 'waived_flags': waived, 'brief_effective': brief_effective, 'learned': learned,
            'effective': brief_effective + [l['rule'] for l in learned]}


LANGUAGE_PROCEDURE = 'language'   # the procedure version of a language run (language.PROCEDURE; kept here so core imports nothing of it)
RETIRED_VERSIONS = {'1': 'procedure version 1 is retired; new films use version 3', '2': 'procedure version 2 is retired; new films use version 3'}   # design/35 Old ways 1, 2


def refuse_retired(version):
    if str(version) in RETIRED_VERSIONS:
        raise Problem(409, 'VERSION_RETIRED', RETIRED_VERSIONS[str(version)])


def create_run(conn, user, title, client, version, image_provider, drawn_route='motion'):   # design/126 ST1: no default picture AI; design/130: the drawn route
    version = version or settings().DEFAULT_PROCEDURE_VERSION
    refuse_retired(version)
    if str(version) == LANGUAGE_PROCEDURE:
        raise Problem(409, 'NOT_ALLOWED', 'The language procedure is for a language version of a film: `vw convert --source <VW-n> --language <name>` makes one.')
    if stage_table(version) is None:
        raise Problem(404, 'VERSION_UNKNOWN', f'Procedure version {version!r} is not published.')
    chosen = resolve_client(client)
    return conn.execute('insert into vw2_runs(title, client, client_id, owner_id, owner_name, procedure_version, image_provider, drawn_route) values (%s,%s,%s,%s,%s,%s,%s,%s) returning *',   # design/120, design/130: chosen once, never changed
                        (title or '', chosen['client_name'], chosen['client_id'], user['id'], user['name'], version, image_provider, drawn_route)).fetchone()


def is_admin(user):
    return user['role'] == 'Admin'


SHOT_LINE = 'holds shot: '   # release 3, C6: the shot a defect names is the first line of its log excerpt (no new column; a row without it names no shot)


def defect_shot(row):
    """The shot an open defect names, '' when it names none (a row of the older server, a defect about a step)."""
    first = str(row.get('log_excerpt') or '').split('\n', 1)[0]
    return first[len(SHOT_LINE):].strip() if first.startswith(SHOT_LINE) else ''


STEP_LINE = 'holds step: '   # the critic's point 6 on release 3: a defect filed under the scope rule with no shot says so; a row without either line is older


def open_defect_rows(conn, run_id):
    """Release 3, C6: the run's open defects with what each holds: its shot, else its step. A row written before the scope rule (no "holds" line
    first in its log excerpt) holds every step, as it did when it was filed (the critic's point 6)."""
    rows = conn.execute("select id, stage, log_excerpt from vw2_defects where run_id=%s and status='open' order by id", (run_id,)).fetchall()
    step = lambda r: r.get('stage') and str(r.get('log_excerpt') or '').startswith(STEP_LINE)
    return [{'defect': r['id'], **({'shot': defect_shot(r)} if defect_shot(r) else {'stage': r['stage']} if step(r) else {})} for r in rows]


def open_defects(conn, run_id):
    return [d['defect'] for d in open_defect_rows(conn, run_id)]


def holds(defects, stage=None, shots=()):
    """Release 3, C6 (SK, 20 Nov 2026: "Block only what it names"): the open defects that hold a write. A defect that names a shot holds the
    writes that name that shot; one that names a step holds the writes of that step, and a write that states no step; a row with neither
    (the older server) holds every write. `chain`: the shot and the drawings that continue from it (visuals_stage.held_chain), when known."""
    stages = stage if isinstance(stage, tuple) else (stage,) if stage else ()
    return [d for d in defects if (any(s in shots for s in d.get('chain') or [d['shot']]) if d.get('shot') else not d.get('stage') or not stages or d['stage'] in stages)]


def holding(nxt, stage):
    """The defects that close a step's page: those that hold the whole step, never one about a single shot."""
    return [d['defect'] for d in holds([d for d in nxt.get('held') or [] if not d.get('shot')], stage)]


def try_lock(conn, run_id):
    """design/92: the run's lock if it is free right now, never waiting; a read that gets it may repair the session, one that does not answers as is."""
    row = conn.execute('select pg_try_advisory_xact_lock(hashtextextended(%s, 0)) as got', ('run:' + str(run_id),)).fetchone()
    return bool(row and row['got'])


RUN_BUSY = ('The server is still saving an earlier request for this film (a Send with many answers can take a few minutes), so this one was not done. '
            'Nothing is lost and this is not a defect: wait a minute, then do the same thing again.')   # defect 106


def load_run(conn, user, run_id, lock=False, stage=None, shots=()):
    row = conn.execute('select * from vw2_runs where id = %s', (run_id,)).fetchone()
    if not row:   # SK, 23 Nov 2026: every signed-in member of the application opens every film (sign-in admits members only); before, its owner and Admins
        raise Problem(404, 'NOT_FOUND', 'Run not found.')
    if lock:
        try:
            conn.execute('select pg_advisory_xact_lock(hashtextextended(%s, 0))', ('run:' + str(run_id),))
        except QueryCanceled:   # defect 106: the database stops a wait at its statement timeout (2 minutes); nothing of this call was done
            raise Problem(409, 'RUN_BUSY', RUN_BUSY) from None
        need_free(open_defect_rows(conn, run_id), stage, shots)   # design/48 O.2; release 3, C6: a write waits for the builder only when an open defect holds it
    return row


def need_free(defects, stage=None, shots=()):
    """The refusal of a write an open defect holds (load_run, and visuals_stage.need_free for a write that acts on a shot)."""
    opened = holds(defects, stage, shots)
    if opened:
        raise Problem(409, 'DEFECT_OPEN', defect_open(opened[0], shots), defect=opened[0]['defect'], defects=[d['defect'] for d in opened],
                      holds={k: opened[0][k] for k in ('shot', 'stage') if opened[0].get(k)})


DEFECT_OPEN = ('defect {n} is open on this run and holds {what}; the builder resolves it, then the run continues. Do not send this call again now: tell the operator, and '
               'send it once the builder says the defect is fixed.')   # fix set M6 (19 Nov 2026): the refusal ends with the next step; release 3, C6: and says what it holds
DEFECT_OPEN_SHOT = ('defect {n} is open on this run and holds shot {shot} only; the rest of the run goes on. Do not send this call again now: tell the operator, go on with '
                    'the other shots, and send it once the builder says the defect is fixed.')
DEFECT_OPEN_CHAIN = ('defect {n} is open on this run and holds shot {shot}; {via} continues from it and waits for it too, and the rest of the run goes on. Do not send this '
                     'call again now: tell the operator, go on with the other shots, and send it once the builder says the defect is fixed.')   # the critic's point 2 on release 3


def defect_open(d, shots=()):
    via = next((s for s in shots if s != d.get('shot') and s in (d.get('chain') or ())), '') if d.get('shot') and d['shot'] not in shots else ''
    if via:
        return DEFECT_OPEN_CHAIN.format(n=d['defect'], shot=d['shot'], via=via)
    if d.get('shot'):
        return DEFECT_OPEN_SHOT.format(n=d['defect'], shot=d['shot'])
    return DEFECT_OPEN.format(n=d['defect'], what=f"the {d['stage']} step" if d.get('stage') else 'every step')


def list_runs(conn, user):
    sql = "select id, code, title, client, owner_id, owner_name, procedure_version, image_provider, drawn_route, status, created_at, closed_at, film->'language_of' as language_of, film->'dropped' is not null as dropped from vw2_runs"   # design/192: `vw last`
    rows = conn.execute(sql + ' order by created_at desc limit 200').fetchall()   # SK, 23 Nov 2026: every member sees every film; `vw last` picks the member's own by owner_id
    links = conn.execute("select id, code, status, film->'language_of' as language_of, film->'dropped' is not null as dropped from vw2_runs where film->'language_of' is not null order by created_at").fetchall()
    return with_languages(rows, links)   # review set 2 (A3): every language run is asked for, so a version older than the 200 newest is still named on its film


def family(of, languages, dropped=False):
    """Review set 2 (A3): the words that link a film and its language versions, as both front ends show them; '' for a film that has none."""
    if of:
        return f"This is the {of['name']} version of {of['code']}{', dropped' if dropped else ''}."
    return ('Language versions of this film: ' + ', '.join(f"{v['code']} {v['language']} ({v['status']})" for v in languages) + '.') if languages else ''


def with_languages(rows, links=None):
    """SK, 1 Dec 2026: a film names its language versions and a language version names its source (`language_of`), wherever films are listed.
    `links`: the language runs to read the versions from (every one of them, from `list_runs`); the rows themselves when not given."""
    made = {}
    for r in rows if links is None else links:
        of = r.get('language_of')
        if of:
            made.setdefault(of['run_id'], []).append({'code': r['code'], 'language': of['name'], 'status': 'dropped' if r.get('dropped') else r.get('status')})   # review set 1 (A-F3)
    out = [{**r, 'languages': made.get(str(r['id'])) or []} for r in rows]
    return [{**r, **({'family': words} if words else {})} for r in out for words in [family(r.get('language_of'), r['languages'], r.get('dropped'))]]   # ponytail: read from the 200 newest runs listed; a version older than that is named on the film's own view (`languages_of`)


def languages_of(conn, run_id):
    rows = conn.execute("select code, case when film->'dropped' is not null then 'dropped' else status end as status, film->'language_of'->>'name' as language from vw2_runs where film->'language_of'->>'run_id' = %s order by created_at", (str(run_id),)).fetchall()
    return [{'code': r['code'], 'language': r['language'], 'status': r['status']} for r in rows]


def current_outputs(conn, run_id):
    return conn.execute('select * from vw2_stage_outputs where run_id=%s and not stale order by created_at', (run_id,)).fetchall()


def attempts_for(conn, run_id):
    return {(r['stage'], r['unit']): r for r in conn.execute('select * from vw2_attempts where run_id=%s', (run_id,))}


# ---------- next ----------

FOOTAGE_MARKS = {'own': '[footage]', 'none': '[no footage]'}


def for_footage(value, kind):
    """SK, 23 Nov 2026 (films with no camera footage): the instruction text as one kind of film reads it. A line that starts `[footage]` is for a
    film with camera footage of its own, a line that starts `[no footage]` for a film without, a line with no mark for every film; the mark is
    never shown. A step (a list entry) with nothing left is dropped. Modelled on `library.for_category`; the stored text is not changed."""
    if kind not in FOOTAGE_MARKS:
        raise ValueError(f'footage is own or none, not {kind!r}')
    if isinstance(value, dict):
        return {k: for_footage(v, kind) for k, v in value.items()}
    if isinstance(value, list):
        return [v for v in (for_footage(x, kind) for x in value) if v != '']
    if not isinstance(value, str) or '[' not in value:
        return value
    out = []
    for line in value.splitlines(keepends=True):
        mark = next((m for m in FOOTAGE_MARKS.values() if line.lstrip().startswith(m)), None)
        if not mark:
            out.append(line)
        elif mark == FOOTAGE_MARKS[kind]:
            out.append(line.replace(mark, '', 1).lstrip(' '))
    return ''.join(out)


def footage_of(run):
    """'none' for a film whose operator said it has no camera footage of its own; 'own' for every other film, those from before the question too."""
    return (((run or {}).get('film') or {}).get('footage') or {}).get('value') or 'own'


def _stage(stages, name, footage='own', current=None):
    st = next((s for s in stages if s['name'] == name), None)
    if not st:
        listed = ', '.join(s['name'] for s in stages)
        now = current() if callable(current) else current
        at = f' This run is at {now!r}.' if now else ''
        raise Problem(422, 'UNKNOWN_STAGE', f'Stage {name!r} is not in this procedure version. Its stages: {listed}.{at}')
    return for_footage(st, footage)


def procedure_for(run, name, current=None):
    """The stage as this run reads it: every reader of instruction text for a run (the procedure route, the first-cut package, the visuals package) goes through here."""
    st = _stage(stage_table(run['procedure_version']), name, footage_of(run), current=current)
    line = routes_line(run)   # SK, 2 Dec 2026 (allowed routes): one generated line, not marks on every line
    return {**st, 'prompt': line + '\n\n' + st['prompt']} if line and isinstance(st.get('prompt'), str) else st


def routes_line(run):
    """The one line a film whose operator ticked fewer than all four ways reads first at every step; '' otherwise (as every film before)."""
    from . import film
    ticked = film.routes(run)
    if ticked == film.ROUTES:
        return ''
    return (f"This film uses only: {film.routes_said(run)} (route codes: {', '.join(ticked)}), as the operator ticked after intake"
            + (', with its camera footage where it has some' if footage_of(run) == 'own' else '') + '. Plan nothing else; advice below that names another way does not apply to this film.')


def declared_units(outputs, stage_name):
    """Units for a per-unit stage are declared by an earlier output's summary.units[stage]; latest declaration wins."""
    units = None
    for o in outputs:
        declared = (o['summary'].get('units') or {}).get(stage_name)
        if isinstance(declared, list):
            units = [str(u) for u in declared]
    return units


def paid_line(run, paid):
    """Defect 34: the visuals step's paid line names the run's own picture AI (design/120: chosen at creation, openai before the choice)."""
    if paid and 'openai-images' in paid and (run.get('image_provider') or 'openai') == 'gemini':
        return paid.replace('openai-images', 'gemini-images')
    return paid


def compute_next(run, stages, outputs, attempts):
    base = {'run_id': str(run['id']), 'code': run['code'], 'version': run['procedure_version'], 'active_machine': run['active_machine']}
    if run['status'] == 'closed':
        return {**base, 'stage': None, 'actor': 'none', 'allowed': ['view']}
    done = {(o['stage'], o['unit']) for o in outputs}
    for st in stages:
        units = declared_units(outputs, st['name']) if st['per_unit'] else None
        if st['per_unit'] and units == []:
            continue  # declared empty: nothing to do in this stage
        candidates = units if units else [None]
        open_units = [u for u in candidates if (st['name'], u) not in done]
        if not open_units:
            continue
        rows = [attempts.get((st['name'], u or UNIT_NONE)) for u in open_units]
        blocked = any(r and r['blocked'] for r in rows)
        info = {**base, 'stage': st['name'], 'needs_acceptance': st['needs_acceptance'], 'paid': paid_line(run, st['paid']), 'cap': st['cap'],
                'attempts': max((r['count'] for r in rows if r), default=0),
                'actor': 'operator_decision' if blocked else 'operator',
                'allowed': (['decide'] if blocked else ['output']) + ['view', 'revise', 'defect', 'adopt']}
        if st['per_unit']:
            info['units_open'] = open_units if units else []
            info['units_declared'] = units is not None
        if blocked:
            info['options'] = ['retry', 'revise', 'defect', 'stop']
        return info
    return {**base, 'stage': None, 'actor': 'operator', 'allowed': ['close', 'view', 'revise', 'defect', 'adopt']}


def acceptance_quote(stage, quote, user):
    """design/98 W2: the voice stage records without the operator's words (their choice is the record); every other stage keeps the rule."""
    quote = str(quote or '').strip()
    return quote or (f"Chosen as final in chat by {user.get('name') or user.get('id')}" if stage == 'voice' else '')


MASCOT_AFTER = (' After them comes the mascot step: every film is asked once whether it has a mascot. When the operator asks about the mascot, say so; '
                'run `vw mascot start` once the overlays are settled.')


def next_for(conn, run):
    outputs = current_outputs(conn, run['id'])
    nxt = compute_next(run, stage_table(run['procedure_version']), outputs, attempts_for(conn, run['id']))
    held = open_defect_rows(conn, run['id'])
    nxt = {**nxt, 'open_defects': [d['defect'] for d in held], 'held': held}   # design/48 O.2; release 3, C6: `held` says what each one holds
    if nxt.get('stage') in ('assembly', 'delivery'):   # handover (11 Nov 2026): what is done inside the stage and the one next thing to do
        try:
            from .stage3 import assembly
            from .storage import storage
            try:
                session = assembly.session_of(storage(), run)
                assembly._refresh(conn, session)   # read only: the session is not saved here
            except Problem:
                session = None   # nothing prepared or bundled yet
            is_lang = bool((run.get('film') or {}).get('language_of'))
            if is_lang:   # SK, 1 Dec 2026: a language run's recorded language film is its film
                from . import language
                outputs = language.as_film(outputs)
            mw = '' if is_lang else None
            if not is_lang and (session or {}).get('current'):
                from . import music
                mw = music.gate(conn, storage(), run)
            nxt['stage3'] = assembly.progress(session, outputs, assembly.overlay_marks(storage(), run), music_wait=mw)
        except Exception:   # the report never blocks `next`, which every stage 3 write reads first
            nxt['stage3'] = None
    if nxt.get('stage') == 'assembly':   # SK, 28 Nov 2026: the open text overlays step is named here too
        try:
            from . import overlay_stage
            from .storage import storage
            from . import mascot_stage
            line = overlay_stage.first_line(storage(), run)
            if line:   # hotfix of 2 Dec 2026 (VW-26): the mascot is named while the overlays are still open, so an operator who asks about it is not told there is none
                try:
                    line += MASCOT_AFTER if mascot_stage.first_line(storage(), run) else ''
                except Exception:   # noqa: BLE001  the overlays line stands without it
                    pass
            else:
                line = mascot_stage.first_line(storage(), run)   # the mascot (1 Dec 2026) comes after the overlays
            if line:
                nxt['do_first'] = line
        except Exception:   # noqa: BLE001  the line never blocks `next`
            pass
    if nxt.get('stage') == 'language':   # SK, 1 Dec 2026: a language run; the one next thing inside its first stage, as the server says it
        try:
            from . import language
            from .storage import storage
            nxt['do_first'] = language.standing(conn, storage(), run)
        except Problem as e:
            nxt['do_first'] = e.message   # the source film cannot be read: said here, the step itself refuses the same way
        except Exception:   # noqa: BLE001  the line never blocks `next`
            pass
    if nxt.get('stage') == 'voice':   # design/52 B: what the voices page holds (pick, narrations, direction, final)
        try:
            from . import voices
            from .storage import storage
            nxt['voice_page'] = {**voices.page_summary(storage(), run), 'final': False}   # design/194: while voice is the next stage no narration is the final (after a reopen the page's old mark is stale)
        except Problem:
            nxt['voice_page'] = None
    try:   # review set 2 (A3): wherever a run is named, a film names its language versions and a language version its source
        of = (run.get('film') or {}).get('language_of')
        words = family(of, [] if of else languages_of(conn, run['id']), bool((run.get('film') or {}).get('dropped')))
        if words:
            nxt['family'] = words
    except Exception:   # noqa: BLE001  the line never blocks `next`
        pass
    return nxt


# ---------- output ----------

def _bump_attempt(run_id, stage, unit, cap):
    """Record a failed attempt in its own transaction (the request transaction is rolled back)."""
    from .db import connect
    with connect() as conn:
        conn.execute('''insert into vw2_attempts(run_id, stage, unit, count, blocked) values (%s,%s,%s,1, 1 >= %s)
                        on conflict (run_id, stage, unit) do update set count = vw2_attempts.count + 1, blocked = vw2_attempts.count + 1 >= %s''',
                     (run_id, stage, unit or UNIT_NONE, cap, cap))


def _needs_decision(nxt):
    raise Problem(409, 'NEEDS_USER_DECISION', 'This step failed repeatedly. Ask the operator how to proceed.', options=nxt.get('options', []), next=nxt)


def output(conn, user, run, body):
    """Commit a stage output. Validation failures count as attempts; a wrong stage does not."""
    if run['status'] == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is closed.')
    stages = stage_table(run['procedure_version'])
    st = _stage(stages, body['stage'], current=lambda: next_for(conn, run).get('stage'))
    outputs, attempts = current_outputs(conn, run['id']), attempts_for(conn, run['id'])   # read once; next is computed from these rows (design/37 2.9)
    nxt = compute_next(run, stages, outputs, attempts)
    unit = body.get('unit')
    if nxt['stage'] != st['name']:
        raise Problem(409, 'NOT_ALLOWED', f"The next step is {nxt['stage']!r}, not {st['name']!r}.", next=nxt)
    if st['per_unit'] and nxt['units_declared']:
        if unit is None or unit not in declared_units(outputs, st['name']):
            raise Problem(422, 'UNKNOWN_UNIT', 'This unit was not declared for this stage.', units_open=nxt['units_open'])
        if unit not in nxt['units_open']:
            raise Problem(409, 'NOT_ALLOWED', 'This unit already has an output. Use revise to redo it.', next=nxt)
    else:
        unit = None
    if nxt['actor'] == 'operator_decision':
        _needs_decision(nxt)
    if st['name'] == 'brief':   # design/137: no default category; the brief waits for the operator's choice
        from . import film
        film.need_category(run)
    try:
        quote = acceptance_quote(st['name'], body.get('accepted_quote'), user)
        if st['needs_acceptance'] and not quote:
            raise Problem(422, 'ACCEPTANCE_REQUIRED', "Ask the operator to approve this stage and pass their reply verbatim as accepted_quote.")
        if len(quote) > settings().MAX_QUOTE_CHARS:
            raise Problem(422, 'QUOTE_TOO_LONG', 'accepted_quote must be short: the operator reply, not the content.')
        files = body.get('files') or []
        if st['requires_files'] and not files:
            raise Problem(422, 'FILES_REQUIRED', 'This stage must record at least one file.')
        stored = [f for f in files if f.get('location') == 'storage']
        if stored:
            from .files import received
            ok = received(conn, run['id'], [f['key'] for f in stored])
            missing = [f['name'] for f in stored if f['key'] not in ok]
            if missing:
                raise Problem(422, 'FILE_NOT_RECEIVED', 'Upload these files and get receipts before recording the output.', files=missing)
            for f in stored:
                f['receipt'] = True
    except Problem:
        conn.rollback()
        _bump_attempt(run['id'], st['name'], unit, st['cap'])
        raise
    summary = body.get('summary') or {}
    row = conn.execute('''insert into vw2_stage_outputs(run_id, stage, unit, version, files, summary, cost_cents, accepted_by, accepted_at, accepted_quote)
                          values (%s,%s,%s,%s,%s,%s,%s,%s, case when %s then now() end, %s) returning *''',
                       (run['id'], st['name'], unit, run['procedure_version'], Json(files), Json(summary), summary.get('cost_cents'),
                        user['id'] if quote else None, bool(quote), quote or None)).fetchone()
    if st['name'] == 'intake' and str(summary.get('title') or '').strip():
        conn.execute('update vw2_runs set title=%s where id=%s', (str(summary['title']).strip()[:160], run['id']))
    conn.execute('delete from vw2_attempts where run_id=%s and stage=%s and unit=%s', (run['id'], st['name'], unit or UNIT_NONE))
    row = dict(row)
    remaining = {k: v for k, v in attempts.items() if k != (st['name'], unit or UNIT_NONE)}
    row['next'] = compute_next(run, stages, outputs + [row], remaining)   # the next stage comes back with the record (design/36 1.15), no re-read
    return row


# ---------- revise / decide / close / adopt / defects ----------

def revise(conn, user, run, stage, unit, confirm_quote):
    if run['status'] == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is closed.')
    stages = stage_table(run['procedure_version'])
    st = _stage(stages, stage, current=lambda: next_for(conn, run).get('stage'))
    names = [s['name'] for s in stages]
    later = names[names.index(st['name']) + 1:]
    outputs = current_outputs(conn, run['id'])
    own = [o for o in outputs if o['stage'] == st['name'] and (unit is None or o['unit'] == unit)]
    if not own:
        raise Problem(409, 'NOT_ALLOWED', 'That stage has no output to revise.')
    paid_later = [o for o in outputs if o['stage'] in later and _stage(stages, o['stage'])['paid']]
    if paid_later and not (confirm_quote or '').strip():
        raise Problem(409, 'PAID_WORK_AFTER', 'Revising this stage discards paid work. Tell the operator what is lost and pass their explicit yes as confirm_quote.',
                      outputs=[{'stage': o['stage'], 'unit': o['unit'], 'cost_cents': o['cost_cents']} for o in paid_later])
    ids = [o['id'] for o in own] + [o['id'] for o in outputs if o['stage'] in later]
    conn.execute('update vw2_stage_outputs set stale = true where id = any(%s)', (ids,))
    reopened = [st['name']] + later
    if unit is None:
        conn.execute('delete from vw2_attempts where run_id=%s and stage = any(%s)', (run['id'], reopened))
    else:
        conn.execute('delete from vw2_attempts where run_id=%s and ((stage=%s and unit=%s) or stage = any(%s))', (run['id'], st['name'], unit, later))
    conn.execute('insert into vw2_revises(run_id, stage, unit, confirm_quote, by_user) values (%s,%s,%s,%s,%s)',
                 (run['id'], st['name'], unit, (confirm_quote or '').strip() or None, user['id']))
    return {'stale': len(ids), 'reopened': reopened}


def decide(conn, user, run, stage, unit, decision, note):
    st = _stage(stage_table(run['procedure_version']), stage, current=lambda: next_for(conn, run).get('stage'))
    key = (run['id'], st['name'], unit or UNIT_NONE)
    row = conn.execute('select * from vw2_attempts where run_id=%s and stage=%s and unit=%s and blocked', key).fetchone()
    if not row:
        raise Problem(409, 'NOT_ALLOWED', 'That step is not waiting for a decision.')
    if decision == 'retry':
        conn.execute('update vw2_attempts set count = %s, blocked = false where run_id=%s and stage=%s and unit=%s', (st['cap'] - 1, *key))
    elif decision == 'revise':
        conn.execute('delete from vw2_attempts where run_id=%s and stage=%s and unit=%s', key)
        revise(conn, user, run, st['name'], unit, note)
    elif decision == 'defect':
        file_defect(conn, user, run, st['name'], note or 'Repeated failure', None)
    return {'decision': decision}


def close(conn, user, run):
    if run['status'] == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is already closed.')
    nxt = next_for(conn, run)
    if nxt['stage'] is not None:
        raise Problem(409, 'NOT_ALLOWED', f"Stage {nxt['stage']!r} is not done; a run closes only after delivery.", next=nxt)
    missing = [f.get('name') for o in current_outputs(conn, run['id']) for f in o['files'] if not f.get('receipt')]
    if missing:
        raise Problem(409, 'UPLOAD_INCOMPLETE', 'Some retained files have no upload receipt yet.', files=missing)
    row = conn.execute("update vw2_runs set status='closed', closed_at=now() where id=%s returning *", (run['id'],)).fetchone()
    import shutil
    from .stage2.render_jobs import CACHE
    shutil.rmtree(CACHE / str(run['id']), ignore_errors=True)   # design/46 11.7: the run's render cache goes with the run
    return row


def adopt(conn, user, run, version):
    refuse_retired(version)
    if LANGUAGE_PROCEDURE in (str(version), str(run.get('procedure_version'))):   # SK, 1 Dec 2026: a film never takes the language run's stages, nor a language run a film's
        raise Problem(409, 'NOT_ALLOWED', 'The language procedure is only for a language run, and a language run keeps it.')
    if stage_table(version) is None:
        raise Problem(404, 'VERSION_UNKNOWN', f'Procedure version {version!r} is not published.')
    return conn.execute('update vw2_runs set procedure_version=%s where id=%s returning *', (version, run['id'])).fetchone()


def claim(conn, user, run, machine):
    return conn.execute('update vw2_runs set active_machine=%s where id=%s returning *', (machine, run['id'])).fetchone()


def file_defect(conn, user, run, stage, error, log_excerpt, shot=None):
    """Release 3, C6: the defect holds the shot it names (kept as the first line of the log excerpt), else the step it names, else the step it
    was filed in."""
    stage = stage or next_for(conn, run).get('stage')
    shot = ' '.join(str(shot or '').split())
    row = conn.execute('insert into vw2_defects(run_id, stage, error, log_excerpt, by_user) values (%s,%s,%s,%s,%s) returning id',
                       (run['id'], stage, error, ((SHOT_LINE + shot + '\n' if shot else STEP_LINE + stage + '\n' if stage else '') + (log_excerpt or ''))[:8000], user['id'])).fetchone()
    return {'ticket': row['id'], 'holds': {'shot': shot} if shot else {'stage': stage}}
