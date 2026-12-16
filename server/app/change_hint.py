"""The change hint (SK, 2 Dec 2026, from VW-27: about 27 extra asks in one day, most of them a surprise to the operator): before a change is
sent, say in plain words what it reopens: which answers are asked again, the money of the work made again, and the minutes. One function
(`of`) serves the six things an operator changes: the Direction, a treatment line, a plan section, a picture, a drawing and a take. It reads
the session, the plan and the run's jobs and writes nothing. Nothing depends on the thing: no hint (None), and no click is added.

What a change reopens (the table of the VW-27 note): the Direction, the treatment lines written from it and the look boards; a treatment
line, its plan section and what was made for it; a plan section, its drawings, stills and takes; a picture, a drawing or a take, what was
made from it. Where the effect depends on the operator's new words the hint says "at most".

Older way (kept): the server worked this out only while it wrote the change; the operator learned of it from the cards that came back."""
from datetime import datetime

from . import visuals_stage as V

MINUTES_PER_ANSWER = (4, 8)   # the one setting (decision 2, "Minutes too"): the builder's figure from VW-27 and the note's own example; change it when real runs show another
ANYWAY, KEEP = 'Change it anyway', 'Keep it'
DEAD = ('failed', 'rejected', 'cancelled')
AT_MOST = ('direction', 'line', 'gap', 'thing')   # the effect depends on the new words


def jobs_of(conn, run):
    """The run's visuals jobs, as the hint reads them (one query for every hint of a call)."""
    return conn.execute("select id, unit, provider, status, request, cost, created_at, updated_at from vw2_jobs where run_id=%s and stage='visuals'", (run['id'],)).fetchall()


def _n(n, word, many=None):
    return f"{n} {word if n == 1 else many or word + 's'}"


def _shots(plan, gap_id):
    gap = next((g for g in (plan or {}).get('gaps') or [] if g['gap_id'] == gap_id), None)
    return [s['id'] for sc in V.all_scenes(gap) for s in sc['shots']] if gap else []


def _gap_of(plan, shot_id):
    return next((g['gap_id'] for g in (plan or {}).get('gaps') or [] if shot_id in _shots(plan, g['gap_id'])), None)


def _shot_of(session, job):
    """The shot a job was made for: its unit, or for a picture the shot its row names. A mascot's job belongs to no shot."""
    if job.get('provider') == 'mascot' or (job.get('request') or {}).get('mascot'):
        return None
    row = (session.get('references') or {}).get(job.get('unit'))
    return V.made_for(session, row) if row else job.get('unit')


def _made(session, jobs, shots, after=None, kinds=None):
    """The live jobs of these shots: (how many by kind, their money, the minutes they took). `after`: only jobs ordered later than this one."""
    pr, count, money, seconds, drawn = V.prices(), {}, 0.0, 0.0, set()
    for j in sorted(jobs, key=lambda j: str(j.get('created_at') or ''), reverse=True):   # the newest first: a drawing counts once, with its last render
        kind = ('picture' if j['provider'] in V.IMAGE_JOB_PROVIDERS + ('guide-still',) else 'take' if j['provider'] == 'video'
                else 'drawing' if j['provider'] == 'drawn' else None)   # 'motion' is a check or a snapshot of a drawing, never a drawing (VW-40, 16 Dec 2026)
        if not kind or j['status'] in DEAD or _shot_of(session, j) not in shots or (kinds and kind not in kinds):
            continue
        if after is not None and not (j.get('created_at') and after.get('created_at') and j['created_at'] > after['created_at']):
            continue
        if kind == 'drawing':
            if _shot_of(session, j) in drawn:
                continue
            drawn.add(_shot_of(session, j))
        count[kind] = count.get(kind, 0) + 1
        req = j.get('request') or {}
        money += (V.image_cost_inr(j.get('cost'), pr) if kind == 'picture'
                  else float(req.get('duration_seconds') or 0) * V.video_price(req.get('resolution')) if kind == 'take' else 0.0)
        a, b = j.get('created_at'), j.get('updated_at')
        if isinstance(a, datetime) and isinstance(b, datetime) and j['status'] not in ('queued', 'running'):
            seconds += max(0.0, (b - a).total_seconds())
    return count, money, seconds


