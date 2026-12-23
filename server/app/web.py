"""Server-rendered pages: login, connect approve, my runs, run view, defects. Pages never write run state."""
from pathlib import Path
from uuid import UUID

import base64
import logging
import hashlib
from io import BytesIO

from fastapi import APIRouter, Cookie, Form, Header, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from PIL import Image
from fastapi.templating import Jinja2Templates

from . import auth, connect, core
from .config import settings
from .db import connect as db_connect
from .errors import Problem, UNEXPECTED
from .files import file_redirect

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / 'templates'))
templates.env.globals['version'] = settings().SERVER_VERSION   # cache-busts the stylesheet on every release (the browser kept an old style.css on 20 Oct)
COOKIE = 'vw2_session'


def page_user(vw2_session: str | None = Cookie(default=None)):
    if not vw2_session:
        return None
    try:
        return auth.current_user('Bearer ' + vw2_session)
    except Problem:
        return None


def render(request, name, status=200, **ctx):
    return templates.TemplateResponse(request, name, ctx, status_code=status)


def login_redirect(request):
    return RedirectResponse('/login?next=' + request.url.path, status_code=303)


@router.get('/login', response_class=HTMLResponse)
def login_page(request: Request, next: str = '/runs'):
    return render(request, 'login.html', next=next, message=None)


@router.post('/login')
def login_submit(request: Request, username: str = Form(), password: str = Form(), next: str = Form(default='/runs')):
    try:
        result = auth.sign_in(username, password, 'browser')
    except Problem as exc:
        return render(request, 'login.html', status=exc.status, next=next, message=exc.message)
    response = RedirectResponse(next if next.startswith('/') else '/runs', status_code=303)
    response.set_cookie(COOKIE, result['token'], httponly=True, samesite='strict', secure=settings().APP_ORIGIN.startswith('https'),
                        max_age=settings().SESSION_HOURS * 3600)
    return response