def _answers(session, shots):
    """The operator's answers that stand on these shots: (name, how many)."""
    refs = [r for r in (session.get('references') or {}).values() if r.get('status') == 'approved' and V.made_for(session, r) in shots]
    stills = sum(1 for s in shots for st in ((session.get('guides') or {}).get(s) or {}).get('stills') or [] if st.get('status') == 'approved')
    ends = sum(1 for s in shots if V.still_approved((session.get('motion_stills') or {}).get(s) or {}))
    return [(n, w) for n, w in ((sum(1 for s in shots if s in (session.get('spec_approvals') or {})), 'approved drawing spec'),
                                (len(refs) + stills, 'approved picture'), (ends, 'approved still end-frame'),
                                (sum(1 for s in shots if s in (session.get('selections') or {})), 'selected take or drawing')) if n]


def _work(session, plan, jobs, shots, gaps=(), later=False, **only):
    """What stands on these shots and these sections: the names, the answers, the money, the making seconds."""
    names, answers = [], 0
    for n, word in _answers(session, shots):
        if later and not word.startswith('selected'):
            continue
        names.append(_n(n, word, 'selected takes or drawings' if word.startswith('selected') else None))
        answers += n
    recorded = [g for g in gaps if g in (session.get('recorded_gaps') or {})]
    if recorded:
        names.append(_n(len(recorded), "section's record in the film", "sections' records in the film"))
        answers += len(recorded)
    count, money, seconds = _made(session, jobs, shots, **only)
    made = [_n(count[k], k) for k in ('picture', 'drawing', 'take') if count.get(k)]
    if made:
        names.append('made again: ' + ', '.join(made))
    return names, answers, money, seconds


def of(session, plan, jobs, kind, ident):
    """The hint for a change not yet made, or None when nothing depends on the thing. kind: direction, line, gap, picture, drawing, take, thing
    (a thing's reference drawing). ident: the gap id (line, gap), the shot id or ids (picture, drawing), the job row (take), the element id."""
    names, answers, money, seconds = [], 0, 0.0, 0.0
    if kind == 'direction':
        draft = (session.get('treatment_draft') or {}).get('lines')
        lines = ([k for k, v in draft.items() if k != 'direction' and v.get('state') == 'accepted'] if draft is not None
                 else [k for k in V._line_digests(session.get('treatment') or {}) if k != 'direction'])
        if lines:
            names.append(_n(len(lines), 'treatment line') + ' written from it')
            answers += len(lines)
        boards = [j for j in jobs if j.get('unit') in (session.get('boards') or {}) and j['status'] not in DEAD]
        if boards:
            names.append('made again: ' + _n(len(boards), 'look board'))
            money += sum(V.image_cost_inr(j.get('cost'), V.prices()) for j in boards)
    elif kind in ('line', 'gap'):
        shots = _shots(plan, ident)
        if kind == 'line' and (ident in (session.get('accepted') or {}) or ident in (session.get('shared_pending') or {})):
            names.append('its plan section')
            answers += 1
        more = _work(session, plan, jobs, shots, [ident])
        names, answers, money, seconds = names + more[0], answers + more[1], more[2], more[3]
    elif kind == 'thing':
        shots = [s['id'] for g in (plan or {}).get('gaps') or [] for sc in V.all_scenes(g) for s in sc['shots'] if ident in (s.get('element_ids') or [])]
        names, answers, money, seconds = _work(session, plan, jobs, shots, {_gap_of(plan, s) for s in shots})
    elif kind in ('picture', 'drawing'):
        shots = [ident] if isinstance(ident, str) else list(ident or [])
        # the thing itself is the one being judged: its own approval is no later answer; what stands on it is the selection, the record and what was made from it
        names, answers, money, seconds = _work(session, plan, jobs, shots, {_gap_of(plan, s) for s in shots}, later=True,
                                               kinds={'picture': ('take',), 'drawing': ('drawing',)}[kind])
    elif kind == 'take':
        shot = _shot_of(session, ident)
        gap = _gap_of(plan, shot)
        sel = (session.get('selections') or {}).get(shot)
        if sel:
            names.append('1 selected ' + ('take' if ident.get('provider') == 'video' else 'drawing'))
            answers += 1
        if gap in (session.get('recorded_gaps') or {}):
            names.append("1 section's record in the film")
            answers += 1
        count, money, seconds = _made(session, jobs, [shot], after=ident, kinds=('take',))
        if count:
            names.append('made again: ' + _n(count['take'], 'take') + ' made from it')
    if not names:
        return None
    lo, hi = (MINUTES_PER_ANSWER[0] * answers + round(seconds / 60), MINUTES_PER_ANSWER[1] * answers + round(seconds / 60))
    money = round(money, 2)
    most = kind in AT_MOST
    cost = [x for x in ((_n(answers, 'answer') + ' to give again') if answers else '',
                        f'₹{money:,.0f} of paid work made again' if money >= 1 else '',
                        (f'usually {lo} to {hi} minutes' if lo != hi else f'about {_n(lo, "minute")} of making') if hi else '') if x]
    say = (('Depending on your words, this change reopens at most: ' if most else 'This change reopens: ') + '; '.join(names) + '. '
           + ('That is ' + ', '.join(cost) + '. ' if cost else '') + f'{ANYWAY}, or {KEEP.lower()}?')
    return {'kind': kind, 'reopens': names, 'answers': answers, 'money_inr': money, 'minutes': [lo, hi], 'at_most': most, 'say': say, 'buttons': [ANYWAY, KEEP]}


def at(conn, store, run, outputs, kind, ident):
    """The hint of a change named by its kind and id (the older visuals page; `line` or `gap` with the gap's id): the session, the plan and
    the jobs are read here. An error is logged and gives no hint: the change goes ahead as before."""
    try:
        session = V.session_of(store, run, outputs)
        plan = V.current_plan(store, session) if session.get('current') else None
        return of(session, plan, jobs_of(conn, run), kind, ident) if kind in ('direction', 'line', 'gap') else None
    except Exception as exc:   # noqa: BLE001
        import logging
        logging.getLogger(__name__).warning('change hint not worked out for %s %s: %s', kind, ident, exc)
        return None


def of_item(session, plan, jobs, item):
    """The hint of a chat or page item, by its kind and id; None for an item no hint is written for. An error is never raised to the operator:
    the change goes ahead as before (the caller logs it)."""
    kind, part = item.get('kind'), str(item.get('id') or '').split(':')
    if kind == 'treatment line':
        return of(session, plan, jobs, 'direction' if part[1] == 'direction' else 'line', part[1])
    if kind == 'plan gap':
        return of(session, plan, jobs, 'gap', part[1])
    if kind == 'still':
        return of(session, plan, jobs, 'picture', part[1])
    if kind == 'picture':
        row = (session.get('references') or {}).get(part[1]) or {}
        shot = V.made_for(session, row)
        return of(session, plan, jobs, 'picture', shot) if shot else None
    if kind == 'take':
        job = next((j for j in jobs if str(j['id']) == part[1]), None)
        if not job:
            return None
        return of(session, plan, jobs, 'take', job)   # a rendered drawing judged as a take: its own render is the thing judged, not a thing made from it
    if kind in ('still end-frame', 'held still', 'held drawing', 'graphics'):
        return of(session, plan, jobs, 'drawing', part[1].split(','))
    if kind == 'drawing':
        return of(session, plan, jobs, 'thing', part[1])
    return None