@router.post('/logout')
def logout(vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if user:
        auth.sign_out(user)
    response = RedirectResponse('/login', status_code=303)
    response.delete_cookie(COOKIE)
    return response


@router.get('/connect/{connection_id}', response_class=HTMLResponse)
def connect_page(request: Request, connection_id: UUID, vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        try:
            row = connect.load(conn, connection_id)
        except Problem as exc:
            return render(request, 'connect.html', status=exc.status, user=user, code=None, message=exc.message, connected=False)
    return render(request, 'connect.html', user=user, code=row['code'], message=None, connected=bool(row['approved_at']))


@router.post('/connect/{connection_id}', response_class=HTMLResponse)
def connect_approve(request: Request, connection_id: UUID, code: str = Form(), vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        try:
            connect.approve(conn, user, connection_id, code)
        except Problem as exc:
            return render(request, 'connect.html', status=exc.status, user=user, code=None, message=exc.message, connected=False)
    return render(request, 'connect.html', user=user, code=None, message='Connected. You can go back to the operator chat.', connected=True)


@router.get('/runs', response_class=HTMLResponse)
def runs_page(request: Request, vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        runs = core.list_runs(conn, user)
    return render(request, 'runs.html', user=user, runs=runs)


@router.get('/runs/{code}/log')
def run_log_page(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    """design/142 R1: the run's decision log as one Markdown file, every stage."""
    from fastapi.responses import PlainTextResponse
    from . import runlog
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        row = conn.execute('select id from vw2_runs where code = %s', (code,)).fetchone()
        if not row:
            raise Problem(404, 'NOT_FOUND', 'Run not found.')
        run = core.load_run(conn, user, row['id'])
        text = runlog.markdown(run['code'], runlog.rows(conn, run['id']))
    return PlainTextResponse(text, media_type='text/markdown; charset=utf-8', headers={'Content-Disposition': f'inline; filename="{code}-decision-log.md"'})


@router.get('/runs/{code}', response_class=HTMLResponse)
def run_page(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        row = conn.execute('select id from vw2_runs where code = %s', (code,)).fetchone()
        if not row:
            raise Problem(404, 'NOT_FOUND', 'Run not found.')
        run = core.load_run(conn, user, row['id'])
        stages = core.stage_table(run['procedure_version'])
        outputs = conn.execute('select * from vw2_stage_outputs where run_id=%s order by created_at', (run['id'],)).fetchall()
        nxt = core.next_for(conn, run)
    from . import run_status
    outputs = [dict(o) for o in outputs]
    _add_timing(run, outputs)
    by_stage = {s['name']: [o for o in outputs if o['stage'] == s['name']] for s in stages}
    brief = next((o for o in by_stage.get('brief', []) if not o.get('stale')), None)   # design/50: how much the directory held, as the brief saw it
    directory_fields = len((brief.get('summary') or {}).get('client_card') or {}) if brief else None
    return render(request, 'run.html', user=user, run=run, stages=stages, by_stage=by_stage, next=nxt, directory_fields=directory_fields, s=run_status.head(stages, nxt))


@router.get('/runs/{code}/status', response_class=HTMLResponse)
def run_status_part(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    """The status block of the run page (SK, 8 Dec 2026), which the page reads every 30 seconds. It writes nothing
    (`run_status.status`: a read-only transaction, and a store that refuses a write)."""
    from . import run_status
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    with db_connect() as conn:
        s = run_status.status(conn, storage(), user, _run_by_code(conn, user, code))
    return render(request, '_status.html', s=s)


def _add_timing(run, outputs):
    """Per output (design/34 1.19): minutes from the previous acceptance (or the run's creation) to the proposal, and from the
    proposal to this acceptance, when the summary carries prepared_at. Unparseable values leave the fields empty."""
    from datetime import datetime
    previous = run['created_at']
    for o in outputs:  # already ordered by created_at
        o['to_proposal_min'] = o['to_approval_min'] = None
        prepared = (o.get('summary') or {}).get('prepared_at')
        try:
            when = datetime.fromisoformat(str(prepared).replace('Z', '+00:00')) if prepared else None
        except ValueError:
            when = None
        if when is not None and when.tzinfo is not None:
            o['to_proposal_min'] = round((when - previous).total_seconds() / 60, 1)
            o['to_approval_min'] = round((o['created_at'] - when).total_seconds() / 60, 1)
        if not o.get('stale'):
            previous = o['created_at']


@router.get('/defects', response_class=HTMLResponse)
def defects_page(request: Request, vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    if not core.is_admin(user):
        raise Problem(404, 'NOT_FOUND', 'Page not found.')
    with db_connect() as conn:
        defects = conn.execute('''select d.*, r.code from vw2_defects d join vw2_runs r on r.id = d.run_id
                                  order by d.status, d.created_at desc limit 200''').fetchall()
    return render(request, 'defects.html', user=user, defects=defects)


# ---------- the Voices page and directory (design/52 B, C) ----------

def _run_by_code(conn, user, code):
    row = conn.execute('select id from vw2_runs where code = %s', (code,)).fetchone()
    if not row:
        raise Problem(404, 'NOT_FOUND', 'Run not found.')
    return core.load_run(conn, user, row['id'])


@router.get('/voices', response_class=HTMLResponse)
def voices_directory(request: Request, vw2_session: str | None = Cookie(default=None)):
    """The voices directory (design/52 M): favourites and where every voice was used. No provider call."""
    from . import voices
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        history, register = voices.history(conn), voices.register_rows(conn)
    return render(request, 'voices.html', user=user, history=history, register=register)


@router.get('/runs/{code}/voices')
def run_voices_redirect(code: str):
    """The first voices page (design/52) is gone; its links land on the end-to-end page (design/55)."""
    return RedirectResponse(f'/runs/{code}/voices2', status_code=307)


# ---------- design/54: the Voices page end to end (/runs/<code>/voices2), served as data for the page's own JavaScript ----------

@router.get('/runs/{code}/voices2', response_class=HTMLResponse)
def voices2_page(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
    return render(request, 'voices2.html', user=user, run=run)


def _voices2_state(conn, user, run):
    from . import core, elevenlabs, voices
    from .storage import storage
    store = storage()
    outputs = core.current_outputs(conn, run['id'])
    state = voices.page_state(store, run)
    if state.get('final') and not any(o['stage'] == 'voice' and o['unit'] is None for o in outputs):   # design/194: after a reopen the old final is no longer the final
        state = {**state, 'final': None}
    said = voices.words_doc(store, run)   # design/208 I: each narration says whether the approved words are the ones it was made with
    state = {**state, 'narrations': [{**n, 'behind': voices.narration_behind(n, said)} for n in state.get('narrations') or []]}
    direction = voices.direction_of(store, run)
    job_rows = conn.execute("select id, status, request, result, error, created_at from vw2_jobs where run_id=%s and stage='voice' order by created_at", (run['id'],)).fetchall()
    jobs_ = [{'id': str(j['id']), 'status': j['status'], 'kind': j['request'].get('kind'), 'voice_id': j['request'].get('voice_id'), 'name': j['request'].get('name'),
              'directed': bool(j['request'].get('directed')), 'passage': j['request'].get('passage'), 'pronounce': j['request'].get('pronounce'),   # design/194: a word's try
               'saved_from_library': bool(j['request'].get('saved_from_library')),
              'audio_key': (j['result'] or {}).get('audio_key'), 'duration_s': (j['result'] or {}).get('duration_s'), 'error': j['error'], 'created_at': j['created_at'].isoformat()}
             for j in job_rows]
    try:
        script, _ = voices.script_text(store, outputs)
        from . import voice_direction as VD
        directed = VD.apply(script['spoken_text'], (direction or {}).get('base') or [], (direction or {}).get('register') or '')[0] if direction and direction.get('chosen') != 'none' else script['spoken_text']
        sentences = [{'passage_id': r['passage_id'], 'sentence': r['sentence'], 'text': r['text']} for r in VD.sentences_of(script['spoken_text'])]
        characters = len(script['spoken_text'])
        words = voices.words_view(store, run, script['spoken_text'])   # design/194: the corrected words and the script to pick from
        script_plain = script['spoken_text']
    except Problem:
        directed, sentences, characters, words, script_plain = '', [], 0, {'version': 0, 'words': []}, ''
    try:
        account = voices.account(elevenlabs.ElevenLabs())
    except Problem as exc:
        account = {'error': exc.message}
    nxt = core.next_for(conn, run)
    last_voice = core.last_voice(conn, run.get('client_id')) if run.get('client_id') else None
    try:   # design/55: known voices, narratable without a tryout
        provider = elevenlabs.ElevenLabs()
        mine = voices.my_voices(provider)
        favs = voices.search(conn, provider, {'tab': 'favourites'})['voices']
        known = voices.known_voices(last_voice, favs, mine)
    except Problem:
        known = voices.known_voices(last_voice, [], [])
    return {'run': {'code': run['code'], 'title': run.get('title'), 'client': run.get('client'), 'stage': nxt.get('stage')}, 'state': state, 'direction': direction, 'pronunciations': voices.pronunciations_of(store, run), 'jobs': jobs_,
            'directed_script': directed, 'sentences': sentences, 'characters': characters, 'words': words, 'script_text': script_plain, 'account': account, 'last_voice': last_voice, 'known': known,
            'tags': list(__import__('app.voice_direction', fromlist=['SUGGESTED_TAGS']).SUGGESTED_TAGS)}   # design/192 (voice 11): the tags to pick from


# ---------- design/62: the review page (watch the film, decide by button); the audio route voices2 plays from (lost in the 0.20.0 cleanup) ----------

def _stored_file(request, code, key, vw2_session):
    """A file of this run, served to the signed-in page by a redirect to the storage link (byte ranges work there, so the player seeks)."""
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
        allowed = own_key(run['id'], key) or client_key(conn, run, key)   # design/147 L3: a library clip of another film of the same client plays here
    store = storage()
    if not allowed or not store.exists(key):
        raise Problem(404, 'FILE_MISSING', 'No such file on this run.')
    return file_redirect(store.signed_download(key))


def client_key(conn, run, key):
    """design/147 L3: a media file of another film of the same client (a library clip): its run must share this run's client; media only."""
    parts = key.split('/')
    if not run.get('client_id') or len(parts) < 3 or parts[1] != 'media' or '\\' in key or any(seg in ('', '.', '..') for seg in parts):
        return False
    row = conn.execute('select client_id from vw2_runs where id::text=%s', (parts[0],)).fetchone()
    return bool(row and row['client_id'] == run['client_id'])


def own_key(run_id, key):
    """A storage key of this run and nothing else: no `.`, `..` or empty segment, no backslash (review 27 Oct)."""
    return key.startswith(f'{run_id}/') and '\\' not in key and not any(seg in ('', '.', '..') for seg in key.split('/'))


@router.get('/runs/{code}/audio/{key:path}')
def run_audio(request: Request, code: str, key: str, vw2_session: str | None = Cookie(default=None)):
    return _stored_file(request, code, key, vw2_session)


MUSIC_CACHE = 'private, max-age=31536000, immutable'


def music_audio_response(store, run_id, key, if_none_match=None):
    """Item 2 (SK, 22 Dec 2026; row 626): serve immutable music MP3 bytes from the server with an ETag derived from
    the immutable job-scoped key BEFORE touching storage, so browser replays return 304 with zero storage downloads."""
    if not own_key(run_id, key) or not str(key).startswith(f'{run_id}/music/'):
        raise Problem(404, 'FILE_MISSING', 'No such music file on this run.')
    etag = '"' + hashlib.sha256(key.encode('utf-8')).hexdigest()[:32] + '"'
    headers = {'Cache-Control': MUSIC_CACHE, 'ETag': etag}
    if if_none_match == etag:
        return Response(status_code=304, headers=headers)
    try:
        data = store.get(key)
    except Problem:
        raise Problem(404, 'FILE_MISSING', 'The music file is lost from storage. Make it again (paid) or choose no music.') from None
    return Response(content=data, media_type='audio/mpeg', headers=headers)


@router.get('/runs/{code}/music/audio/{key:path}')
def run_music_audio(request: Request, code: str, key: str, vw2_session: str | None = Cookie(default=None), if_none_match: str | None = Header(default=None)):
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
    return music_audio_response(storage(), run['id'], key, if_none_match)


@router.get('/runs/{code}/music', response_class=HTMLResponse)
def run_music_page(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    """Short music sample & full-piece listening page (SK, 22 Dec 2026; row 626)."""
    from . import music as MU
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
        state = MU.step(conn, storage(), run, user, 'status')
    return render(request, 'music.html', user=user, run=run, state=state)


@router.post('/runs/{code}/music/answer')
async def run_music_answer(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    """design/92: the body is read here; the work, which blocks (database, storage), runs on a worker thread."""
    from starlette.concurrency import run_in_threadpool
    body = await request.json()
    return await run_in_threadpool(_music_answer, code, vw2_session, body if isinstance(body, dict) else {})


def _music_answer(code, vw2_session, body):
    """One click on the music page, behind the gate of the assembly step and under the run's lock, as the API (`main.music_step`); every answer goes
    through the function the vw tool calls. "Another sample" keeps the operator's words for the assistant: the description is the assistant's to change."""
    from . import music as MU
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    choice, store = str(body.get('choice') or '').strip(), storage()
    with db_connect() as conn:
        run = _run_at(conn, user, code, 'assembly')
        film_s = MU.film_seconds(store, run)
        if choice == 'make':
            MU.accept_sample(conn, store, run, 'Make the full piece', user, sample_job_id=body.get('sample_job_id'), via='page')
            MU.make(conn, store, run, film_s)
        elif choice == 'another':
            MU.ask_change(store, run, body.get('words'), user)
        elif choice == 'none':
            MU.none(store, run, 'No music', user, via='page')
        else:
            raise Problem(422, 'INVALID', 'Choice must be make, another, or none.')
        return MU.view(conn, store, run, film_s)


@router.get('/runs/{code}/film/{key:path}')
def run_film(request: Request, code: str, key: str, vw2_session: str | None = Cookie(default=None)):
    return _stored_file(request, code, key, vw2_session)


@router.get('/runs/{code}/file/{key:path}')
def run_file(request: Request, code: str, key: str, vw2_session: str | None = Cookie(default=None)):
    return _stored_file(request, code, key, vw2_session)   # design/65: reference images, states and takes on the visuals page


THUMB_WIDTH, THUMB_CACHE = 768, 'private, max-age=86400'   # design/108 I1, I2
PICTURE_EXT = ('.png', '.jpg', '.jpeg', '.webp')


def thumb_bytes(store, key):
    """design/108 I1: a JPEG at most THUMB_WIDTH wide, made from the full picture once and stored beside it; served from storage after that."""
    tk = key + '.thumb.jpg'
    if store.exists(tk):
        return store.get(tk)
    img = Image.open(BytesIO(store.get(key))).convert('RGB')
    if img.width > THUMB_WIDTH:
        img = img.resize((THUMB_WIDTH, max(1, round(img.height * THUMB_WIDTH / img.width))))
    buf = BytesIO()
    img.save(buf, 'JPEG', quality=82, optimize=True)
    data = buf.getvalue()
    store.put(tk, data, 'image/jpeg')
    return data


def thumb_response(store, run_id, key, if_none_match):
    """design/108 I2: the small copy with a day's cache and an ETag (a key never changes its picture); 304 when the browser has it; a file that is not a picture goes the usual way."""
    if not own_key(run_id, key) or not store.exists(key):
        raise Problem(404, 'FILE_MISSING', 'No such file on this run.')
    if not key.lower().endswith(PICTURE_EXT):
        return file_redirect(store.signed_download(key))
    try:
        data = thumb_bytes(store, key)
    except Exception:   # review 27 Oct: a broken or half-written picture is the full file's problem, never a 500 here
        return file_redirect(store.signed_download(key))
    etag = '"' + hashlib.sha256(data).hexdigest()[:32] + '"'
    headers = {'Cache-Control': THUMB_CACHE, 'ETag': etag}
    if if_none_match == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=data, media_type='image/jpeg', headers=headers)


@router.get('/runs/{code}/thumb/{key:path}')
def run_thumb(request: Request, code: str, key: str, vw2_session: str | None = Cookie(default=None), if_none_match: str | None = Header(default=None)):
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
    return thumb_response(storage(), str(run['id']), key, if_none_match)


@router.get('/runs/{code}/visuals', response_class=HTMLResponse)
def visuals_page(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
    if not core.is_admin(user):   # design/188 (SK, 12 Nov 2026): the operator decides in the chat, one thing at a time; the page stays for the administrator, to look at a run
        return HTMLResponse(f'<!doctype html><meta charset="utf-8"><title>{run["code"]}</title><body style="font:16px system-ui;margin:3rem;max-width:40rem">'
                            f'<h2>{run["code"]}: visuals</h2><p>The decisions of the visuals stage are taken in the chat with the assistant, one at a time. '
                            'Go back to the chat and it will show you the next one.</p></body>')
    return render(request, 'visuals.html', user=user, run=run)


def _visuals_payload(conn, store, run, repair=True):
    from . import visuals_stage
    nxt = core.next_for(conn, run)
    return {'run': {'code': run['code'], 'title': run['title'], 'status': run['status'], 'stage': nxt.get('stage'), 'open_defects': core.holding(nxt, 'visuals')},   # release 3, C6: only a defect that holds the whole step closes the page
            **visuals_stage.page_view(conn, store, run, core.current_outputs(conn, run['id']), run['code'], repair)}


@router.get('/runs/{code}/visuals/data')
def visuals_data(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    from fastapi.responses import JSONResponse
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    with db_connect() as conn:
        run = core.load_run(conn, user, _run_by_code(conn, user, code)['id'])   # design/92: a read never waits for the lock nor stops on an open defect
        payload = _visuals_payload(conn, storage(), run, core.try_lock(conn, run['id']))   # the view may repair the session (ticket 9) when the run is free
    return JSONResponse(core.jsonable(payload))


@router.post('/runs/{code}/visuals/act')
async def visuals_act(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    """design/92: the body is read here; the work, which blocks (database, storage, providers), runs on a worker thread so the one server
    process keeps answering every other request meanwhile."""
    from starlette.concurrency import run_in_threadpool
    body = await request.json()
    return await run_in_threadpool(_visuals_act, code, vw2_session, body)


PAGE_FAILED = UNEXPECTED


def _page_call(fn, action):
    """Follow-up, 11 Nov 2026: one page action. A refusal written for the operator arrives as written; anything unexpected (a missing key, a wrong type)
    goes to the server log with its trace and reaches the operator as one plain sentence, never as a bare key name or an exception's text."""
    from . import visuals_stage as V
    try:
        return fn()
    except Problem:
        raise
    except ValueError as exc:   # the contract's own refusals (need): plain words already
        V.fail(exc)
    except Exception:
        logging.getLogger('vw2.page').exception('visuals page action %r failed', action)
        raise Problem(500, 'PAGE_ACTION_FAILED', PAGE_FAILED)


def _visuals_act(code, vw2_session, body):
    """One JSON post per button. Every action calls the server function the vw tool calls (design/65 §8), behind the visuals stage gate."""
    from fastapi.responses import JSONResponse
    from . import change_hint, guide, visuals_stage as V
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    action = body.get('action')
    quote = str(body.get('quote') or '')
    found = None
    if action == 'search':   # design/92 (L59), design/121 change 6: the searches and their downloads run before the run's lock
        with db_connect() as conn:
            r0 = core.load_run(conn, user, _run_by_code(conn, user, code)['id'])
        found = V.search_rows(storage(), r0, str(body.get('keywords') or ''), str(body.get('source') or ''))
    with db_connect() as conn:
        run = _run_at(conn, user, code, 'visuals')
        store = storage()
        V.need_free(conn, store, run, [body.get('shot_id')])   # the critic's point 1 on release 3: a page action on a shot an open defect holds
        outputs = core.current_outputs(conn, run['id'])
        calls = {
            'hint': lambda: {'hint': change_hint.at(conn, store, run, outputs, str(body.get('kind') or ''), body.get('id'))},   # the change hint (2 Dec 2026): what a change reopens, asked before it is sent; it writes nothing
            'treatment': lambda: V.treatment(store, user, run, outputs, None, quote, accept=list(body.get('accept') or []), send_back=list(body.get('send_back') or []), notes=str(body.get('notes') or '')),   # design/124 Change 6
            'select': lambda: V.select_choice(store, user, run, outputs, {body['gap_id']: body['choice_id']}),
            'accept': lambda: V.accept(store, user, run, outputs, list(body.get('gap_ids') or ['all']), quote),
            'revise': lambda: V.revise_gap(store, user, run, outputs, body['gap_id'], str(body.get('notes') or ''), quote),   # design/76
            'search': lambda: V.search(store, user, run, outputs, body['element_id'], str(body.get('keywords') or ''), quote, str(body.get('source') or ''), found),   # design/73; design/121
            'pick': lambda: V.pick(store, user, run, outputs, body['search_id'], list(body.get('picks') or []), quote),
            'nothing-fits': lambda: V.nothing_fits(store, user, run, outputs, body['search_id'], str(body.get('reason') or '')),
            'round-done': lambda: V.round_done(store, user, run, outputs, dict(body.get('verdicts') or {}), quote, conn=conn),   # design/79; design/121 change 6: no search at Done; design/151
            'round-sets': lambda: V.round_sets(store, user, run, outputs, dict(body.get('verdicts') or {}), quote, conn=conn, partial=True),   # design/151; R15: the page records the answered sets, the others stay on step 2
            'set_answer': lambda: V.set_answer(store, user, run, outputs, body['element_id'], body.get('verdict'), body.get('golden'), body.get('words'), all=bool(body.get('all'))),   # R13: one answer of step 2, stored as it is made
            'set_aside': lambda: V.set_aside(store, user, run, outputs, body['element_id'], str(body.get('words') or ''), bool(body.get('back'))),   # follow-up: a set never made, set aside at step 2, or brought back
            'set_make': lambda: V.set_make(conn, store, user, run, outputs, body['element_id']),   # R17: a set that was not made, made now
            'round-picks': lambda: V.round_picks(store, user, run, outputs, dict(body.get('picks') or {}), quote, list(body.get('ignore') or [])),   # design/121 change 1
            'approve': lambda: V.approve_reference(store, user, run, outputs, body['reference_id'], body['sha256'], quote, conn),
            'reapprove': lambda: V.reapprove_reference(store, user, run, outputs, body['reference_id'], body['sha256'], quote, conn),   # U17: a rejected picture approved after all, until a later step used it
            'footage': lambda: V.correct_footage(store, user, run, outputs, {k: body.get(k) for k in ('camera', 'support', 'look')}, quote),   # design/88 F4
            'sequence': lambda: V.sequence(store, user, run, outputs, body['shot_id'], list(body.get('reference_ids') or []), quote),
            'still': lambda: V.still_from_reference(store, user, run, outputs, body['shot_id'], body['reference_id'], quote, {'reason': body.get('reuse'), 'considered': body.get('considered')}, body.get('crop'), body.get('move')),
            'unplace': lambda: V.unplace(store, user, run, outputs, body['shot_id'], quote),   # design/94 R1.8
            'fix': lambda: V.request_fix(conn, store, user, run, outputs, body['reference_id']),   # design/96 X1: the click is the request
            'clip': lambda: V.fill_clip(store, user, run, outputs, body['shot_id'], body['clip_id'], float(body.get('in_s') or 0), quote,
                                        {'reason': body.get('reuse'), 'considered': body.get('considered')}, body.get('crop')),   # design/89 B3, finding 7
            'approve-reuse': lambda: V.approve_reuse(store, user, run, outputs, body['shot_id'], quote),   # design/89 H7; design/207 (D2): retired, answers in plain words (a page left open)
            'likeness': lambda: V.likeness(store, user, run, outputs, body['element_id'], str(body.get('quote') or ''), conn=conn, stand_in=bool(body.get('stand_in'))),   # design/207 (D1): the permission line on a person's card
            'approve-spec': lambda: V.approve_spec(store, user, run, outputs, body['shot_id'], quote),   # design/89 D4
            'approve-specs': lambda: V.approve_specs(store, user, run, outputs, quote),   # design/106 D5
            'note': lambda: V.note_reference(store, user, run, outputs, body['reference_id'], body.get('note')),   # design/106 N4
            'correct-spec': lambda: V.correct_spec(store, user, run, outputs, body['shot_id'], body.get('words')),   # design/106 D4
            'answer': lambda: V.answer(store, user, run, outputs, body['item'], str(body.get('answer') or '')),   # design/110 rule 0
            'round-undo': lambda: V.round_undo(store, user, run, outputs, quote),   # design/110 rule 0
            'supply': lambda: V.supply_own(conn, store, user, run, outputs, body['element_id'], content=base64.b64decode(body['content_base64']) if body.get('content_base64') else None,
                                           url=str(body.get('url') or ''), name=str(body.get('name') or '')),   # design/110 rule 0: the operator's own picture from the page
            'measure': lambda: V.measure(store, user, run, outputs, list(body.get('reference_ids') or []), str(body.get('question') or '')),   # design/89 D2
            'select-take': lambda: V.select_take(conn, store, user, run, outputs, body['job_id'], quote, str(body.get('notes') or 'approved on the visuals page'), str(body.get('timing_notes') or ''), body.get('in_s')),
            'reject-take': lambda: V.review_take(conn, store, user, run, outputs, body['job_id'], 'rejected', str(body.get('notes') or ''), '', quote),
            'guide-approve': lambda: guide.approve_still(conn, store, user, run, outputs, body['shot_id'], body['still_id'], body['sha256'], quote),   # integration steps B to D
            'guide-reject': lambda: guide.reject_still(conn, store, user, run, outputs, body['shot_id'], body['still_id'], str(body.get('notes') or ''), quote),
            'guide-shoot': lambda: guide.shoot(conn, store, user, run, outputs, body['shot_id'], quote or f"Shoot, pressed on the visuals page by {user.get('name') or user['id']}", bool(body.get('again'))),
            'motion-finish': lambda: V.motion_finish(conn, store, user, run, outputs, body['shot_id'], bool(body.get('on'))),   # design/186: the same server function as `vw motion finish`
            'reject': lambda: V.reject_reference(store, user, run, outputs, body['reference_id'], str(body.get('notes') or ''), quote, conn),   # design/74 L7
            'record': lambda: V.record_gaps(conn, store, user, run, outputs, list(body.get('gap_ids') or ['all']), quote),
        }
        if action not in calls:
            raise Problem(404, 'NOT_FOUND', 'No such action.')
        out = _page_call(calls[action], action)
        out = out if isinstance(out, dict) else {'done': True}
        return JSONResponse(core.jsonable({**{k: v for k, v in out.items() if k != 'view'}, 'view': _visuals_payload(conn, store, run)}))


# ---------- the approvals page of the visuals step (SK, 8 Dec 2026; design/_work/approvals-page-on-server-requirement.md) ----------
# One address a film; the server says which screen is next. Every route calls `app.approvals`, whose Send is the record `vw visuals page --record`
# made (one flow, two front ends). The older way: a Claude artifact the assistant published (design/204), read back by the tool.

APPROVALS_PAGE = Path(__file__).resolve().parent / 'templates' / 'approvals.html'   # sent as it is (its scripts are not a template)


def _file_link(code, key):
    from urllib.parse import quote
    return f'/runs/{code}/file/{quote(str(key))}'


@router.get('/runs/{code}/approvals', response_class=HTMLResponse)
def approvals_page(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        _run_by_code(conn, user, code)
    return HTMLResponse(APPROVALS_PAGE.read_text(encoding='utf-8'), headers={'Cache-Control': 'no-store'})


@router.get('/runs/{code}/approvals/news')
def approvals_news(code: str, vw2_session: str | None = Cookie(default=None)):
    """Asked every few seconds by an open page: one read of the database, no lock, no write."""
    from fastapi.responses import JSONResponse
    from . import approvals
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    with db_connect() as conn:
        return JSONResponse({'mark': _page_call(lambda: approvals.news(conn, _run_by_code(conn, user, code)['id']), 'approvals news')})


@router.get('/runs/{code}/approvals/data')
def approvals_data(code: str, vw2_session: str | None = Cookie(default=None)):
    """The round, the saved answers and the links of its pictures and videos. It never waits for the film's lock (design/92)."""
    from fastapi.responses import JSONResponse
    from . import approvals
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
        at_visuals = run['status'] != 'closed' and core.next_for(conn, run)['stage'] == 'visuals'
        out = _page_call(lambda: approvals.data(conn, storage(), user, run, core.current_outputs(conn, run['id']), at_visuals and core.try_lock(conn, run['id']), at_visuals), 'approvals data')
        out['mark'] = _page_call(lambda: approvals.news(conn, run['id']), 'approvals data')
    if out.get('round'):   # the pictures and the videos are links of this server (before: fetched and uploaded to the artifact page by the tool)
        out['pictures'] = {p['code']: {'thumb': _file_link(code, p['thumb']), 'zoom': _file_link(code, p['zoom'])} for p in out['round'].pop('pictures', None) or []}
        out['videos'] = {v['code']: _file_link(code, v['key']) for v in out['round'].pop('videos', None) or []}
    return JSONResponse(core.jsonable(out))


@router.post('/runs/{code}/approvals/act')
async def approvals_act(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    from starlette.concurrency import run_in_threadpool
    body = await request.json()
    return await run_in_threadpool(_page_call, lambda: _approvals_act(code, vw2_session, body if isinstance(body, dict) else {}), 'approvals act')   # something unexpected in a save, an undo or a Send: the server's one plain sentence


def _approvals_act(code, vw2_session, body):
    """`save` and `undo`: one answer, at the click, without the film's lock (a click never waits). `send`: every saved answer recorded in one call,
    behind the gate of the visuals step and a receipt (pressed twice, or sent again after a lost connection, it is recorded once)."""
    import uuid
    from fastapi.responses import JSONResponse
    from . import approvals, visuals_stage as V
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    act = body.get('act')
    with db_connect() as conn:
        if act == 'save':
            run = _run_by_code(conn, user, code)
            out = {'answer': approvals.save(conn, user, run, body.get('answer'))}
        elif act == 'undo':
            run = _run_by_code(conn, user, code)
            out = approvals.undo(conn, user, run, body.get('key'))
        elif act == 'send':
            try:
                rid = str(uuid.UUID(str(body.get('request_id'))))
            except ValueError:
                raise Problem(400, 'BAD_REQUEST', 'The page sent no request id. Reload the page and press Send again.')
            run0 = _run_by_code(conn, user, code)
            ticket = approvals.step_ticket(conn, run0['id']) if run0.get('status') != 'closed' and core.next_for(conn, run0)['stage'] == 'visuals' else None
            if ticket is not None:
                run, out = run0, approvals.page_held_by_ticket(ticket)
            else:
                run = _run_at(conn, user, code, 'visuals')
                store = storage()
                V.need_free(conn, store, run, [])
                sent = lambda: approvals._brief(approvals.send(conn, store, user, run, core.current_outputs(conn, run['id'])))
                out = core.with_receipt(conn, user, {'request_id': rid, 'page': 'approvals', 'run': str(run['id'])}, lambda: (200, _page_call(sent, 'approvals send')))[1]
        else:
            raise Problem(400, 'BAD_REQUEST', 'Unknown action.')
        out = {**out, 'mark': approvals.news(conn, run['id'])}
    return JSONResponse(core.jsonable(out))


@router.post('/runs/{code}/approvals/own')
async def approvals_own(request: Request, code: str, vw2_session: str | None = Cookie(default=None), x_file_name: str | None = Header(default=None)):
    """One picture of the operator's, as the file's own bytes: held on the server until Send (`approvals.hold`); nothing takes effect here."""
    from urllib.parse import unquote
    from starlette.concurrency import run_in_threadpool
    from . import approvals, visuals_stage as V
    if int(request.headers.get('content-length') or 0) > V.OWN_PICTURE_MAX:
        raise Problem(413, 'PICTURE_TOO_LARGE', approvals.PICTURE_TOO_LARGE)
    content = await request.body()
    return await run_in_threadpool(_page_call, lambda: _approvals_own(code, vw2_session, content, unquote(x_file_name or '')), 'approvals own')


def _approvals_own(code, vw2_session, content, name):
    from fastapi.responses import JSONResponse
    from . import approvals
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
    held = approvals.hold(storage(), run, content, name)
    return JSONResponse({'id': held['id'], 'name': held['name'], 'url': _file_link(code, held['key'])})


@router.get('/runs/{code}/review', response_class=HTMLResponse)
def review_page(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
    return render(request, 'review.html', user=user, run=run)


@router.get('/runs/{code}/master', response_class=HTMLResponse)
def master_page(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    """design/185: the master film in the browser. View only: the approval stays in chat (`vw master record`)."""
    from .stage2 import stage as stage2
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
        view = stage2.master_view(conn, storage(), run)
    return render(request, 'master.html', user=user, run=run, view=view)


@router.get('/runs/{code}/review/data')
def review_data(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    from fastapi.responses import JSONResponse
    from .stage2 import stage as stage2
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
        payload = _review_payload(conn, storage(), run)
    return JSONResponse(core.jsonable(payload))


def _review_payload(conn, store, run):
    from .stage2 import stage as stage2
    nxt = core.next_for(conn, run)
    return {'run': {'code': run['code'], 'title': run['title'], 'status': run['status'], 'stage': nxt.get('stage'), 'open_defects': core.holding(nxt, nxt.get('stage'))},   # release 3, C6
            **stage2.review_view(conn, store, run)}


def _run_at(conn, user, code, stage):
    """The run, locked, when its next step is `stage`: the same gate the API applies (main._stage_run), so the page can never act at the wrong stage."""
    run = core.load_run(conn, user, _run_by_code(conn, user, code)['id'], lock=True, stage=stage)
    if run['status'] == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is closed.')
    nxt = core.next_for(conn, run)
    if nxt['stage'] not in (stage if isinstance(stage, tuple) else (stage,)):   # design/98: a slide answer is taken at options or master
        raise Problem(409, 'NOT_ALLOWED', f"The run is at {nxt['stage']!r}, not {stage!r}; reload the page.")
    return run


@router.post('/runs/{code}/review/act')
async def review_act(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    """design/92: the body is read here; the work, which blocks (database, storage, providers), runs on a worker thread so the one server
    process keeps answering every other request meanwhile."""
    from starlette.concurrency import run_in_threadpool
    body = await request.json()
    return await run_in_threadpool(_review_act, code, vw2_session, body)


def _review_act(code, vw2_session, body):
    """One JSON post per button: {action: 'record', quote} at the options stage; {action: 'decide', slide, decision, note, edit, sub_clip_id} at the
    master stage; SK, 23 Nov 2026: {action: 'others', slide} lists the other clips of a row and {action: 'room', slide} says what a trim can take
    (both reads). Each calls the server function the vw tool calls (`vw options record`, `vw master decide`, `vw master others`)."""
    from fastapi.responses import JSONResponse
    from .stage2 import stage as stage2
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    action = body.get('action')
    with db_connect() as conn:
        if action == 'record':
            quote = str(body.get('quote') or '').strip()
            if not quote:
                raise Problem(422, 'ACCEPTANCE_REQUIRED', "The operator's words are required to approve the options.")
            run = _run_at(conn, user, code, 'options')
            store = storage()
            out = stage2.record_options(conn, store, user, run, quote)
            return JSONResponse(core.jsonable({'recorded': True, 'version': out['version'], 'view': _review_payload(conn, store, run)}))
        if action == 'decide':
            run = _run_at(conn, user, code, ('options', 'master'))   # design/98: the first answer approves the options
            store = storage()
            out = stage2.decide(conn, store, user, run, body.get('slide'), str(body.get('decision') or ''), str(body.get('note') or ''), body.get('edit') or None,
                                body.get('sub_clip_id') or None)
            return JSONResponse(core.jsonable({**out, 'view': _review_payload(conn, store, run)}))   # design/63 addendum: one round trip per click
        if action == 'others':
            run = _run_at(conn, user, code, ('options', 'master'))
            store = storage()
            return JSONResponse(core.jsonable(stage2.others(store, run, body.get('slide'))))
        if action == 'room':
            run = _run_at(conn, user, code, ('options', 'master'))
            return JSONResponse(core.jsonable(stage2.trim_room(storage(), run, body.get('slide'))))
    raise Problem(404, 'NOT_FOUND', 'No such action.')


@router.get('/runs/{code}/voices2/data')
def voices2_data(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    from fastapi.responses import JSONResponse
    from . import core
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
        return JSONResponse(core.jsonable(_voices2_state(conn, user, run)))


# ---------- design/208: "A word sounds wrong" on a page of its own, for one narration ----------

@router.get('/runs/{code}/voices2/words/{job}', response_class=HTMLResponse)
def voice_words_page(request: Request, code: str, job: str, vw2_session: str | None = Cookie(default=None)):
    user = page_user(vw2_session)
    if not user:
        return login_redirect(request)
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
    return render(request, 'voice_words.html', user=user, run=run, job=job[:64])   # the narration is in the path, so a sign-in comes back to it


def _voice_words_state(conn, store, run, job_id):
    """The page's data: the narration it was opened for, the script, the corrected words, the tries made in this voice, and the time of every word of
    the script in this narration (for "Hear it now"; empty when the narration has none)."""
    import json
    from . import core, voices
    outputs = core.current_outputs(conn, run['id'])
    state = voices.page_state(store, run)
    pre = job_id.startswith('v-')   # design/208 J3: opened for a tried voice, before its first narration ("Check words first" on the Try step)
    if pre:
        tried = next((t for t in state.get('tried') or [] if t.get('voice_id') == job_id[2:]), None)
        if not tried:
            raise Problem(404, 'NO_NARRATION', 'That voice was not tried on this film. Open the word page from the Try step or from a narration\'s row.')
        narr, job = {'voice_id': tried['voice_id'], 'name': tried.get('name')}, {'request': {'voice_id': tried['voice_id']}, 'result': {}, 'created_at': None}
    else:
        narr = next((n for n in state.get('narrations') or [] if str(n.get('job_id')) == job_id), None)
        job = conn.execute("select id, status, request, result, created_at from vw2_jobs where id::text=%s and run_id=%s and stage='voice'", (job_id, run['id'])).fetchone() if narr else None
        if not job or job['status'] != 'ready':
            raise Problem(404, 'NO_NARRATION', 'That narration is not on this film, or is not ready. Open the word page from a narration\'s row.')
    script, _ = voices.script_text(store, outputs)
    text = script['spoken_text']
    result = job['result'] or {}
    try:
        times = voices.token_times(json.loads(store.get(result['timing_key']).decode('utf-8')), text) if result.get('timing_key') else []
    except (Problem, ValueError, KeyError):
        times = []
    voice_id = job['request'].get('voice_id')
    rows = conn.execute("select id, status, request, result, error, created_at from vw2_jobs where run_id=%s and stage='voice' and request->'pronounce' is not null "
                        "and request->>'voice_id'=%s order by created_at", (run['id'], voice_id)).fetchall()
    tries = [{'id': str(j['id']), 'status': j['status'], **{k: j['request']['pronounce'].get(k) for k in ('word', 'say_as', 'alone', 'as_written')},
              'audio_key': (j['result'] or {}).get('audio_key'), 'error': j['error'], 'created_at': j['created_at'].isoformat()} for j in rows]
    words = voices.words_view(store, run, text)
    closed = any(o['stage'] == 'voice' and o['unit'] is None for o in outputs)
    said = voices.words_doc(store, run)
    own = [n for n in state.get('narrations') or [] if n.get('voice_id') == narr.get('voice_id')]
    newest = own[-1] if own else None   # design/208: a newer narration of this voice that already has the words
    newer = {'job_id': newest['job_id'], 'number': newest.get('number')} if newest and newest['job_id'] != job_id and not voices.narration_behind(newest, said) else None
    making = bool(conn.execute("select 1 from vw2_jobs where run_id=%s and stage='voice' and request->>'kind'='narration' and status = any(%s) limit 1",
                               (run['id'], ['queued', 'running', 'storage_pending'])).fetchone())
    return {'run': {'code': run['code'], 'title': run.get('title')}, 'closed': closed, 'script_text': text, 'words': words, 'tries': tries, 'times': times, 'making': making, 'pre': pre,
            'narration': {'job_id': job_id, 'voice_id': voice_id, 'name': narr.get('name'), 'number': narr.get('number'), 'made_at': job['created_at'].isoformat() if job['created_at'] else None,
                          'audio_key': result.get('audio_key'), 'behind': (not pre) and voices.narration_behind(narr, said), 'newer': newer}}


@router.get('/runs/{code}/voices2/words/{job}/data')
def voice_words_data(request: Request, code: str, job: str, vw2_session: str | None = Cookie(default=None)):
    from fastapi.responses import JSONResponse
    from . import core
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    with db_connect() as conn:
        run = _run_by_code(conn, user, code)
        return JSONResponse(core.jsonable(_voice_words_state(conn, storage(), run, job[:64])))


@router.get('/voices2/search')
def voices2_search(request: Request, vw2_session: str | None = Cookie(default=None)):
    from fastapi.responses import JSONResponse
    from . import elevenlabs, voices
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    qp = request.query_params
    q = {'tab': qp.get('tab') if qp.get('tab') in ('explore', 'mine', 'favourites') else 'explore', 'search': (qp.get('search') or '')[:200], 'language': (qp.get('language') or '')[:30],
         'accent': (qp.get('accent') or '')[:80], 'gender': (qp.get('gender') or '')[:20], 'age': (qp.get('age') or '')[:20],
         'use_case': qp.get('use_case') if qp.get('use_case') in elevenlabs.USE_CASES else '', 'category': qp.get('category') if qp.get('category') in ('professional', 'famous', 'high_quality') else '',
         'sort': qp.get('sort') or 'trending', 'page': max(0, min(int(qp.get('page') or 0), 500))}
    with db_connect() as conn:
        return JSONResponse(voices.search(conn, elevenlabs.ElevenLabs(), q))


@router.post('/runs/{code}/voices2/act')
async def voices2_act(request: Request, code: str, vw2_session: str | None = Cookie(default=None)):
    """design/92: the body is read here; the work, which blocks (database, storage, providers), runs on a worker thread so the one server
    process keeps answering every other request meanwhile."""
    from starlette.concurrency import run_in_threadpool
    body = await request.json()
    return await run_in_threadpool(_voices2_act, code, vw2_session, body)


def _voices2_act(code, vw2_session, body):
    """One JSON post per button: {action, ...}. Every action calls the same server function the vw tool calls."""
    import uuid
    from fastapi.responses import JSONResponse
    from . import core, elevenlabs, voices
    from .storage import storage
    user = page_user(vw2_session)
    if not user:
        raise Problem(401, 'SIGN_IN', 'Sign in first.')
    action = body.get('action')
    rid = str(uuid.uuid4())
    provider = elevenlabs.ElevenLabs()
    with db_connect() as conn:
        if action == 'favourite':
            row = voices.set_favourite(conn, provider, user, body['voice_id'], bool(body.get('on', True)), body.get('note') or '')
            voices._SEARCH.clear()
            return JSONResponse({'voice_id': row['voice_id'], 'favourite': row['favourite']})
        if action == 'save':
            lib = body.get('library') or {}
            v = elevenlabs.add_library_voice(provider, lib['public_owner_id'], lib['original_voice_id'])
            voices.remember(conn, v, 'library')
            voices._SEARCH.clear()
            voices._MINE['rows'] = None
            return JSONResponse({'voice_id': v['voice_id'], 'name': v.get('name')})
        if action == 'preview':
            return JSONResponse({'url': voices.preview_link(conn, provider, body['voice_id'])})
        run = core.load_run(conn, user, _run_by_code(conn, user, code)['id'], lock=True, stage='voice')
        outputs = core.current_outputs(conn, run['id'])
        store = storage()
        if action == 'step':
            state = voices.page_state(store, run)
            voices.set_step(state, body['step'])
            voices.save_doc(store, run, 'page.json', state)
            return JSONResponse({'step': state['step']})
        if action == 'tryout':
            rows = voices.tryout(conn, store, user, run, outputs, list(body.get('voice_ids') or []), rid, body.get('settings'))   # design/139 R2
            return JSONResponse({'jobs': [str(r['id']) for r in rows], 'saved': [r['request'].get('name') for r in rows if r['request'].get('saved_from_library')]})
        if action == 'narrate':
            asked = list(body.get('voice_ids') or [])
            rows = voices.narrate_many(conn, store, user, run, outputs, asked, rid, 'page')
            return JSONResponse({'jobs': [str(r['id']) for r in rows], 'same': len(asked) - len(rows)})   # design/192 (voice 1): voices left out, nothing changed
        if action == 'tweaks':
            return JSONResponse(voices.set_tweaks(store, run, outputs, body['voice_id'], list(body.get('tweaks') or [])))
        if action == 'narrate-again':
            row = voices.narrate(conn, store, user, run, outputs, body['voice_id'], rid, 'page', list(body.get('tweaks') or []) or None)
            return JSONResponse({'job': str(row['id'])})
        if action == 'word-hear':   # design/194: the same three functions `vw voice pronounce` calls
            return JSONResponse(voices.try_word(conn, store, user, run, outputs, body['voice_id'], body.get('word'), body.get('say_as'), rid, bool(body.get('alone')), bool(body.get('as_written'))))
        if action == 'word-cost':   # design/208: what a try would cost and whether it was made before; nothing is sent
            return JSONResponse(voices.try_preview(conn, store, run, outputs, body['voice_id'], body.get('word'), body.get('say_as'), bool(body.get('alone')), bool(body.get('as_written'))))
        if action == 'word-suggest':   # design/208 J4: spellings to start from; nothing is sent to the voice
            return JSONResponse(voices.suggest_spellings(store, outputs, body.get('word')))
        if action == 'word-final':
            return JSONResponse(voices.finalise_word(store, user, run, outputs, body.get('word'), body.get('say_as')))
        if action == 'word-remove':
            return JSONResponse(voices.remove_word(store, user, run, outputs, body.get('word')))
        if action == 'final':
            out = voices.finalise(conn, store, user, run, outputs, body['job_id'], body.get('quote') or '', 'page')
            return JSONResponse({'recorded': True, 'next': (out.get('next') or {}).get('stage')})
        raise Problem(404, 'NOT_FOUND', 'No such action.')


# ---------- public mobile shoot card (`/shoot/{token}`, design/229) ----------

SHOOT_HEADERS = {
    'Cache-Control': 'no-store',
    'X-Robots-Tag': 'noindex, nofollow',
    'Referrer-Policy': 'no-referrer',
}


@router.get('/shoot/{token}', response_class=HTMLResponse)
def public_shoot_card(token: str):
    from . import shotlist
    from .storage import storage
    try:
        html_doc = shotlist.load_public_card(storage(), token)
        return HTMLResponse(html_doc, status_code=200, headers=SHOOT_HEADERS)
    except Problem as exc:
        msg = _html_escape(exc.message)
        err_html = (
            '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Shoot Card Unavailable</title>'
            '<style>body{font:16px/1.45 system-ui,sans-serif;background:#f1f5f9;color:#0f172a;padding:28px 16px;margin:0;}'
            '.card{max-width:420px;margin:24px auto;background:#fff;border-radius:14px;padding:20px;border:1px solid #cbd5e1;}</style>'
            f'</head><body><div class="card"><h2>Shoot card unavailable</h2><p>{msg}</p></div></body></html>'
        )
        return HTMLResponse(err_html, status_code=exc.status, headers=SHOOT_HEADERS)


def _html_escape(s: str) -> str:
    import html as _h
    return _h.escape(str(s or ''))


@router.get('/shoot/{token}/notes')
def get_public_shoot_notes(token: str):
    from . import shotlist
    from .storage import storage
    return JSONResponse(shotlist.load_notes(storage(), token), headers=SHOOT_HEADERS)


@router.post('/shoot/{token}/notes')
async def post_public_shoot_notes(token: str, request: Request):
    import json
    from . import shotlist
    from .storage import storage
    if int(request.headers.get('content-length') or 0) > shotlist.SHOTLIST_NOTES_MAX_BYTES:
        raise Problem(413, 'BODY_TOO_LARGE', 'Shoot card notes exceed 64 KB.')
    raw = await request.body()
    if len(raw) > shotlist.SHOTLIST_NOTES_MAX_BYTES:
        raise Problem(413, 'BODY_TOO_LARGE', 'Shoot card notes exceed 64 KB.')
    try:
        payload = json.loads(raw or b'{}')
    except ValueError:
        raise Problem(422, 'SHOTLIST_NOTES', 'Invalid JSON body.') from None
    from starlette.concurrency import run_in_threadpool
    merged = await run_in_threadpool(shotlist.save_notes, storage(), token, payload)
    return JSONResponse(merged, headers=SHOOT_HEADERS)
