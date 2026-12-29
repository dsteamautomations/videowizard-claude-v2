"""VideoWizard v2 server. Routes are thin: auth, body checks, one transaction, delegate to core."""
import json
from datetime import datetime, timezone
from typing import Any, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, Request
from fastapi.staticfiles import StaticFiles
from pathlib import Path
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response as RawResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import analysis_jobs, auth, brandlib, connect, core, corrections, drawings, elevenlabs, film, files, guide, jobs, library, runlog, shotlist, visuals_stage, voices, web, worker
from .stage2 import stage as stage2
from .stage3 import assembly as stage3, delivery as deliv
from .stage3 import assembly as stage3, delivery as deliv
from .stage3 import assembly as stage3, delivery as deliv
from .storage import storage
from .config import settings
from . import db as db_module
from .db import connect as db_connect, migrate
from psycopg_pool import PoolTimeout
from .errors import Problem


class Response(JSONResponse):
    def render(self, content):
        return json.dumps(core.jsonable(content)).encode()


from contextlib import asynccontextmanager


@asynccontextmanager
async def lifespan(_app):
    if settings().DATABASE_URL:
        migrate()
    yield


app = FastAPI(title='VideoWizard v2', default_response_class=Response, lifespan=lifespan)
app.mount('/static', StaticFiles(directory=str(Path(__file__).resolve().parent / 'static')), name='static')
app.include_router(web.router)
app.include_router(files.router)


PLUGIN_FREE = ('/api/meta', '/api/auth/', '/api/connect')   # design/95 F5: what an old plugin may still reach: the version, signing in, connecting


def plugin_refusal(path, sent, minimum):
    """design/95 F5: an /api/ call from a plugin older than the minimum, or one that sends no version (0.39.0 and before), is told to update."""
    if not path.startswith('/api/') or path.startswith(PLUGIN_FREE):
        return None
    try:
        if sent and tuple(int(x) for x in sent.strip().split('.')[:3]) >= tuple(int(x) for x in minimum.split('.')):
            return None
    except ValueError:   # not a version: treated as an old plugin
        pass
    return (f'Your vw plugin ({sent or "0.39.0 or older"}) is older than this server needs ({minimum}): update it and restart Claude Code, '
            'then run the same command again.')


@app.middleware('http')
async def plugin_version_gate(request, call_next):
    message = plugin_refusal(request.url.path, request.headers.get('X-VW-Plugin'), settings().PLUGIN_MIN_VERSION)
    if message:
        return JSONResponse({'code': 'PLUGIN_TOO_OLD', 'message': message, 'required': settings().PLUGIN_MIN_VERSION}, status_code=426)
    return await call_next(request)


@app.middleware('http')
async def decision_log(request, call_next):
    """design/142 R1: every write under /api/runs/{run}/ and every refusal is one entry of the run's decision log, written on its own connection.
    Release 3, E1: a refused read of a run too (its small JSON answer is read; an answered read, a file among them, passes untouched)."""
    if request.method == 'GET' and runlog.PATH.match(request.url.path):
        response = await call_next(request)
        if response.status_code < 400:
            return response
        raw = b''.join([c async for c in response.body_iterator])
        try:
            parsed = json.loads(raw) if 'json' in (response.headers.get('content-type') or '') else {}
        except ValueError:
            parsed = {}
        entry = runlog.entry_from(request.url.path, {}, response.status_code, parsed, read=True)
        if entry:
            await run_in_threadpool(runlog.write_apart, entry)
        return RawResponse(content=raw, status_code=response.status_code, headers=dict(response.headers), media_type=response.media_type)
    if (request.method not in ('POST', 'PUT', 'PATCH', 'DELETE') or not (runlog.PATH.match(request.url.path) or runlog.PAGE.match(request.url.path))
            or request.url.path.endswith('/logs/timing')):   # 29 Dec 2026: the timing file is no decision of the film: no row, and its 2 MB is not read a second time here
        return await call_next(request)
    body = {}
    if 'json' in (request.headers.get('content-type') or ''):
        try:
            body = json.loads(await request.body() or b'{}')
        except ValueError:
            body = {}
    response = await call_next(request)
    chunks = [c async for c in response.body_iterator]
    raw = b''.join(chunks)
    try:
        parsed = json.loads(raw) if 'json' in (response.headers.get('content-type') or '') else {}
    except ValueError:
        parsed = {}
    entry = runlog.entry_from(request.url.path, body, response.status_code, parsed)
    if entry:
        await run_in_threadpool(runlog.write_apart, entry)
    return RawResponse(content=raw, status_code=response.status_code, headers=dict(response.headers), media_type=response.media_type)


@app.middleware('http')
async def page_ticket_gate(request, call_next):
    """design/192 (voice 4): a page opened with ?ticket= signs the browser in (one use, ten minutes) and lands on the page without the ticket. The landing is a
    small page that moves on by itself, not a redirect: the cookie is same-site only, and a redirect from a link clicked elsewhere would not carry it.
    A used or expired ticket lands on the same page, which asks for the sign-in as before."""
    ticket = request.query_params.get('ticket') if request.method == 'GET' and not request.url.path.startswith('/api/') else None
    if not ticket:
        return await call_next(request)
    from fastapi.responses import HTMLResponse
    try:
        token = await run_in_threadpool(auth.exchange_ticket, ticket)
    except Exception:   # noqa: BLE001  the page then asks for the sign-in, as it did before tickets
        token = None
    response = HTMLResponse(auth.landing_page(request.url.path, request.query_params.multi_items()))
    if token:
        response.set_cookie(web.COOKIE, token, httponly=True, samesite='strict', secure=settings().APP_ORIGIN.startswith('https'), max_age=settings().SESSION_HOURS * 3600)
    return response


db_module.SIZE = settings().DB_POOL_WEB


@app.exception_handler(PoolTimeout)
def pool_busy(request, exc):   # row 638: every connection is out; the plain busy answer, never a server error
    stats = db_module._pool().get_stats()
    if stats.get('pool_size', 0) < stats.get('pool_max', 0):   # not full: the database itself did not answer, which is a fault to report
        return Response({'code': 'SERVER_ERROR', 'message': 'The server could not reach its database.'}, status_code=500)
    return Response({'code': 'RUN_BUSY', 'message': 'The server is busy with earlier requests, so this one was not done. Wait a minute and send it again. This is not a defect.'}, status_code=409)


@app.exception_handler(Problem)
def problem(request, exc: Problem):
    return Response({'code': exc.code, 'message': exc.message, **exc.extra}, status_code=exc.status)


def db():
    with db_connect() as conn:
        yield conn


DB = Depends(db)
User = auth.User


def size_guard(request: Request):
    if int(request.headers.get('content-length') or 0) > settings().MAX_BODY_BYTES:
        raise Problem(413, 'BODY_TOO_LARGE', 'Store large content as a file; the database keeps only hashes and a short summary.')


def plan_size_guard(request: Request):   # defect 41: the visual plan is saved to storage, so its limit is the plan's, not the database's
    if int(request.headers.get('content-length') or 0) > settings().PLAN_MAX_BODY_BYTES:
        raise Problem(413, 'BODY_TOO_LARGE', f'The plan is over {settings().PLAN_MAX_BODY_BYTES // (1024 * 1024)} MB; split long text out of it.')


PLANNING_RETIRED = 'The planning stage is retired with procedure version 1; films on version 3 use options and master (`vw options`, `vw master`).'
OPTION_NUMBER_RETIRED = 'option_number is retired; answer by slide (`slide`, a label such as 2 or 2B).'


class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Login(Strict):
    username: str
    password: str
    kind: Literal['browser', 'executor'] = 'browser'


class Write(Strict):
    request_id: UUID


class Close(Write):
    drop: str | None = None   # the operator's words that a language version is not wanted


class NewRun(Write):
    client: str = Field(min_length=1, max_length=200)
    title: str = ''
    procedure_version: str | None = None
    image_provider: Literal['openai', 'gemini']   # design/120: required; the run's image model, never changed afterwards
    drawn_route: Literal['svg', 'motion'] = 'motion'   # design/130 §12 (SK, 1 Nov 2026): HyperFrames by default; svg, the older way, kept until the pilot passes; never changed afterwards


class FileRef(Strict):
    name: str
    key: str
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    bytes: int = Field(ge=0)
    receipt: bool = False
    location: Literal['local', 'storage'] = 'local'


class Sign(Write):
    stage: str
    name: str


class Receipt(Write):
    key: str
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    bytes: int = Field(ge=0)


class Job(Write):
    stage: str
    provider: Literal['elevenlabs']
    request: dict[str, Any]


class Resolve(Write):
    note: str | None = None


class AnalysisPolicy(Write):
    camera_audio: Literal['allowed', 'excluded'] | None = None
    show_speaker_video: bool | None = None
    waived_risk_flags: list[str] | None = None
    note: str = ''


class AnalysisStart(Write):
    camera_audio: Literal['allowed', 'excluded'] | None = None   # design/42 6.2: the media stage's answer when absent
    understand_audio: bool = True
    film_type: str = ''
    exclude: list[str] = []
    again: bool = False
    duplicates: Literal['keep', 'skip'] | None = None   # design/147 L2: the operator's one answer on clips the library already holds


class Note(Write):
    note: str | None = None


class VisualPlan(Write):
    plan: dict[str, Any]
    pictures: list[str] | None = None   # SK, 23 Nov 2026 (no footage, release 3): the pictures in the run folder's in/, as the tool lists them
    answers: str = Field(default='', max_length=200)   # release 3, C2: the item of a question the operator answered; the proposal that follows it (`vw visuals propose --answers`)


class VisualSelect(Write):
    choices: dict[str, str]


class VisualAccept(Write):
    gap_ids: list[str]
    quote: str = Field(min_length=1)


class ReferenceAdd(Write):
    element_id: str
    name: str
    kind: Literal['frame', 'supplied', 'web']
    subject: str
    content_base64: str = ''
    source_media_id: str | None = None
    requested_s: float | None = None
    source_url: str = ''
    selection_reply: str = ''


class ImageGenerate(Write):
    element_id: str
    name: str
    kind: Literal['isolated', 'sheet', 'keyframe', 'state', 'style', 'component']   # design/65: a state of a graphic sequence; design/89 C2: the style sheet; design/117 P1: a component
    subject: str
    prompt: str = Field(min_length=1, max_length=8000)
    parents: list[str] = []
    crops: dict[str, dict] | None = None   # design/119 rule 1: {parent id: {left, top, width, height}}
    model: str | None = None
    size: str | None = None
    quality: str | None = None
    answer: dict | None = None   # design/68 L5: the library's answer form
    variants: int | None = None            # design/86 K4
    end_prompt: str | None = Field(default=None, max_length=8000)   # design/86 K1
    end_answer: dict | None = None
    fix_of: str | None = None              # design/86 K2
    shot_id: str | None = None             # design/91 N8: the shot this picture is for
    golden: bool = False                   # design/111 F11: the element's golden picture
    region: dict | None = None             # design/111 F11: an edit's region, fractions of the frame
    end_region: dict | None = None         # design/111 F11: the end's region, written with the start
    role: Literal['start', 'end'] | None = None   # design/106 T1, defect 35: sent by `vw visuals image --role`; the model refused it


class ReferenceApprove(Write):
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    quote: str = ''   # design/99 C2: the click is the verdict


class BindBody(Write):
    shot_id: str
    references: dict[str, list[str]]
    subject_selectors: dict[str, dict[str, str]] = {}
    quote: str = ''   # design/45 10.4: the approved references are the yes


class StillBody(Write):
    shot_id: str
    reference_id: str
    quote: str = ''   # design/99 C2
    reuse: str | None = None          # design/89 H2: why the same footage again
    considered: str | None = None     # the reimagined shot considered, and why it adds nothing
    crop: list[float] | None = None   # H4: the different framing, x, y, w, h
    move: str | None = None           # design/94 R1.7: the operator's words for moving a picture made for another shot


class ClipBody(Write):   # design/89 B3
    shot_id: str
    clip_id: str = ''
    in_s: float = Field(default=0, ge=0)
    quote: str | None = ''   # phase 4 part E: a missing quote is refused by the server in plain words (`visuals_stage.QUOTE_NEEDED`), never "Input should be a valid string"
    propose: list[dict] | None = None   # phase 4 part E: the assistant's stretches for a footage shot: [{clip, at_s, why}]
    reuse: str | None = None
    considered: str | None = None
    crop: list[float] | None = None


class UnplaceBody(Write):   # design/99 C2: Remove is a click
    shot_id: str
    quote: str = ''


class ReuseApprove(Write):   # design/89 H7: the operator's own words for a proposed reuse
    shot_id: str
    quote: str = Field(min_length=1)


class Likeness(Write):   # design/207 (D1): the operator's yes that they have a person's permission, or the person made a stand-in again
    element_id: str
    quote: str = ''
    stand_in: bool = False


class SpecApprove(Write):   # design/89 D4: the operator approves a drawing spec as a table; design/106 D4: no words needed; design/111 F10: 'element:E' for a material spec
    shot_id: str
    quote: str = ''


class RefNote(Write):   # design/106 N4: a saved picture's note, until its sheet is made
    note: str = Field(default='', max_length=500)


class SpecsApprove(Write):   # design/106 D5: every spec of the run at once
    quote: str = ''


class SpecCorrection(Write):   # design/106 D4: a correction, never typed sizes
    shot_id: str
    words: str = Field(min_length=1, max_length=2000)


class MeasureBody(Write):   # design/89 D2: sizes read off approved footage frames
    reference_ids: list[str] = Field(min_length=1, max_length=6)
    question: str = Field(min_length=1, max_length=1000)


class TreatmentBody(Write):   # design/65 B6: a document without words is the draft the page shows; words without a document record the draft
    document: dict[str, Any] | None = None
    quote: str = ''
    accept: list[str] = []      # design/124 Change 6: lines of the draft (direction, G1, ...) accepted
    send_back: list[str] = []   # lines sent back with notes
    notes: str = ''


class BoardsBody(Write):   # SK, 23 Nov 2026 (no footage, release 2b)
    make: str = Field(default='', max_length=40)   # '': what there is and its cost; 'all': the missing boards; a board's id: that board again


class SequenceBody(Write):    # design/65 B2'
    shot_id: str
    reference_ids: list[str] = Field(default_factory=list, max_length=12)   # design/94 A2: the server's order when left out
    quote: str = ''   # design/99 C2


class ReferenceReject(Write):   # design/74 L7; design/99 C3: the reason is optional
    notes: str = ''
    quote: str = ''


class GapRevise(Write):   # design/76 (L32)
    gap_id: str
    notes: str = ''
    quote: str = Field(min_length=1)


class SearchBody(Write):   # design/73 R3
    element_id: str
    keywords: str = Field(min_length=1, max_length=120)
    source: str = Field(default='', max_length=40)   # design/121 change 5: the stock search's word, outside the six
    quote: str = ''   # design/99 C4: the click is the yes


class PickBody(Write):     # design/73 R4
    search_id: str
    picks: list[dict[str, Any]] = Field(min_length=1, max_length=10)
    quote: str = ''   # design/99 C5


class NothingFits(Write):  # design/73 R4b
    search_id: str
    reason: str = Field(min_length=1)


class Ask(Write):   # design/110 rule 0
    item: str
    question: str = Field(min_length=1, max_length=2000)
    choices: list[str]
    cost_inr: float | None = None
    keeps: str | None = None   # release 1 of 27 Nov 2026, part F


class CorrectionAnswer(Write):   # row 627, fix 6: the operator's answer after a correction on a reference
    elements: list[str]
    decision: str
    quote: str = ''
    shots: list[str] = []


class Answer(Write):   # design/110 rule 0
    item: str
    answer: str = Field(max_length=2000)


class RoundUndo(Write):   # design/110 rule 0
    quote: str = ''


class NotThis(Write):   # design/111 F12
    element_id: str


class PushPlace(Write):   # 9 Dec 2026: where a still's strong push-in ends, or (18 Dec 2026) off=True/False to switch it off or back on
    shot_id: str = Field(min_length=1, max_length=120)
    x: float | None = None
    y: float | None = None
    off: bool | None = None
    quote: str = Field(default='', max_length=600)


class RoundStart(Write):   # design/79 Q1; defect 105 (0.147.4): raised 80 -> 120 for longer 7+ min films
    elements: list[dict[str, Any]] = Field(min_length=1, max_length=120)


class RoundDone(Write):
    verdicts: dict[str, dict[str, Any]]
    quote: str = ''   # design/99 C6


class RoundPicks(Write):
    picks: dict[str, list[dict[str, Any]]]
    ignore: list[str] = []   # design/121 change 1: the searched things answered with Ignore this
    quote: str = ''   # design/99 C6


class RoundSets(Write):   # design/151: the one-shot verdicts on the sets
    verdicts: dict[str, dict[str, Any]]
    quote: str = ''


class RoundAnswer(Write):   # design/177: one answer of step 2, stored (the page's set_answer)
    element_id: str
    verdict: Literal['yes', 'no', 'correct'] | None = None
    golden: str | None = None
    words: str = ''
    all: bool = False   # design/215: the correction applies to every picture of the thing
    marks: dict[str, list[dict[str, Any]]] | None = None   # Minor corrections as an edit: the operator's marks per picture (ref_sets.marks_checked)
    every: bool | None = None   # the tick "the same correction in every picture of this set"; None is ticked


class RoundAside(Write):   # design/177: a set never made, set aside at step 2, or brought back
    element_id: str
    words: str = ''
    back: bool = False


class OwnPicture(Write):   # design/177: the operator's own picture of an element or (release 0.149.0) a shot: a file or an https link
    element_id: str = ''
    shot_id: str = ''
    content_base64: str = ''
    url: str = ''
    name: str = ''
    words: str = Field(default='', max_length=300)   # VW-25 issue 11: the operator's comment given with the picture (visuals_stage.OWN_WORDS_MAX)


class GeneratorBody(Write):
    shot_id: str
    provider: str
    model: str


class PrepareTake(Write):
    shot_id: str
    start_image: str
    end_image: str | None = None
    motion_prompt: str = Field(min_length=1, max_length=16000)
    subject_reconciliation: dict[str, str]
    continuity_notes: str = ''
    duration_seconds: int | None = None
    aspect_ratio: Literal['16:9', '9:16'] | None = None   # design/139 R1: when left out, the AI video shape the operator recorded
    resolution: Literal['720p', '1080p'] | None = None
    answer: dict | None = None   # design/68 L5


class ShotBody(Write):
    shot_id: str


class TakeReview(Write):
    job_id: UUID
    decision: Literal['accepted', 'rejected']
    notes: str = ''          # design/99 C3: a take's reason is optional
    timing_notes: str = ''
    quote: str = ''


class TakeSelect(Write):
    job_id: UUID
    quote: str = ''   # design/99 C2
    notes: str = ''          # design/45 10.4: with notes, the accepted review is recorded in the same call
    timing_notes: str = ''
    in_s: float | None = Field(default=None, ge=0, le=60)   # integration step E: where the take starts in its slot


class AssetBody(Write):
    shot_id: str
    key: str
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    bytes: int = Field(ge=1)
    kind: Literal['movie', 'still']
    quote: str = Field(min_length=1)
    made: str = ''   # integration step A: how the file was made; required (an older tool that sends none is refused with the way to give it)


class GapBody(Write):
    gap_id: str | None = None
    gap_ids: list[str] = []   # design/45 10.4: several gaps, or ['all']
    quote: str = Field(min_length=1)


class Quote(Write):
    quote: str = Field(min_length=1)


class OptionsDoc(Write):
    document: dict[str, Any]


class ScenesBody(Write):
    document: dict[str, Any]
    quote: str = ''   # the stage refuses an empty one with a readable message


class StillsBody(Write):   # design/142 R6: the shot as cut
    sub_clip_id: str
    in_frame: int = Field(ge=0)
    out_frame: int = Field(gt=0)
    step_s: Literal[0.5, 1.0] = 1.0


class FramesBody(Write):
    sub_clip_id: str
    edge: Literal['in', 'out'] = 'in'


class RenderBody(Write):
    film: Literal['review', 'master']


class DecideBody(Write):
    slide: str | int   # design/44 8.1: a label such as '2' or '2B'; an integer from an older plugin is accepted

    @model_validator(mode='before')
    @classmethod
    def _option_number_retired(cls, v):   # design/35 Old ways 5
        if isinstance(v, dict) and 'option_number' in v:
            raise Problem(422, 'RETIRED', OPTION_NUMBER_RETIRED)
        return v
    action: str   # design/127: KEEP, REJECT or TRIM; 23 Nov 2026: SWAP; the retired KEEP_WITH_EDIT and DROP are refused by name in stage2.decide
    note: str = ''
    edit: str | None = None   # a TRIM: "start:<seconds>,end:<seconds>"
    sub_clip_id: str | None = None   # a SWAP: the piece chosen under Other clips


class RuleBody(Write):
    rule: str = Field(min_length=1, max_length=2000)
    quote: str = ''   # design/43 7.5: the operator's confirmation


class ChooseBody(Write):
    shot_id: str
    offset_frames: int = 0
    end_policy: Literal['trim', 'hold_last'] = 'trim'
    accept_as_is: bool = False


class StabBody(Write):
    sub_clip_id: str
    choice: Literal['leave', 'ffmpeg']


class ReviewBody(Write):
    decision: Literal['accepted', 'changes', 'rejected']
    notes: str = ''
    frame_notes: list[dict[str, Any]] = []
    quote: str = Field(min_length=1)


class ReserveBody(Write):
    machine: str = Field(min_length=1)
    authorization: str = ''


class MarkBody(Write):
    machine: str = Field(min_length=1)
    state: Literal['dispatched', 'reported', 'closed']
    report: dict[str, Any] | None = None
    note: str = ''


class ChooseBody(Write):
    shot_id: str
    offset_frames: int = 0
    end_policy: Literal['trim', 'hold_last'] = 'trim'
    accept_as_is: bool = False


class StabBody(Write):
    sub_clip_id: str
    choice: Literal['leave', 'ffmpeg']


class ReviewBody(Write):
    decision: Literal['accepted', 'changes', 'rejected']
    notes: str = ''
    frame_notes: list[dict[str, Any]] = []
    quote: str = Field(min_length=1)


class ReserveBody(Write):
    machine: str = Field(min_length=1)
    authorization: str = ''


class MarkBody(Write):
    machine: str = Field(min_length=1)
    state: Literal['dispatched', 'reported', 'closed']
    report: dict[str, Any] | None = None
    note: str = ''


class ChooseBody(Write):
    shot_id: str
    offset_frames: int = 0
    end_policy: Literal['trim', 'hold_last'] = 'trim'
    accept_as_is: bool = False


class StabBody(Write):
    sub_clip_id: str
    choice: Literal['leave', 'ffmpeg']


class ReviewBody(Write):
    decision: Literal['accepted', 'changes', 'rejected']
    notes: str = ''
    frame_notes: list[dict[str, Any]] = []
    quote: str = Field(min_length=1)


class ReserveBody(Write):
    machine: str = Field(min_length=1)
    authorization: str = ''


class MarkBody(Write):
    machine: str = Field(min_length=1)
    state: Literal['dispatched', 'reported', 'closed']
    report: dict[str, Any] | None = None
    note: str = ''


class LibraryAdd(Strict):
    public_owner_id: str
    voice_id: str


class Favourite(Strict):   # design/52 A
    voice_id: str
    on: bool = True
    note: str = ''


class VoiceId(Strict):
    voice_id: str


class Direction(Write):
    chosen: Literal['best_fit', 'experimental', 'none']
    register_tag: str = Field(default='', alias='register')   # design/49 L13: no shadowing of the base model's attribute
    items: list[dict[str, Any]] = []
    options: dict[str, Any] = {}
    registers: dict[str, Any] = {}
    kind_of_film: str = ''
    quote: str = ''
    test_passages: list[dict[str, Any]] = []   # design/54 B
    passage: int | None = None
    model_config = ConfigDict(extra='forbid', populate_by_name=True)


class VoiceIds(Write):
    voice_ids: list[str] = Field(min_length=1, max_length=6)
    settings: dict[str, Any] | None = None   # design/139 R2: Eleven v4 stability and similarity for a tryout


class Step(Write):
    step: str


class Tweaks(Write):
    voice_id: str
    tweaks: list[dict[str, Any]] = []


class Narrate(Write):
    voice_id: str
    tweaks: list[dict[str, Any]] | None = None


class Final(Write):
    job_id: UUID
    quote: str


class Output(Write):
    stage: str
    unit: str | None = None
    files: list[FileRef] = []
    summary: dict[str, Any] = {}
    accepted_quote: str | None = None


class Revise(Write):
    stage: str
    unit: str | None = None
    confirm_quote: str | None = None


class Decide(Write):
    stage: str
    unit: str | None = None
    decision: Literal['retry', 'revise', 'defect', 'stop']
    note: str | None = None


class Adopt(Write):
    version: str


class Claim(Write):
    machine: str = Field(min_length=1, max_length=120)


class ConnectBegin(Strict):
    request_id: UUID
    token_hash: str = Field(pattern=r'^[0-9a-f]{64}$')


class ConnectApprove(Strict):
    code: str = Field(min_length=9, max_length=9)


class Defect(Write):
    stage: str | None = None
    error: str
    log_excerpt: str | None = None
    shot: str | None = Field(default=None, max_length=80)   # release 3, C6: the shot the defect is about; it holds only that shot


def body_dict(model):
    d = model.model_dump(mode='json')
    d['request_id'] = str(model.request_id)
    return d


# ---------- auth ----------

@app.post('/api/auth/login')
def login(body: Login):
    return Response(auth.sign_in(body.username, body.password, body.kind))


@app.post('/api/auth/logout')
def logout(user=User):
    auth.sign_out(user)
    return {'ok': True}


@app.post('/api/auth/page-ticket', status_code=201)
def page_ticket(user=User):
    """design/192 (voice 4): a one-use ticket for a page link, so the laptop's sign-in covers the browser pages too."""
    return Response(auth.page_ticket(user), status_code=201)


@app.get('/api/auth/me')
def me(user=User):
    return Response({k: user[k] for k in ('id', 'name', 'role', 'kind')})


# ---------- runs ----------

@app.post('/api/runs', status_code=201)
def create_run(body: NewRun, user=User, conn=DB):
    def create():
        run = dict(core.create_run(conn, user, body.title, body.client, body.procedure_version, body.image_provider, body.drawn_route))
        return 201, {**run, 'client_runs': core.client_runs(conn, run['client_id']),            # earlier titles for this client (design/36 1.5)
                     'last_brief': core.last_brief(conn, run['client_id']),                    # what the client said last time (design/37 2.2)
                     'client_rules': core.client_rules(conn, run['client_id']),               # rules learned for the client (design/37 2.3)
                     'last_voice': core.last_voice(conn, run['client_id']),                   # the client's narrator last time (design/39 4.2)
                     'last_category': core.last_category(conn, run['client_id']),             # the category their last film recorded (design/192)
                     'library_chapters': core.library_chapters(conn, run['client_id']),       # the chapter names their stored footage carries (23 Nov 2026)
                     'client_card': auth.client_card(run['client_id'])}                       # what the directory knows (design/50)
    status, resp = core.with_receipt(conn, user, body_dict(body), create)
    return Response(resp, status_code=status)


class Conversion(Write):
    source: str = Field(min_length=1, max_length=20)      # the code of the film to convert (VW-n)
    language: str = Field(min_length=1, max_length=40)
    again: bool = False                                   # the operator's yes to a second version in a language the film already has


@app.post('/api/runs/convert', status_code=201)
def convert_run(body: Conversion, user=User, conn=DB):
    """SK, 1 Dec 2026: "convert an existing film to another language". A new run linked to the source film; the source is only read."""
    from . import language
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (201, dict(language.convert(conn, storage(), user, body.source, body.language, body.again))))
    return Response(resp, status_code=status)


@app.get('/api/clients')
def clients(search: str = '', user=User):
    term = search.strip().lower()
    return Response([r for r in auth.client_directory() if not term or term in r['client_name'].lower()][:50])


class ShotlistPrepare(Strict):   # design/229: read-only pre-shoot prepare (no run, no DB writes)
    client: str | None = Field(default=None, max_length=200)
    new_client: str | None = Field(default=None, max_length=200)


class ShotlistPublish(Strict):   # design/229: storage-backed mobile `/shoot/<token>` publish (zero DB tables)
    title: str = Field(min_length=1, max_length=200)
    client_id: str = Field(default='', max_length=200)
    client_name: str = Field(min_length=1, max_length=200)
    shots_count: int = Field(default=0, ge=0, le=200)
    must_have_count: int = Field(default=0, ge=0, le=200)
    html: str = Field(min_length=40)
    token: str | None = Field(default=None, max_length=64)


class ShotlistRevoke(Strict):
    token: str = Field(min_length=20, max_length=64)


def shotlist_size_guard(request: Request):
    if int(request.headers.get('content-length') or 0) > shotlist.SHOTLIST_PUBLISH_MAX_BYTES:
        raise Problem(413, 'BODY_TOO_LARGE', f'Shoot card HTML exceeds {shotlist.SHOTLIST_PUBLISH_MAX_BYTES // (1024 * 1024)} MB.')


def _request_origin(request: Request) -> str:
    proto = (request.headers.get('x-forwarded-proto') or request.url.scheme or 'https').split(',')[0].strip()
    host = (request.headers.get('x-forwarded-host') or request.headers.get('host') or request.url.netloc or '').split(',')[0].strip()
    return f'{proto}://{host}' if host else settings().APP_ORIGIN


@app.post('/api/shotlist/prepare')
def post_shotlist_prepare(body: ShotlistPrepare, user=User, conn=DB):
    return Response(shotlist.prepare(conn, client=body.client, new_client=body.new_client))


@app.post('/api/shotlist/publish', dependencies=[Depends(shotlist_size_guard)])
def post_shotlist_publish(body: ShotlistPublish, request: Request, user=User):
    return Response(
        shotlist.publish_card(
            storage(),
            user,
            html=body.html,
            title=body.title,
            client_name=body.client_name,
            client_id=body.client_id,
            shots_count=body.shots_count,
            must_have_count=body.must_have_count,
            token=body.token,
            origin=_request_origin(request),
        )
    )


@app.post('/api/shotlist/revoke', dependencies=[Depends(size_guard)])
def post_shotlist_revoke(body: ShotlistRevoke, user=User):
    return Response(shotlist.revoke_card(storage(), user, body.token))


@app.get('/api/runs')
def list_runs(user=User, conn=DB):
    return Response(core.list_runs(conn, user))


@app.get('/api/runs/{run_id}')
def get_run(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    outputs, attempts = core.current_outputs(conn, run_id), core.attempts_for(conn, run_id)
    return Response({**run, 'outputs': outputs, 'attempts': list(attempts.values()), 'languages': core.languages_of(conn, run_id),   # SK, 1 Dec 2026: the film's language versions; a language version's source is in its `film.language_of`
                     'next': core.compute_next(run, core.stage_table(run['procedure_version']), outputs, attempts)})   # from the rows in hand (design/37 2.9)


@app.get('/api/runs/{run_id}/next')
def get_next(run_id: UUID, user=User, conn=DB):
    return Response(core.next_for(conn, core.load_run(conn, user, run_id)))


@app.get('/api/runs/{run_id}/stages/{stage}')
def view_stage(run_id: UUID, stage: str, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    core._stage(core.stage_table(run['procedure_version']), stage, current=lambda: core.next_for(conn, run).get('stage'))
    rows = conn.execute('select * from vw2_stage_outputs where run_id=%s and stage=%s order by created_at', (run_id, stage)).fetchall()
    return Response({'stage': stage, 'outputs': rows})


@app.post('/api/runs/{run_id}/output', status_code=201, dependencies=[Depends(size_guard)])
def post_output(run_id: UUID, body: Output, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)

    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (201, core.output(conn, user, run, body_dict(body))))  # the row carries next (design/36 1.15, 37 2.9)
    return Response(resp, status_code=status)


@app.post('/api/runs/{run_id}/revise')
def post_revise(run_id: UUID, body: Revise, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, core.revise(conn, user, run, body.stage, body.unit, body.confirm_quote)))
    return Response(resp, status_code=status)


@app.post('/api/runs/{run_id}/decide')
def post_decide(run_id: UUID, body: Decide, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, core.decide(conn, user, run, body.stage, body.unit, body.decision, body.note)))
    return Response(resp, status_code=status)


@app.post('/api/runs/{run_id}/adopt')
def post_adopt(run_id: UUID, body: Adopt, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, dict(core.adopt(conn, user, run, body.version))))
    return Response(resp, status_code=status)


@app.post('/api/runs/{run_id}/close')
def post_close(run_id: UUID, body: Close, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    from . import language   # review set 1 (A-F3): with the operator's words (`drop`), a language run that is not wanted ends here, whatever its step
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, language.drop(conn, user, run, body.drop) if body.drop is not None else _close_with_retention(conn, user, run)))
    return Response(resp, status_code=status)


def _close_with_retention(conn, user, run):
    outputs = core.current_outputs(conn, run['id'])
    closed = dict(core.close(conn, user, run))
    closed['retention'] = deliv.retention(conn, storage(), run, outputs)
    return closed


@app.post('/api/runs/{run_id}/defects', status_code=201)
def post_defect(run_id: UUID, body: Defect, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    if body.shot:   # release 3, C6: a name that is no shot of the plan would hold nothing
        visuals_stage.guarded(lambda: visuals_stage.need(visuals_stage.is_shot(storage(), run, core.current_outputs(conn, run['id']), body.shot),
                                                         f'{body.shot} is not a shot of this run\'s plan: name the shot as the plan does, or leave the shot out and the defect holds the step.'))
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (201, core.file_defect(conn, user, run, body.stage, body.error, body.log_excerpt, body.shot)))
    return Response(resp, status_code=status)


# ---------- files ----------

@app.post('/api/runs/{run_id}/files/sign')
def post_sign(run_id: UUID, body: Sign, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response(files.sign(conn, user, run, body.stage, body.name))


@app.post('/api/runs/{run_id}/files/receipt')
def post_receipt(run_id: UUID, body: Receipt, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response(files.receipt(conn, user, run, body.key, body.sha256, body.bytes))


# ---------- voice catalog (read-only provider access; no run needed) ----------

@app.get('/api/voice/account')
def voice_account(user=User):
    return Response(voices.account(elevenlabs.ElevenLabs()))


@app.post('/api/voice/favourite')
def voice_favourite(body: Favourite, user=User, conn=DB):
    return Response(voices.set_favourite(conn, elevenlabs.ElevenLabs(), user, body.voice_id, body.on, body.note))


@app.post('/api/voice/release')
def voice_release(body: VoiceId, user=User, conn=DB):
    return Response(voices.release(conn, elevenlabs.ElevenLabs(), user, body.voice_id))


@app.post('/api/voice/restore')
def voice_restore(body: VoiceId, user=User, conn=DB):
    return Response(voices.restore(conn, elevenlabs.ElevenLabs(), user, body.voice_id))


@app.get('/api/voice/history')
def voice_history(user=User, conn=DB, voice_id: str = ''):
    return Response({'voices': voices.history(conn, voice_id or None)})


@app.get('/api/runs/{run_id}/brand')
def run_brand(run_id: UUID, user=User, conn=DB):
    """design/50 D: the directory's logo files fetched into the run's storage (for a visuals reference and the delivery bundle)."""
    run = core.load_run(conn, user, run_id)
    return Response(deliv.fetch_brand_files(conn, storage(), run, auth.client_card(run['client_id'])))


# ---------- a run's voice page (design/52 B) ----------

def _voice_write(run_id, body, user, conn, fn, status=200):
    run = core.load_run(conn, user, run_id, lock=True, stage='voice')
    outputs = core.current_outputs(conn, run['id'])
    st, resp = core.with_receipt(conn, user, body_dict(body), lambda: (status, fn(run, outputs)))
    return Response(resp, status_code=st)


class Pronunciations(Write):   # design/144 V1
    items: list[dict[str, Any]] = Field(min_length=1, max_length=200)
    quote: str = Field(min_length=1, max_length=2000)


@app.get('/api/runs/{run_id}/voice/pronunciations')
def get_pronunciations(run_id: UUID, user=User, conn=DB):
    """design/194: the words corrected on this run, each with its state (was design/144 V1: the list and the client's last list to start from)."""
    run = core.load_run(conn, user, run_id)
    store = storage()
    try:
        text = voices.script_text(store, core.current_outputs(conn, run['id']))[0]['spoken_text']
    except Problem:
        text = None
    return Response({**voices.words_view(store, run, text), 'current': voices.pronunciations_of(store, run)})


@app.post('/api/runs/{run_id}/voice/pronunciations', status_code=201)
def post_pronunciations(run_id: UUID, body: Pronunciations, user=User, conn=DB):
    raise Problem(409, 'RETIRED', voices.RETIRED_LIST)   # design/194 (row 17): the list before the narration is retired by name


class Word(Write):   # design/194: one word corrected after listening
    action: Literal['hear', 'final', 'remove']
    word: str = Field(min_length=1, max_length=80)
    say_as: str = Field(default='', max_length=120)
    voice_id: str = ''
    alone: bool = False


@app.post('/api/runs/{run_id}/voice/word', status_code=201)
def voice_word(run_id: UUID, body: Word, user=User, conn=DB):
    """The chat's way to the same three functions the voices page calls (one flow, two front ends)."""
    def fn(run, outputs):
        store = storage()
        if body.action == 'hear':
            if not body.voice_id:
                raise Problem(422, 'WORD', 'Name the voice to hear it in (--voice ID).')
            return voices.try_word(conn, store, user, run, outputs, body.voice_id, body.word, body.say_as, body_dict(body)['request_id'], body.alone)
        return (voices.finalise_word if body.action == 'final' else voices.remove_word)(store, user, run, outputs, body.word)
    return _voice_write(run_id, body, user, conn, fn, 201)


@app.get('/api/runs/{run_id}/voice/page')
def voice_page(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    store = storage()
    return Response({'page': voices.page_state(store, run), 'direction': voices.direction_of(store, run), 'pronunciations': voices.pronunciations_of(store, run)})


@app.post('/api/runs/{run_id}/voice/direction')
def voice_direction_record(run_id: UUID, body: Direction, user=User, conn=DB):
    def fn(run, outputs):
        d = body_dict(body)
        d['register'] = d.pop('register_tag', '')
        return voices.record_direction(storage(), run, outputs, d, user)
    return _voice_write(run_id, body, user, conn, fn)


@app.get('/api/voice/search')
def voice_search(user=User, conn=DB, tab: str = 'explore', search: str = '', language: str = '', accent: str = '', gender: str = '', age: str = '', use_case: str = '',
                 category: str = '', sort: str = 'trending', page: int = 0):
    """design/55: one live search of the provider's library (or the account, or the favourites) with the operator's filters; 100 a page."""
    q = {'tab': tab if tab in ('explore', 'mine', 'favourites') else 'explore', 'search': search[:200], 'language': language[:30], 'accent': accent[:80], 'gender': gender[:20], 'age': age[:20],
         'use_case': use_case if use_case in elevenlabs.USE_CASES else '', 'category': category if category in ('professional', 'famous', 'high_quality') else '', 'sort': sort, 'page': max(0, min(page, 500))}
    return Response(voices.search(conn, elevenlabs.ElevenLabs(), q))


@app.post('/api/runs/{run_id}/voice/tryout', status_code=201)
def voice_tryout(run_id: UUID, body: VoiceIds, user=User, conn=DB):
    return _voice_write(run_id, body, user, conn, lambda run, outputs: [dict(r) for r in voices.tryout(conn, storage(), user, run, outputs, body.voice_ids, body_dict(body)['request_id'], body.settings)], 201)


@app.post('/api/runs/{run_id}/voice/narrate-many', status_code=201)
def voice_narrate_many(run_id: UUID, body: VoiceIds, user=User, conn=DB):
    return _voice_write(run_id, body, user, conn, lambda run, outputs: [dict(r) for r in voices.narrate_many(conn, storage(), user, run, outputs, body.voice_ids, body_dict(body)['request_id'], 'chat')], 201)


@app.post('/api/runs/{run_id}/voice/step')
def voice_step(run_id: UUID, body: Step, user=User, conn=DB):
    def fn(run, outputs):
        state = voices.page_state(storage(), run)
        voices.set_step(state, body.step)
        voices.save_doc(storage(), run, 'page.json', state)
        return {'step': state['step']}
    return _voice_write(run_id, body, user, conn, fn)


@app.post('/api/runs/{run_id}/voice/tweaks')
def voice_tweaks(run_id: UUID, body: Tweaks, user=User, conn=DB):
    return _voice_write(run_id, body, user, conn, lambda run, outputs: voices.set_tweaks(storage(), run, outputs, body.voice_id, body.tweaks))


@app.post('/api/runs/{run_id}/voice/narrate', status_code=201)
def voice_narrate(run_id: UUID, body: Narrate, user=User, conn=DB):
    return _voice_write(run_id, body, user, conn, lambda run, outputs: dict(voices.narrate(conn, storage(), user, run, outputs, body.voice_id, body_dict(body)['request_id'], 'page', body.tweaks)), 201)


@app.post('/api/runs/{run_id}/voice/final', status_code=201)
def voice_final(run_id: UUID, body: Final, user=User, conn=DB):
    return _voice_write(run_id, body, user, conn, lambda run, outputs: voices.finalise(conn, storage(), user, run, outputs, body.job_id, body.quote, 'chat'), 201)


@app.get('/api/voice/models')
def voice_models(user=User):
    return Response({'models': elevenlabs.ElevenLabs().models(), 'default_model': elevenlabs.DEFAULT_MODEL, 'default_settings': elevenlabs.DEFAULT_SETTINGS})


@app.get('/api/voice/preview/{voice_id}')
def voice_preview(voice_id: str, user=User, conn=DB):
    url = voices.preview_link(conn, elevenlabs.ElevenLabs(), voice_id)
    if not url.startswith('https://'):
        raise Problem(404, 'NO_PREVIEW', 'No catalog preview is available for this voice.')
    return Response({'voice_id': voice_id, 'url': url})


@app.post('/api/voice/library-add')
def voice_library_add(body: LibraryAdd, user=User):
    return Response(elevenlabs.add_library_voice(elevenlabs.ElevenLabs(), body.public_owner_id, body.voice_id))


# ---------- jobs ----------

@app.post('/api/runs/{run_id}/jobs', status_code=201)
def post_job(run_id: UUID, body: Job, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    nxt = core.next_for(conn, run)
    if nxt['stage'] != body.stage:
        raise Problem(409, 'NOT_ALLOWED', f"The next step is {nxt['stage']!r}, not {body.stage!r}.", next=nxt)
    outputs = core.current_outputs(conn, run['id'])
    if body.request.get('kind') == 'narration':   # design/52: a chat narration carries the run's direction and is kept on the page like any other
        fn = lambda: (201, dict(voices.narrate(conn, storage(), user, run, outputs, body.request.get('voice_id'), str(body.request_id), 'chat')))
    else:
        fn = lambda: (201, dict(jobs.submit_voice(conn, user, run, outputs, body.request, body.request_id, store=storage())))
    status, resp = core.with_receipt(conn, user, body_dict(body), fn)
    return Response(resp, status_code=status)


@app.get('/api/runs/{run_id}/jobs')
def list_jobs(run_id: UUID, user=User, conn=DB, stage: str | None = None):
    run = core.load_run(conn, user, run_id)
    sql = 'select id, stage, unit, provider, status, request, result, error, cost, attempt, created_at, updated_at from vw2_jobs where run_id=%s'
    rows = conn.execute(sql + (' and stage=%s' if stage else '') + ' order by created_at', (run['id'], stage) if stage else (run['id'],)).fetchall()
    for r in rows:
        r['request'] = {k: v for k, v in r['request'].items() if k != 'text'}
    return Response(rows)


@app.get('/api/runs/{run_id}/jobs/{job_id}')
def get_job(run_id: UUID, job_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    row = conn.execute('select * from vw2_jobs where id=%s and run_id=%s', (job_id, run['id'])).fetchone()
    if not row:
        raise Problem(404, 'NOT_FOUND', 'Job not found.')
    return Response(row)


@app.post('/api/runs/{run_id}/jobs/{job_id}/recover')
def recover_job(run_id: UUID, job_id: UUID, body: Write, user=User, conn=DB):
    """Reconcile a submission_unknown voice job from provider history; never synthesizes."""
    run = core.load_run(conn, user, run_id, lock=True)
    row = conn.execute('select * from vw2_jobs where id=%s and run_id=%s', (job_id, run['id'])).fetchone()
    if row and row['provider'] == 'elevenlabs-music':   # background music, 10 Dec 2026: there is no history to read a piece back from
        raise Problem(409, 'NOT_ALLOWED', 'A music job is not recovered here. `vw music status` says what to do.')
    journaled = row and row['status'] == 'failed' and worker.journaled_any(row)   # the paid response is retained (per piece since design/40)
    if journaled:
        # The paid response is retained on this server: re-process it (e.g. after a validation rule change). No synthesis.
        message = 'Re-processing the retained response; no new synthesis.'
    elif not row or row['status'] != 'submission_unknown':
        raise Problem(409, 'NOT_ALLOWED', 'Only a job with an unknown provider outcome, or a failed job whose response is retained, can be recovered.')
    else:
        worker.recover_voice(row)
        message = 'Recovered from provider history; the worker will store it.'
    conn.execute("update vw2_jobs set status='storage_pending', lease_until=null, error=null, updated_at=now() where id=%s", (job_id,))
    return Response({'id': str(job_id), 'status': 'storage_pending', 'message': message})


@app.post('/api/runs/{run_id}/jobs/{job_id}/resolve')
def resolve_job(run_id: UUID, job_id: UUID, body: Resolve, user=User, conn=DB):
    """Set aside a job whose outcome is unknown after the operator checked the provider account; lets a new job start."""
    run = core.load_run(conn, user, run_id, lock=True)
    row = conn.execute('select * from vw2_jobs where id=%s and run_id=%s', (job_id, run['id'])).fetchone()
    if not row or row['status'] not in ('submission_unknown', 'storage_pending'):
        raise Problem(409, 'NOT_ALLOWED', 'Only an unresolved job can be set aside.')
    conn.execute("update vw2_jobs set status='failed', error=%s, lease_until=null, updated_at=now() where id=%s", ('Set aside by operator: ' + (body.note or ''), job_id))
    return Response({'id': str(job_id), 'status': 'failed'})


# ---------- analysis ----------

def _analysis_run(conn, user, run_id, stage_check=True):
    run = core.load_run(conn, user, run_id, lock=True, stage='analysis')
    if run['status'] == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is closed.')
    if stage_check:
        nxt = core.next_for(conn, run)
        if nxt['stage'] != 'analysis':
            raise Problem(409, 'NOT_ALLOWED', f"The next step is {nxt['stage']!r}, not 'analysis'.", next=nxt)
    return run


class LogEntry(Write):   # design/142 R1: the assistant's judgement call, with the rule or "no rule"
    text: str = Field(min_length=1, max_length=4000)
    about: str = Field(default='', max_length=200)
    rule: str = Field(default='', max_length=200)
    kind: Literal['decision', 'workaround', 'choice', 'blank', 'no_rule', 'step', 'question', 'answer'] = 'decision'   # design/192: the last three are written by the tool and its hook


@app.post('/api/runs/{run_id}/log', status_code=201)
def post_log(run_id: UUID, body: LogEntry, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    if run['status'] == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is closed.')
    entry = runlog.assistant_entry(str(run['id']), core.next_for(conn, run).get('stage') or '', body_dict(body))
    runlog.write(conn, entry)
    return Response({'logged': True, 'stage': entry['stage']}, status_code=201)


class TimingUpload(Strict):   # 29 Dec 2026: one computer's timing file for a run (plugin: logs/timing.jsonl), sent whole at the bundle, at the close or by hand
    computer: str = Field(min_length=1, max_length=60, pattern=r'^[A-Za-z0-9._-]+$')   # it becomes part of a storage key: letters, digits, dot, dash and underscore only
    text: str = Field(min_length=1, max_length=2_100_000)


TIMING_MAX = 2_000_000   # bytes


@app.post('/api/runs/{run_id}/logs/timing', status_code=201)
def post_timing(run_id: UUID, body: TimingUpload, user=User, conn=DB):
    """Kept as one file per computer beside the run's other files: a second computer never replaces the first one's, and no database row is written.
    Any stage, and a closed run too: the last upload comes with the close. Not a write of the film, so no receipt and no open-defect check."""
    run = core.load_run(conn, user, run_id)
    data = body.text.encode('utf-8')
    if len(data) > TIMING_MAX:
        raise Problem(413, 'TOO_LARGE', 'The timing file is over 2 MB: send its newest part.')
    lines = [ln for ln in body.text.split('\n') if ln.strip()]   # only a real line end: a line-separator character inside a value is no new line
    if not lines or not all(ln.lstrip().startswith('{') and ln.rstrip().endswith('}') for ln in lines):
        raise Problem(422, 'NOT_TIMING', 'This is not a timing file: one JSON object on each line.')
    key = f"{run['id']}/logs/timing-{body.computer}.jsonl"
    storage().put(key, data, 'application/x-ndjson')
    return Response({'stored': True, 'computer': body.computer, 'lines': len(lines), 'bytes': len(data)}, status_code=201)


@app.get('/api/runs/{run_id}/log')
def get_log(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response({'markdown': runlog.markdown(run.get('code') or str(run['id']), runlog.rows(conn, run['id']))})


class LibraryMark(Write):   # design/147 L1
    generic: list[str] = []
    quote: str = Field(min_length=1, max_length=2000)


class LibraryOne(Write):
    name: str = Field(min_length=1, max_length=300)
    quote: str = Field(min_length=1, max_length=2000)
    generic: bool = False


@app.get('/api/runs/{run_id}/library')
def get_library(run_id: UUID, user=User, conn=DB):
    """design/147: the studied clips with their short descriptions (for the shortlist), the answer recorded, and the client's generic rows so far."""
    run = core.load_run(conn, user, run_id)
    outputs = core.current_outputs(conn, run['id'])
    rows = brandlib.generic_rows(conn, run.get('client_id'))
    return Response({'candidates': brandlib.candidates(conn, run, outputs), 'answer': brandlib.asked(run), 'test': brandlib.GENERIC_TEST,
                     'client_generic': [{'name': r['name'], 'films': r['films'], 'descriptive_name': (r['description'] or {}).get('descriptive_name')} for r in rows]})


class Shas(Write):
    shas: list[str] = Field(max_length=500)


@app.post('/api/runs/{run_id}/library/known')
def post_library_known(run_id: UUID, body: Shas, user=User, conn=DB):
    """design/147 L2: at media prepare, the batch's files the client's library already holds exactly."""
    run = core.load_run(conn, user, run_id)
    return Response({'known': brandlib.known(conn, run.get('client_id'), body.shas) if run.get('film') is not None else {}})


@app.post('/api/runs/{run_id}/library/mark')
def post_library_mark(run_id: UUID, body: LibraryMark, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    outputs = core.current_outputs(conn, run['id'])
    store = storage()
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, brandlib.mark(conn, store, user, run, outputs, body.generic, body.quote, settings().FFMPEG_EXECUTABLE)))
    if status == 200 and run.get('client_id'):
        brandlib.backfill_fingerprints_async(store, run, outputs, settings().FFMPEG_EXECUTABLE)
    return Response(resp, status_code=status)


@app.post('/api/runs/{run_id}/library/unmark')
def post_library_unmark(run_id: UUID, body: LibraryOne, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, brandlib.unmark(conn, user, run, body.name, body.quote, body.generic)))
    return Response(resp, status_code=status)


class FilmChoice(Write):   # design/137, design/139: one choice with the operator's words
    key: Literal['category', 'shape', 'colours', 'font', 'motion', 'footage', 'icons', 'routes']   # design/179: the motion style; defect 70 (27 Nov 2026): 'footage', the intake's answer, which the tool has sent since 0.109.0 and `film.record` takes: it was refused here (422), so no new film could record its intake
    value: str = Field(min_length=1, max_length=300)
    quote: str = Field(min_length=1, max_length=2000)
    video: str | None = None
    fps: int | None = None
    anyway: bool = False   # SK, 2 Dec 2026: a change of the icon style that reopens work is recorded only after "Change it anyway"


@app.get('/api/runs/{run_id}/film')
def get_film(run_id: UUID, user=User, conn=DB):
    """The film's choices, and the clip count with the shape and rate recommendation once the clips are listed (design/139 R1)."""
    run = core.load_run(conn, user, run_id)
    media = next((o for o in core.current_outputs(conn, run['id']) if o['stage'] == 'media' and o['unit'] is None), None)
    outputs = core.current_outputs(conn, run['id'])
    scripts, order, offer = _font_offer(conn, run, outputs)
    st = film.styles()
    return Response({'film': film.choices(run), 'older': film.older(run), 'recommendation': film.recommend((media or {}).get('summary', {}).get('clips') or [], film.footage(run)) if media or film.footage(run) == 'none' else None,   # a film with no footage is asked before its media record
                     'categories': list(library.CATEGORIES), 'fonts': [f['name'] for f in offer],
                     'motion_styles': [{'name': n, 'title': st[n]['title'], 'for': st[n]['for'], 'recommended': i == 0} for i, n in enumerate(order)],   # design/179 S3: the first is the one to recommend
                     'font_offer': offer, 'written_in': sorted(film.SCRIPT_NAMES[s] for s in scripts | {'latin'}),
                     'font_note': "Recommend the first font: the client's last font when they have one, else the first that fits the film's motion style. One font for the whole film."})


def _font_offer(conn, run, outputs):
    """design/179 S7: the film's scripts, the styles in the order to recommend, and the fonts offered (the client's last font first)."""
    scripts = _film_scripts(outputs)
    last = conn.execute("select film->'font'->>'value' as font from vw2_runs where client_id=%s and id<>%s and film->'font'->>'value' is not null order by created_at desc limit 1",
                        (run.get('client_id'), run['id'])).fetchone() if run.get('client_id') else None
    order = film.recommend_styles(film.category(run))
    return scripts, order, film.fonts_for(film.motion(run) or order[0], scripts, (last or {}).get('font'))


@app.get('/api/runs/{run_id}/film/font-sample')
def get_font_sample(run_id: UUID, user=User, conn=DB):
    """design/218: one picture of the offered fonts, drawn with the server's font files on this film's labels and colours (Chromium, no AI), for
    the assistant to show before the font question; 'available': false with one line when it cannot be made (the question is never blocked)."""
    import base64
    from . import font_sample
    run = core.load_run(conn, user, run_id)
    outputs = core.current_outputs(conn, run['id'])
    scripts, _, offer = _font_offer(conn, run, outputs)
    try:
        plan = visuals_stage.current_plan(storage(), visuals_stage.session_of(storage(), run, outputs))
    except Exception:   # no visuals stage or no plan yet: no drawn graphic to ask the font for
        plan = None
    out = font_sample.sample(offer, scripts, plan, film.colours(run))
    png = out.pop('png', None)
    if png:
        out.update(file='font-sample.png', base64=base64.b64encode(png).decode('ascii'))
    return Response({**out, 'fonts': [f['name'] for f in offer]})


@app.post('/api/runs/{run_id}/film')
def post_film(run_id: UUID, body: FilmChoice, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    if body.key == 'icons':   # I8 (SK, 2 Dec 2026): the same server function as the card's buttons
        status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, visuals_stage.guarded(lambda: visuals_stage.set_icon_style(
            conn, storage(), user, run, core.current_outputs(conn, run['id']), body.value, body.quote, body.anyway))))
        return Response(resp, status_code=status)
    scripts = (_film_scripts(core.current_outputs(conn, run['id'])) | {'latin'}) if body.key == 'font' else None   # design/179 S6, S8: a font must hold the film's language
    accepted = body.key == 'routes' and _plan_accepted(conn, run)   # SK, 2 Dec 2026 (allowed routes, answer 7)
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, _film_said(run, body.key, film.record(conn, user, run, body.key, body.value, body.quote, body.video, body.fps, scripts, accepted=accepted))))
    return Response(resp, status_code=status)


def _plan_accepted(conn, run):
    """True once a gap's plan is accepted (pictures and takes are then made for the routes recorded); False before the visuals session exists."""
    try:
        return bool(visuals_stage.session_of(storage(), run, core.current_outputs(conn, run['id'])).get('accepted'))
    except Problem:
        return False


def _film_said(run, key, recorded):
    """Release 1 of 27 Nov 2026, phase 3 part B: the motion style's answer says the style that leads and that the operator's words go to every drawing."""
    return {'film': recorded, **({'tell': film.style_line({**run, 'film': recorded})} if key == 'motion' else {})}


def _film_scripts(outputs):
    """design/179 S8: the scripts the film is written in, read from its script's letters; none while there is no script yet."""
    try:
        return film.scripts_of(voices.script_text(storage(), outputs))
    except Exception:   # no script yet, or its file is not readable: nothing is known, English is assumed by the caller
        return set()


@app.post('/api/runs/{run_id}/analysis/start', status_code=201)
def analysis_start(run_id: UUID, body: AnalysisStart, user=User, conn=DB):
    run = _analysis_run(conn, user, run_id)
    outputs = core.current_outputs(conn, run['id'])
    policy = {'camera_audio': body.camera_audio, 'understand_audio': body.understand_audio, 'film_type': body.film_type, 'exclude': body.exclude, 'duplicates': body.duplicates}
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (201, analysis_jobs.start(conn, user, run, outputs, policy, body.again)))
    return Response(resp, status_code=status)


@app.post('/api/runs/{run_id}/analysis/policy', status_code=201)
def analysis_policy(run_id: UUID, body: AnalysisPolicy, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    if run['status'] == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is closed.')
    outputs = core.current_outputs(conn, run['id'])
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (201, analysis_jobs.repolicy(conn, user, run, outputs, {'camera_audio': body.camera_audio, 'show_speaker_video': body.show_speaker_video, 'waived_risk_flags': body.waived_risk_flags, 'note': body.note})))
    return Response(resp, status_code=status)


@app.get('/api/runs/{run_id}/analysis')
def analysis_status(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response(analysis_jobs.status(conn, run, core.current_outputs(conn, run['id'])))


@app.post('/api/runs/{run_id}/analysis/{unit}/{action}')
def analysis_control(run_id: UUID, unit: str, action: Literal['retry', 'recover', 'resolve', 'exclude'], body: Note, user=User, conn=DB):
    run = _analysis_run(conn, user, run_id)
    fn = {'retry': lambda: analysis_jobs.retry(conn, user, run, unit, body.note), 'recover': lambda: analysis_jobs.recover(conn, user, run, unit),
          'resolve': lambda: analysis_jobs.resolve(conn, user, run, unit, body.note), 'exclude': lambda: dict(analysis_jobs.exclude(conn, user, run, unit, body.note))}[action]
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, fn()))
    return Response(resp, status_code=status)


@app.post('/api/jobs/{job_id}/release')
def job_release(job_id: UUID, body: Write, user=User, conn=DB):
    if not core.is_admin(user):
        raise Problem(404, 'NOT_FOUND', 'Not found.')
    analysis_jobs.release(conn, job_id)
    return Response({'id': str(job_id), 'released': True})


# ---------- planning (retired with procedure version 1, design/35 Old ways 2) ----------

@app.api_route('/api/runs/{run_id}/planning', methods=['GET', 'POST'])
@app.api_route('/api/runs/{run_id}/planning/{rest:path}', methods=['GET', 'POST'])
def planning_retired(run_id: UUID, rest: str = ''):
    raise Problem(410, 'RETIRED', PLANNING_RETIRED)


# ---------- visuals ----------

def shots_of(body):
    """Release 3, C6: the shots a request names (`shot_id`, `shots`), for the open-defect gate: a defect about one shot holds only these."""
    one, many = getattr(body, 'shot_id', None), getattr(body, 'shots', None)
    return ([one] if isinstance(one, str) and one else []) + ([s for s in many if isinstance(s, str)] if isinstance(many, list) else [])


def _visuals_run(conn, user, run_id, shots=(), lock=True):
    run = core.load_run(conn, user, run_id, lock=lock, stage='visuals', shots=shots)
    if not lock:   # a check of a layout (`visuals_guide_scene_check`): no lock, the same refusal while an open defect holds the shot or the step
        core.need_free(core.open_defect_rows(conn, run_id), 'visuals', shots)
    visuals_stage.need_free(conn, storage(), run, shots)   # the critic's point 2 on release 3: and the drawings that continue from a held shot
    if run['status'] == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is closed.')
    nxt = core.next_for(conn, run)
    if nxt['stage'] != 'visuals':
        raise Problem(409, 'NOT_ALLOWED', f"The next step is {nxt['stage']!r}, not 'visuals'.", next=nxt)
    return run, core.current_outputs(conn, run['id'])


def _visuals_call(conn, user, run_id, body, fn, status=200):
    run, outputs = _visuals_run(conn, user, run_id, shots_of(body))
    st, resp = core.with_receipt(conn, user, body_dict(body), lambda: (status, visuals_stage.guarded(lambda: fn(run, outputs))))
    return Response(resp, status_code=st)


@app.get('/api/runs/{run_id}/visuals')
def visuals_status(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)   # design/92: a read never waits for the lock and never stops on an open defect
    repair = core.try_lock(conn, run['id'])   # ticket 9: it may repair and save the session, when the run is free
    return Response(visuals_stage.status(conn, storage(), run, core.current_outputs(conn, run['id']), repair=repair))


@app.get('/api/runs/{run_id}/visuals/shots/{shot_id}/generations')
def visuals_generations(run_id: UUID, shot_id: str, user=User, conn=DB):
    """Integration step A: the record of every attempt of a shot, oldest first."""
    run = core.load_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: visuals_stage.generations_of(conn, storage(), run, core.current_outputs(conn, run['id']), shot_id)))


@app.get('/api/runs/{run_id}/visuals/library')
def visuals_library(run_id: UUID, user=User, conn=DB):
    """design/68 L3: the library files per step for the run's version."""
    run, outputs = _visuals_run(conn, user, run_id)
    return Response(visuals_stage.library_pack(storage(), run, outputs))


@app.get('/api/runs/{run_id}/visuals/shots/{shot_id}/packet')
def visuals_packet(run_id: UUID, shot_id: str, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    outputs = core.current_outputs(conn, run['id'])
    card = auth.client_card(run['client_id'])   # design/68: the job form's industry and brand lines; {} when the directory does not answer
    rules = core.effective_rules(conn, run, outputs)['effective']
    return Response(visuals_stage.guarded(lambda: visuals_stage.packet(storage(), run, outputs, shot_id, card=card, rules=rules)))   # defect 19: a refusal, not a 500


@app.post('/api/runs/{run_id}/visuals/prepare')
def visuals_prepare(run_id: UUID, body: Write, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.prepare(conn, storage(), user, run, outputs))


@app.post('/api/runs/{run_id}/visuals/check', dependencies=[Depends(plan_size_guard)])
def visuals_check(run_id: UUID, body: VisualPlan, user=User, conn=DB):
    run, outputs = _visuals_run(conn, user, run_id)
    return Response(visuals_stage.check(storage(), run, outputs, body.plan, pictures=body.pictures))


@app.post('/api/runs/{run_id}/visuals/propose', dependencies=[Depends(plan_size_guard)])
def visuals_propose(run_id: UUID, body: VisualPlan, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.propose(conn, storage(), user, run, outputs, body.plan, body.answers, pictures=body.pictures))


@app.post('/api/runs/{run_id}/visuals/select')
def visuals_select(run_id: UUID, body: VisualSelect, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.select_choice(storage(), user, run, outputs, body.choices))


@app.post('/api/runs/{run_id}/visuals/accept')
def visuals_accept(run_id: UUID, body: VisualAccept, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.accept(storage(), user, run, outputs, body.gap_ids, body.quote))


@app.post('/api/runs/{run_id}/visuals/references', status_code=201)
def visuals_reference(run_id: UUID, body: ReferenceAdd, user=User, conn=DB):
    import base64 as b64
    content = b64.b64decode(body.content_base64) if body.content_base64 else b''
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.add_reference(conn, storage(), user, run, outputs, body_dict(body), content), 201)


class Draw(Write):   # design/113 E2
    shot_id: str


class FontUpload(Write):   # design/113 E4
    name: str
    content_base64: str


class SceneUpload(Write):   # design/117 P2
    shot_id: str
    name: str
    content_base64: str


@app.post('/api/runs/{run_id}/visuals/draw', status_code=201)
def visuals_draw(run_id: UUID, body: Draw, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.render_drawn(conn, storage(), user, run, outputs, body_dict(body)), 201)


@app.post('/api/runs/{run_id}/visuals/font')
def visuals_font(run_id: UUID, body: FontUpload, user=User, conn=DB):
    import base64 as b64
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.set_font(storage(), user, run, outputs, body.name, b64.b64decode(body.content_base64)))


@app.post('/api/runs/{run_id}/visuals/scene')
def visuals_scene(run_id: UUID, body: SceneUpload, user=User, conn=DB):   # design/117 P2: the SVG scene of a drawn shot
    import base64 as b64
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.set_scene(storage(), user, run, outputs, body.shot_id, body.name, b64.b64decode(body.content_base64)))


class MotionUpload(Write):   # design/130
    shot_id: str
    name: str
    content_base64: str
    rules: str = Field(default='', max_length=60000)   # design/217 (C6): work/motion/<shot>/rules.md, held by the server per project
    brief_lines: dict[str, str] = Field(default_factory=dict)   # design/221 (the critic's A1): work/motion/<shot>/brief-lines.json, the brief the rules were written from
    still: bool = False   # design/221 row 3: the still end-frame, before the animated project


class ChatAnswer(Write):   # design/188: the operator's answer to the one decision the server handed out
    item: str = Field(min_length=3, max_length=200)
    choice: str = Field(min_length=1, max_length=120)
    quote: str = Field(default='', max_length=2000)
    notes: str = Field(default='', max_length=4000)
    one: bool = False   # design/190: what comes next is asked one at a time, never on a card
    many: bool = False   # release 2, B4: this tool can show a group (several end-frames in one message)


class ChatNext(Write):   # design/190: `one` asks the treatment's lines and the plan's gaps one at a time (a machine that cannot show the card)
    one: bool = False
    many: bool = False   # release 2, B4: this tool can show a group; a tool that does not say so (an older plugin) gets one item at a time


class CardEntry(Strict):
    n: int = Field(ge=1, le=40)
    choice: Literal['accept', 'change']
    notes: str = Field(default='', max_length=4000)


class CardAnswers(Write):   # design/190: every answer of one card, recorded in one call
    card: str = Field(min_length=6, max_length=40)
    answers: list[CardEntry] = Field(min_length=1, max_length=40)
    one: bool = False


class MotionFinish(Write):   # design/186: the finish of a drawn shot taken away or put back
    shot_id: str
    on: bool = False


class MotionTool(Write):   # design/130: a helper's check or snapshot, run on the server
    shot_id: str
    op: Literal['check', 'snapshot']
    sha256: str = Field(default='', pattern=r'^([0-9a-f]{64})?$')
    at: list[float] = Field(default_factory=list, max_length=200)   # fix set A3.6: the limit of 12 frames a call is refused by visuals_stage.motion_tool, in a sentence that says what to do
    zoom: str = Field(default='', max_length=80)
    crops: list[list[float]] = Field(default_factory=list, max_length=6)


class MotionVerdict(Write):   # design/130 §4 step 5: the fact checker's verdict on one uploaded project
    shot_id: str
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    round: int = Field(default=1, ge=1, le=999)   # fix set of 7 Dec 2026, row 5: a still's rounds are not counted by the server, and a long loop reached 11 (older way: le=10, refused)
    stranger: list[str] = Field(default_factory=list, max_length=200)   # row 5: the server keeps the first 20 (older way: 21 were refused)
    rules: list[dict] = Field(min_length=1, max_length=80)


class SubjectRule(Write):   # design/130 §4 step 8
    subject: str = Field(min_length=1, max_length=80)
    rule: str = Field(min_length=1, max_length=400)
    quote: str


@app.post('/api/runs/{run_id}/visuals/motion/verdict')
def visuals_motion_verdict(run_id: UUID, body: MotionVerdict, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.motion_verdict(storage(), user, run, outputs, body_dict(body), conn=conn))


class ApproveAgainst(Write):   # fix set of 7 Dec 2026: the operator's approval wins over the server's check
    shot_id: str = Field(min_length=1, max_length=120)
    quote: str = Field(min_length=1, max_length=2000)


@app.post('/api/runs/{run_id}/visuals/approve-against')
def visuals_approve_against(run_id: UUID, body: ApproveAgainst, user=User, conn=DB):
    def go(run, outputs):
        out = visuals_stage.approve_against(conn, storage(), user, run, outputs, body.shot_id, body.quote)
        if not out.get('already'):   # the operator's decision is a line of the run's log, with their words and every rule let pass
            from . import chat_flow
            chat_flow._decided(conn, run, user, f'shot {body.shot_id}', "fix set of 7 Dec 2026 (approved against the check, on the operator's words)",
                               'approved against the check: ' + '; '.join(f'"{n}"' for n in out['let_pass']), body.quote)
        return out
    return _visuals_call(conn, user, run_id, body, go)


@app.post('/api/runs/{run_id}/visuals/motion/rule')
def visuals_motion_rule(run_id: UUID, body: SubjectRule, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.add_subject_rule(storage(), user, run, body.subject, body.rule, body.quote))


class MotionColour(Write):   # design/218 A: a colour the palette names none for, added beside the plan
    thing: str = Field(min_length=1, max_length=80)
    colour: str = Field(min_length=7, max_length=7)
    words: str = Field(min_length=1, max_length=80)
    reason: str = Field(min_length=1, max_length=200)
    shots: list[str] = Field(min_length=1, max_length=60)
    quote: str = Field(default='', max_length=2000)


@app.post('/api/runs/{run_id}/visuals/motion/colour')
def visuals_motion_colour(run_id: UUID, body: MotionColour, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.add_colour(storage(), user, run, outputs, body_dict(body)))


class MotionNote(Write):   # design/218b: one plain line for the drawings it names
    shots: list[str] = Field(min_length=1, max_length=60)
    text: str = Field(default='', max_length=300)
    remove: str = Field(default='', max_length=300)   # the line to withdraw from these drawings


@app.post('/api/runs/{run_id}/visuals/motion/note')
def visuals_motion_note(run_id: UUID, body: MotionNote, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.add_note(storage(), user, run, outputs, body_dict(body)))


class MotionDrop(Write):   # Set 1 of 3 Dec 2026, B1.7: the cues and labels of parts the drawing no longer has leave the shot's plan, on the operator's words
    shot_id: str = Field(min_length=1, max_length=80)
    quote: str = Field(default='', max_length=500)


@app.post('/api/runs/{run_id}/visuals/motion/drop')
def visuals_motion_drop(run_id: UUID, body: MotionDrop, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.drop_part(conn, storage(), user, run, outputs, body_dict(body)))


@app.post('/api/runs/{run_id}/visuals/motion/upload')
def visuals_motion_upload(run_id: UUID, body: MotionUpload, user=User, conn=DB):   # design/130 §4: the shot's HyperFrames project as one zip
    import base64 as b64
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.set_motion(storage(), user, run, outputs, body.shot_id, body.name, b64.b64decode(body.content_base64), body.rules,
                                                                                                         brief_lines=body.brief_lines, still=body.still))


@app.post('/api/runs/{run_id}/visuals/motion/tool', status_code=201)
def visuals_motion_tool(run_id: UUID, body: MotionTool, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.motion_tool(conn, storage(), user, run, outputs, body_dict(body)), 201)


@app.post('/api/runs/{run_id}/visuals/motion/render', status_code=201)
def visuals_motion_render(run_id: UUID, body: Draw, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.render_motion(conn, storage(), user, run, outputs, body_dict(body)), 201)


@app.post('/api/runs/{run_id}/visuals/chat/next')
def visuals_chat_next(run_id: UUID, body: ChatNext, user=User, conn=DB):   # design/188: one decision at a time, in the chat; design/190: or one card
    from . import chat_flow
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: chat_flow.logged(chat_flow.next_item(conn, storage(), user, run, outputs, body.one, body.many)))   # release 3, E1: the log line names what was handed out


@app.post('/api/runs/{run_id}/visuals/chat/card')
def visuals_chat_card(run_id: UUID, body: CardAnswers, user=User, conn=DB):   # design/190
    from . import chat_flow
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: chat_flow.logged(chat_flow.card_answer(conn, storage(), user, run, outputs, body.card, [a.model_dump() for a in body.answers], body.one)))


class PageAnswer(Strict):   # design/204: one answer the operator gave on the artifact page
    line: str = Field(default='', max_length=20)
    key: str = Field(min_length=1, max_length=120)
    item: str = Field(default='', max_length=200)
    choice: str = Field(min_length=1, max_length=120)
    notes: str = Field(default='', max_length=2000)
    own_ref: str = Field(default='', max_length=80)      # design/210: the operator's own picture given on the page, once the tool has handed it to `visuals/own`
    marks: dict[str, list[dict[str, Any]]] | None = None   # Minor corrections as an edit: the operator's marks per picture, checked by the server (ref_sets.marks_checked)
    every: bool | None = None   # the tick "the same correction in every picture of this set"
    fix: bool = False           # the operator's own pictures sent with marks: corrected like a picture of the set
    own_refs: list[str] = Field(default_factory=list, max_length=8)   # VW-25 issue 10: up to three own pictures of one thing; a fourth is refused by its sentence on the line (page_flow._round_answer), so the list takes more
    own_error: str = Field(default='', max_length=600)   # or why the tool could not hand it over
    pics: dict[str, str] = Field(default_factory=dict, max_length=8)   # design/211: a picture answered on its own: {footage picture id: 'not'} or {trial frame id: 'use'}


class PageAnswers(Write):
    answers: list[PageAnswer] = Field(default_factory=list, max_length=120)


@app.post('/api/runs/{run_id}/visuals/page')
def visuals_page(run_id: UUID, body: ChatNext, user=User, conn=DB):   # design/204: the treatment's lines as data, for the artifact page
    from . import page_flow
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: page_flow.page(conn, storage(), user, run, outputs))


@app.post('/api/runs/{run_id}/visuals/page/record')
def visuals_page_record(run_id: UUID, body: PageAnswers, user=User, conn=DB):   # design/204: every answer given on the page, in one call
    from . import page_flow
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: page_flow.page_record(conn, storage(), user, run, outputs, [a.model_dump() for a in body.answers]))


@app.post('/api/runs/{run_id}/visuals/page/sent')
def visuals_page_sent(run_id: UUID, body: Write, user=User, conn=DB):   # SK, 8 Dec 2026: `vw visuals page --record`: what the operator sent from the server's approvals page, handed over once; answers saved and not sent are sent first
    from . import approvals
    run0 = core.load_run(conn, user, run_id)
    ticket = approvals.step_ticket(conn, run0['id']) if run0.get('status') != 'closed' and core.next_for(conn, run0)['stage'] == 'visuals' else None
    if ticket is not None:
        return Response(approvals.held_by_ticket(conn, run0['id'], ticket))
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: approvals.hand_over(conn, storage(), user, run, outputs))


@app.post('/api/runs/{run_id}/visuals/chat/answer')
def visuals_chat_answer(run_id: UUID, body: ChatAnswer, user=User, conn=DB):
    from . import chat_flow
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: chat_flow.logged(chat_flow.answer(conn, storage(), user, run, outputs, body.item, body.choice, body.quote, body.notes, body.one, body.many)))


@app.post('/api/runs/{run_id}/visuals/motion/finish', status_code=201)
def visuals_motion_finish(run_id: UUID, body: MotionFinish, user=User, conn=DB):   # design/186
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.motion_finish(conn, storage(), user, run, outputs, body.shot_id, body.on), 201)


@app.get('/api/runs/{run_id}/visuals/motion/brief/{shot_id}')
def visuals_motion_brief(run_id: UUID, shot_id: str, user=User, conn=DB):   # design/130 §4 step 1
    run, outputs = _visuals_run(conn, user, run_id, [shot_id])
    return Response(visuals_stage.guarded(lambda: visuals_stage.motion_brief(storage(), run, outputs, shot_id, build=True, conn=conn)))   # design/221: the gates before a build


class MotionParts(Write):   # design/221 row 1: the film's shared parts, one SVG of symbols
    name: str
    content_base64: str


@app.get('/api/runs/{run_id}/visuals/motion/parts')
def visuals_motion_parts_brief(run_id: UUID, user=User, conn=DB):   # design/221 row 1: what the vw-motion-parts helper reads
    run, outputs = _visuals_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: visuals_stage.parts_brief(storage(), run, outputs)))


@app.post('/api/runs/{run_id}/visuals/motion/parts')
def visuals_motion_parts(run_id: UUID, body: MotionParts, user=User, conn=DB):
    import base64 as b64
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.set_parts(storage(), user, run, outputs, body.name, b64.b64decode(body.content_base64)))


@app.get('/api/runs/{run_id}/visuals/motion/jobs/{job_id}')
def visuals_motion_job(run_id: UUID, job_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)   # design/92: a read never waits for the lock
    return Response(visuals_stage.guarded(lambda: visuals_stage.motion_job(conn, storage(), run, job_id)))


class GuideScene(Write):   # integration steps B to D: the new way of making an AI video shot (app/guide.py)
    shot_id: str = Field(min_length=1, max_length=80)
    scene: dict
    overrides: dict[str, str] = Field(default_factory=dict)


class GuideVerdict(Write):
    shot_id: str
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    passed: bool
    looks: list[dict] = Field(min_length=1, max_length=60)
    notes: str = Field(default='', max_length=2000)


class GuideStill(Write):
    shot_id: str
    prompt: str = Field(min_length=1, max_length=8000)
    parents: list[dict] = Field(default_factory=list, max_length=15)
    repair_of: str | None = None
    region: dict | None = None
    look: str | None = None   # design/200: a look reference, an approved picture of this film


class GuideDrawingVerdict(Write):   # design/200: the operator's verdict on a shot's drawing; retired (A1, 25 Nov 2026): the route refuses it by name, for an older tool
    shot_id: str
    sha256: str
    approved: bool
    quote: str = Field(min_length=1, max_length=500)
    notes: str = Field(default='', max_length=2000)


class GuideStillVerdict(Write):
    shot_id: str
    still_id: str
    sha256: str = ''
    notes: str = Field(default='', max_length=2000)
    quote: str = ''


class GuidePrompt(Write):
    shot_id: str
    prompt: str = Field(min_length=1, max_length=8000)


class GuideCause(Write):
    shot_id: str
    cause: Literal['still', 'guide', 'words', 'model']
    notes: str = Field(min_length=1, max_length=2000)
    fix: str = Field(min_length=1, max_length=2000)


class GuideShoot(Write):
    shot_id: str
    quote: str = ''   # design/222: empty when the operator's word was given on the page ("Make another"); `guide.shoot` refuses a take with no word at all
    cancel: bool = False   # design/222: withdraw the take ordered on the page; nothing is made
    again: bool = False


@app.post('/api/runs/{run_id}/visuals/guide/scene', status_code=201)
def visuals_guide_scene(run_id: UUID, body: GuideScene, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.set_scene(conn, storage(), user, run, outputs, body.shot_id, body.scene, body.overrides), 201)


class GuideSceneCheck(Strict):   # no request_id: nothing is written, so there is nothing to repeat
    shot_id: str = Field(min_length=1, max_length=80)
    scene: dict
    overrides: dict[str, str] = Field(default_factory=dict)


@app.post('/api/runs/{run_id}/visuals/guide/scene/check')
def visuals_guide_scene_check(run_id: UUID, body: GuideSceneCheck, user=User, conn=DB):
    """Stage 1 of the layout speed work (SK, 27 Dec 2026): the checks of a scene with nothing sent. A read: no run lock, no receipt, no entry of
    the run's log. A route of its own, not a field of the send: an older server would refuse an unknown field of `GuideScene` (422)."""
    run, outputs = _visuals_run(conn, user, run_id, [body.shot_id], lock=False)
    return Response(visuals_stage.guarded(lambda: guide.check_scene(conn, storage(), run, outputs, body.shot_id, body.scene, body.overrides)))


@app.post('/api/runs/{run_id}/visuals/guide/verdict')
def visuals_guide_verdict(run_id: UUID, body: GuideVerdict, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.verdict(conn, storage(), user, run, outputs, body.shot_id, body.sha256, body.passed, body.looks, body.notes, request_id=str(body.request_id)))   # lighter checks T2: the same request sent again is the same refusal, never the second; as text: it is saved in the session (a UUID cannot be: every such verdict was a 500)


@app.post('/api/runs/{run_id}/visuals/guide/still', status_code=201)
def visuals_guide_still(run_id: UUID, body: GuideStill, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.request_still(conn, storage(), user, run, outputs, body.shot_id, body.prompt, body.parents, body.repair_of, body.region, body.look), 201)


@app.post('/api/runs/{run_id}/visuals/guide/drawing')
def visuals_guide_drawing(run_id: UUID, body: GuideDrawingVerdict, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.drawing_verdict(conn, storage(), user, run, outputs, body.shot_id, body.sha256, body.approved, body.quote, body.notes))


@app.post('/api/runs/{run_id}/visuals/guide/approve')
def visuals_guide_approve(run_id: UUID, body: GuideStillVerdict, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.approve_still(conn, storage(), user, run, outputs, body.shot_id, body.still_id, body.sha256, body.quote))


@app.post('/api/runs/{run_id}/visuals/guide/reject')
def visuals_guide_reject(run_id: UUID, body: GuideStillVerdict, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.reject_still(conn, storage(), user, run, outputs, body.shot_id, body.still_id, body.notes, body.quote))


@app.post('/api/runs/{run_id}/visuals/guide/prompt')
def visuals_guide_prompt(run_id: UUID, body: GuidePrompt, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.set_prompt(conn, storage(), user, run, outputs, body.shot_id, body.prompt))


@app.post('/api/runs/{run_id}/visuals/guide/cause')
def visuals_guide_cause(run_id: UUID, body: GuideCause, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.cause_retired())   # design/223: retired by name


@app.post('/api/runs/{run_id}/visuals/guide/shoot', status_code=201)
def visuals_guide_shoot(run_id: UUID, body: GuideShoot, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.order_retired() if body.cancel
                         else guide.shoot(conn, storage(), user, run, outputs, body.shot_id, body.quote, body.again), 201)


class GuideCorrect(Write):   # design/223: the assistant's route for a correction (`corrections.send`), or a correction of a shot already accepted (`reopen`)
    shot_id: str
    correction: dict = Field(default_factory=dict)
    reopen: str = ''
    quote: str = ''
    fault: str = ''   # design/231: the kind of fault the operator named, with a reopen


@app.get('/api/runs/{run_id}/visuals/guide-corrections')
def visuals_guide_corrections(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)   # a read never waits for the lock
    store = storage()

    def go():
        session = visuals_stage.session_of(store, run, core.current_outputs(conn, run['id']))
        return corrections.listed(store, session, visuals_stage.current_plan(store, session), visuals_stage.take_jobs(conn, run))
    return Response(visuals_stage.guarded(go))


@app.post('/api/runs/{run_id}/visuals/guide/correct', status_code=201)
def visuals_guide_correct(run_id: UUID, body: GuideCorrect, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: corrections.reopen(conn, storage(), user, run, outputs, body.shot_id, body.reopen, body.quote, body.fault.strip()) if body.reopen.strip()
                         else corrections.send(conn, storage(), user, run, outputs, body.shot_id, body.correction), 201)


class DrawingSet(Write):   # design/200: a thing's drawing set (app/drawings.py); free, nothing is queued
    element_id: str = Field(min_length=1, max_length=80)
    drawing: dict


class DrawingVerdict(Write):
    element_id: str = Field(min_length=1, max_length=80)
    sha256: str
    approved: bool
    quote: str = Field(min_length=1, max_length=500)
    notes: str = Field(default='', max_length=2000)


@app.post('/api/runs/{run_id}/visuals/drawing/set', status_code=201)
def visuals_drawing_set(run_id: UUID, body: DrawingSet, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: drawings.set_drawing(conn, storage(), user, run, outputs, body.element_id, body.drawing), 201)


@app.post('/api/runs/{run_id}/visuals/drawing/verdict')
def visuals_drawing_verdict(run_id: UUID, body: DrawingVerdict, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: drawings.verdict(conn, storage(), user, run, outputs, body.element_id, body.sha256, body.approved, body.quote, body.notes))


@app.get('/api/runs/{run_id}/visuals/drawing/{element_id}')
def visuals_drawing_status(run_id: UUID, element_id: str, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)   # a read never waits for the lock
    return Response(visuals_stage.guarded(lambda: drawings.status(storage(), run, core.current_outputs(conn, run['id']), element_id)))


@app.get('/api/runs/{run_id}/visuals/drawing/{element_id}/file/{name}')
def visuals_drawing_file(run_id: UUID, element_id: str, name: str, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: drawings.file(storage(), run, core.current_outputs(conn, run['id']), element_id, name)))


@app.get('/api/runs/{run_id}/visuals/guide/{shot_id}')
def visuals_guide_status(run_id: UUID, shot_id: str, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)   # a read never waits for the lock
    return Response(visuals_stage.guarded(lambda: guide.status(conn, storage(), run, core.current_outputs(conn, run['id']), shot_id)))


@app.get('/api/runs/{run_id}/visuals/guide/{shot_id}/file/{name}')
def visuals_guide_file(run_id: UUID, shot_id: str, name: str, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: guide.file(storage(), run, core.current_outputs(conn, run['id']), shot_id, name)))


@app.get('/api/runs/{run_id}/visuals/plan')
def visuals_plan_get(run_id: UUID, user=User, conn=DB):   # defect 37: the current plan, for `vw visuals plan`
    run, outputs = _visuals_run(conn, user, run_id)
    return visuals_stage.guarded(lambda: visuals_stage.plan_of(storage(), run, outputs))


@app.get('/api/runs/{run_id}/visuals/scene/{shot_id}')
def visuals_scene_get(run_id: UUID, shot_id: str, user=User, conn=DB):   # design/117 P4: the scene as the loop left it
    run, outputs = _visuals_run(conn, user, run_id)
    return visuals_stage.guarded(lambda: visuals_stage.scene_of(conn, storage(), run, outputs, shot_id))


@app.post('/api/runs/{run_id}/visuals/images', status_code=201)
def visuals_image(run_id: UUID, body: ImageGenerate, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: (guide.older_start_picture_retired(storage(), run, outputs, body_dict(body)), visuals_stage.generate_image(conn, storage(), user, run, outputs, body_dict(body)))[1], 201)


class FootageCorrect(Write):   # design/88 F4
    camera: Literal['cinema', 'mirrorless', 'phone', 'drone', 'mixed'] | None = None
    support: Literal['handheld', 'tripod', 'gimbal', 'mixed'] | None = None
    look: Literal['natural', 'graded', 'log'] | None = None
    quote: str = Field(min_length=1)


@app.post('/api/runs/{run_id}/visuals/footage')
def visuals_footage(run_id: UUID, body: FootageCorrect, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.correct_footage(storage(), user, run, outputs, {'camera': body.camera, 'support': body.support, 'look': body.look}, body.quote))


@app.post('/api/runs/{run_id}/visuals/references/{ref_id}/approve')
def visuals_approve(run_id: UUID, ref_id: str, body: ReferenceApprove, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.approve_reference(storage(), user, run, outputs, ref_id, body.sha256, body.quote, conn))


@app.post('/api/runs/{run_id}/visuals/references/{ref_id}/reapprove')
def visuals_reapprove(run_id: UUID, ref_id: str, body: ReferenceApprove, user=User, conn=DB):   # design/177: `vw visuals approve --ref R --again`
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.reapprove_reference(storage(), user, run, outputs, ref_id, body.sha256, body.quote, conn))


@app.post('/api/runs/{run_id}/visuals/bind')
def visuals_bind(run_id: UUID, body: BindBody, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.bind(storage(), user, run, outputs, body.shot_id, body.references, body.subject_selectors, body.quote))


@app.post('/api/runs/{run_id}/visuals/generator')
def visuals_generator(run_id: UUID, body: GeneratorBody, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.select_generator(storage(), user, run, outputs, body.shot_id, body.provider, body.model))


@app.post('/api/runs/{run_id}/visuals/prepare-take')
def visuals_prepare_take(run_id: UUID, body: PrepareTake, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.older_take_retired())   # integration step D: retired by name (design/35 old ways 38); visuals_stage.prepare_take is deleted in step F


@app.post('/api/runs/{run_id}/visuals/take', status_code=201)
def visuals_take(run_id: UUID, body: ShotBody, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: guide.older_take_retired(), 201)   # the take is sent by `vw guide shoot`, on the operator's word


@app.post('/api/runs/{run_id}/visuals/review')
def visuals_review(run_id: UUID, body: TakeReview, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.review_take(conn, storage(), user, run, outputs, body.job_id, body.decision, body.notes, body.timing_notes, body.quote))


@app.post('/api/runs/{run_id}/visuals/select-take')
def visuals_select_take(run_id: UUID, body: TakeSelect, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.select_by_tool(conn, storage(), user, run, outputs, body.job_id, body.quote, body.notes, body.timing_notes, body.in_s))   # the critic's point 10a: a held item needs no --notes


@app.post('/api/runs/{run_id}/visuals/asset')
def visuals_asset(run_id: UUID, body: AssetBody, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.add_asset(conn, storage(), user, run, outputs, body.shot_id, body.key, body.sha256, body.bytes, body.kind, body.quote, body.made))


@app.post('/api/runs/{run_id}/visuals/treatment')
def visuals_treatment(run_id: UUID, body: TreatmentBody, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.treatment(storage(), user, run, outputs, body.document, body.quote, accept=body.accept, send_back=body.send_back, notes=body.notes))


@app.post('/api/runs/{run_id}/visuals/boards')
def visuals_boards(run_id: UUID, body: BoardsBody, user=User, conn=DB):
    """SK, 23 Nov 2026: the look boards of a film with no camera footage; the page and the chat show what this keeps."""
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.look_boards(conn, storage(), user, run, outputs, make=body.make))


@app.post('/api/runs/{run_id}/visuals/sequence')
def visuals_sequence(run_id: UUID, body: SequenceBody, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.sequence(storage(), user, run, outputs, body.shot_id, body.reference_ids, body.quote))


@app.get('/api/runs/{run_id}/visuals/elements')
def visuals_elements(run_id: UUID, user=User, conn=DB):
    """design/73 R1: where each element is seen in the footage, from the clip logs."""
    run, outputs = _visuals_run(conn, user, run_id)
    store = storage()
    session = visuals_stage.session_of(store, run, outputs)
    plan = visuals_stage.guarded(lambda: visuals_stage.current_plan(store, session))
    package = visuals_stage.load_json(store, visuals_stage.key(run, 'package.json'))
    return Response(visuals_stage.elements_answer(plan, package.get('world_evidence')))   # design/207 (D4): an animal is not listed, it has no reference


# ---------- design/211 part A: the footage pictures (the digest, trial frames, the looks) ----------

from . import ref_find   # noqa: E402


class TrialFrames(Write):
    frames: list[dict[str, Any]] = Field(min_length=1, max_length=40)   # over 8 is the server function's own refusal (TRIAL_TOO_MANY)


class Looks(Write):
    by: str = Field(max_length=20)
    things: list[dict[str, Any]] = Field(min_length=1, max_length=120)


@app.get('/api/runs/{run_id}/visuals/digest')
def visuals_digest(run_id: UUID, user=User, conn=DB):
    """What every analysed clip shows, part by part, and the things to find in it. A read: it never waits for the run's lock."""
    run = core.load_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: ref_find.digest_answer(storage(), run, core.current_outputs(conn, run['id']))))


@app.post('/api/runs/{run_id}/visuals/trials')
def visuals_trials(run_id: UUID, body: TrialFrames, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    cut = ref_find.cut_trials(storage(), run, core.current_outputs(conn, run['id']), body.frames)   # before the run's lock, as the search: helpers do not wait on each other's cutting
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: ref_find.trial_record(storage(), user, run, outputs, body.frames, cut))


@app.post('/api/runs/{run_id}/visuals/looks')
def visuals_looks(run_id: UUID, body: Looks, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: ref_find.look_record(conn, storage(), user, run, outputs, body.things, body.by))


@app.post('/api/runs/{run_id}/visuals/search')
def visuals_search(run_id: UUID, body: SearchBody, user=User, conn=DB):
    found = visuals_stage.search_rows(storage(), core.load_run(conn, user, run_id), body.keywords, body.source)   # design/92, design/121 change 6: before the run's lock
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.search(storage(), user, run, outputs, body.element_id, body.keywords, body.quote, body.source, found))   # design/73 R3


@app.post('/api/runs/{run_id}/visuals/pick', status_code=201)
def visuals_pick(run_id: UUID, body: PickBody, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.pick(storage(), user, run, outputs, body.search_id, body.picks, body.quote), 201)   # design/73 R4


@app.post('/api/runs/{run_id}/visuals/round', status_code=201)
def visuals_round(run_id: UUID, body: RoundStart, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.round_start(storage(), user, run, outputs, body.elements, conn=conn), 201)   # design/79; design/151


@app.post('/api/runs/{run_id}/visuals/round/done')
def visuals_round_done(run_id: UUID, body: RoundDone, user=User, conn=DB):
    def done(run, outputs):   # design/121 change 6: no search at Done; design/151; design/211 review: the tool's door to a paid step of a v2 round needs the operator's words
        visuals_stage.round_word(storage(), run, outputs, body.quote)
        return visuals_stage.round_done(storage(), user, run, outputs, body.verdicts, body.quote, conn=conn)
    return _visuals_call(conn, user, run_id, body, done)


@app.post('/api/runs/{run_id}/visuals/round/sets')
def visuals_round_sets(run_id: UUID, body: RoundSets, user=User, conn=DB):
    def sets(run, outputs):   # design/151; design/211 review: as `round/done`
        visuals_stage.round_word(storage(), run, outputs, body.quote)
        return visuals_stage.round_sets(storage(), user, run, outputs, body.verdicts, body.quote, conn=conn)
    return _visuals_call(conn, user, run_id, body, sets)


@app.post('/api/runs/{run_id}/visuals/round/answer')
def visuals_round_answer(run_id: UUID, body: RoundAnswer, user=User, conn=DB):   # design/177: `vw visuals round --answer`
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.set_answer(storage(), user, run, outputs, body.element_id, body.verdict, body.golden, body.words, all=body.all, marks=body.marks, every=body.every))


class RoundMake(Write):   # design/211: `vw visuals round --make E --quote "<their words>"`: in a v2 round making a set needs the operator's words
    element_id: str
    quote: str = ''


@app.post('/api/runs/{run_id}/visuals/round/make')
def visuals_round_make(run_id: UUID, body: RoundMake, user=User, conn=DB):   # design/177: `vw visuals round --make` (one element id; design/211: and the operator's words)
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.set_make(conn, storage(), user, run, outputs, body.element_id, quote=body.quote))


@app.post('/api/runs/{run_id}/visuals/round/aside')
def visuals_round_aside(run_id: UUID, body: RoundAside, user=User, conn=DB):   # design/177: `vw visuals round --aside` and `--back`
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.set_aside(storage(), user, run, outputs, body.element_id, body.words, body.back))


# ---------- design/211 part B: the looks at the made sets, the second go, the rewrite (a v2 round) ----------

from . import ref_sets   # here, not in the import line at the top: the block of part B stands alone
from . import dressing   # design/233


class RoundLooks(Write):   # `vw visuals round --looks <file>`
    by: str = 'assistant'
    sets: list[dict[str, Any]] = Field(min_length=1, max_length=120)


class RoundRest(Write):   # `vw visuals round --rest --quote "<their words>"`
    quote: str = ''


class RoundRewrite(Write):   # `vw visuals round --rewrite out/round-rewrites.json`
    rows: list[dict[str, Any]] = Field(min_length=1, max_length=120)


@app.get('/api/runs/{run_id}/visuals/round/looks')
def visuals_round_looks_due(run_id: UUID, user=User, conn=DB):
    """The made sets Claude looks at before the operator does. It makes the large copies of their pictures, so it takes the run's lock."""
    run, outputs = _visuals_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: ref_sets.looks_due(storage(), run, outputs)))


@app.post('/api/runs/{run_id}/visuals/round/looks')
def visuals_round_looks(run_id: UUID, body: RoundLooks, user=User, conn=DB):
    # design/220: when the looks of the first sets all say use, the server orders the other sets in the same call (ref_sets.rest_by_check)
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: ref_sets.rest_by_check(
        conn, storage(), user, run, outputs, ref_sets.round_looks(storage(), user, run, outputs, body.sets, body.by)))


class PictureLooks(Write):   # design/217 (C2): `vw visuals pictures --looks <file>`
    by: str = 'assistant'
    pictures: list[dict[str, Any]] = Field(min_length=1, max_length=200)


@app.get('/api/runs/{run_id}/visuals/pictures/looks')
def visuals_picture_looks_due(run_id: UUID, user=User, conn=DB):
    """design/217: the step-6 pictures that wait for Claude's check, with their lines. It makes the large copies and stamps the pictures that waited for the model's check, so it takes the run's lock."""
    from . import pictures
    run, outputs = _visuals_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: pictures.looks_due(storage(), run, outputs, visuals_stage.take_jobs(conn, run))))   # design/222: with the takes that wait for Claude's check


@app.post('/api/runs/{run_id}/visuals/pictures/looks')
def visuals_picture_looks(run_id: UUID, body: PictureLooks, user=User, conn=DB):
    from . import pictures
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: pictures.record_looks(storage(), user, run, outputs, body.pictures, body.by, visuals_stage.take_jobs(conn, run)))


@app.post('/api/runs/{run_id}/visuals/round/rest')
def visuals_round_rest(run_id: UUID, body: RoundRest, user=User, conn=DB):
    def rest(run, outputs):   # the chat tool's door: paid, so the operator's words are required here (the page's click is its own word: page_flow calls ref_sets.round_rest itself)
        visuals_stage.need(body.quote.strip(), ref_sets.MAKE_NO_QUOTE.format(eid='The other sets'))
        return ref_sets.round_rest(conn, storage(), user, run, outputs, body.quote)
    return _visuals_call(conn, user, run_id, body, rest)


class RoundThings(Write):   # design/216b: `vw visuals round --things work/visuals/things.json`
    rows: list[dict[str, Any]] = Field(min_length=1, max_length=120)


@app.get('/api/runs/{run_id}/visuals/round/things')
def visuals_round_things_asked(run_id: UUID, user=User, conn=DB):
    run, outputs = _visuals_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: ref_sets.things_asked(storage(), run, outputs)))


@app.post('/api/runs/{run_id}/visuals/round/things')
def visuals_round_things(run_id: UUID, body: RoundThings, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: ref_sets.round_things(conn, storage(), user, run, outputs, body.rows))


class Dressing(Write):   # design/233: `vw visuals dressing --file out/scene-dressing.json`: the helper's answer for the whole film
    items: list[Any] = Field(max_length=400)
    places: list[Any] = Field(default_factory=list, max_length=200)


class DressingStrike(Write):   # `vw visuals dressing --strike D1,D4 --quote "…"`: some items, a place's, or all
    ids: list[str] = Field(default_factory=list, max_length=400)
    place: str = ''
    everything: bool = False
    quote: str = Field(min_length=1, max_length=2000)


@app.get('/api/runs/{run_id}/visuals/dressing')
def visuals_dressing_view(run_id: UUID, user=User, conn=DB):
    run, outputs = _visuals_run(conn, user, run_id)

    def read():
        session = visuals_stage.session_of(storage(), run, outputs)
        return dressing.view(session, visuals_stage.current_plan(storage(), session))
    return Response(visuals_stage.guarded(read))


@app.post('/api/runs/{run_id}/visuals/dressing')
def visuals_dressing(run_id: UUID, body: Dressing, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: dressing.record(storage(), user, run, outputs, body.items, body.places))


@app.post('/api/runs/{run_id}/visuals/dressing/strike')
def visuals_dressing_strike(run_id: UUID, body: DressingStrike, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: dressing.strike(storage(), user, run, outputs, ids=body.ids, place=body.place or None,
                                                                                         everything=body.everything, words=body.quote))


@app.get('/api/runs/{run_id}/visuals/round/rewrite')
def visuals_round_rewrites_due(run_id: UUID, user=User, conn=DB):
    """The sets that wait for Claude's where line or rewrite. It stores the marked copies of their pictures, so it takes the run's lock."""
    run, outputs = _visuals_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: ref_sets.rewrites_due(storage(), run, outputs)))


@app.post('/api/runs/{run_id}/visuals/round/rewrite')
def visuals_round_rewrite(run_id: UUID, body: RoundRewrite, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: ref_sets.round_rewrite(conn, storage(), user, run, outputs, body.rows))


@app.post('/api/runs/{run_id}/visuals/own', status_code=201)
def visuals_own(run_id: UUID, body: OwnPicture, user=User, conn=DB):   # design/177: `vw visuals own`
    import base64 as b64
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.supply_own(conn, storage(), user, run, outputs, body.element_id,
                         content=b64.b64decode(body.content_base64) if body.content_base64 else None, url=body.url, name=body.name, words=body.words, shot_id=body.shot_id), 201)


@app.post('/api/runs/{run_id}/visuals/round/picks')
def visuals_round_picks(run_id: UUID, body: RoundPicks, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.round_picks(storage(), user, run, outputs, body.picks, body.quote, body.ignore))


@app.post('/api/runs/{run_id}/visuals/nothing-fits')
def visuals_nothing_fits(run_id: UUID, body: NothingFits, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.nothing_fits(storage(), user, run, outputs, body.search_id, body.reason))   # design/73 R4b


@app.post('/api/runs/{run_id}/visuals/ask')
def visuals_ask(run_id: UUID, body: Ask, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.ask(storage(), user, run, outputs, body.item, body.question, body.choices, body.cost_inr, body.keeps))   # design/110 rule 0


@app.post('/api/runs/{run_id}/visuals/answer')
def visuals_answer(run_id: UUID, body: Answer, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.answer(storage(), user, run, outputs, body.item, body.answer))   # design/110 rule 0


@app.post('/api/runs/{run_id}/visuals/correction')
def visuals_correction(run_id: UUID, body: CorrectionAnswer, user=User, conn=DB):   # row 627, fix 6: one server function for the chat and for a page
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.ref_correction_answer(conn, storage(), user, run, outputs, body.elements, body.decision, body.quote, body.shots))


@app.post('/api/runs/{run_id}/visuals/round/undo')
def visuals_round_undo(run_id: UUID, body: RoundUndo, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.round_undo(storage(), user, run, outputs, body.quote))   # design/110 rule 0


@app.post('/api/runs/{run_id}/visuals/not-this')
def visuals_not_this(run_id: UUID, body: NotThis, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.not_this(storage(), user, run, outputs, body.element_id))   # design/111 F12


@app.post('/api/runs/{run_id}/visuals/push')
def visuals_push(run_id: UUID, body: PushPlace, user=User, conn=DB):   # 9 Dec 2026: the page gives the same place with a picture's "yes" (page_flow._pictures_answer)
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.set_push_place(storage(), user, run, outputs, body.shot_id, body.x, body.y, body.quote, conn, off=body.off))


@app.post('/api/runs/{run_id}/visuals/revise')
def visuals_revise(run_id: UUID, body: GapRevise, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.revise_gap(storage(), user, run, outputs, body.gap_id, body.notes, body.quote))   # design/76


@app.post('/api/runs/{run_id}/visuals/references/{ref_id}/reject')
def visuals_reject(run_id: UUID, ref_id: str, body: ReferenceReject, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.reject_reference(storage(), user, run, outputs, ref_id, body.notes, body.quote, conn))   # design/74 L7


@app.get('/api/runs/{run_id}/visuals/feedback')
def visuals_feedback(run_id: UUID, user=User, conn=DB):
    """design/74 L7: the feedback records in the library's shape, as YAML text inside the answer."""
    run = core.load_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: visuals_stage.feedback(storage(), run, core.current_outputs(conn, run['id']))))


@app.get('/api/runs/{run_id}/visuals/budget')
def visuals_budget(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response(visuals_stage.guarded(lambda: visuals_stage.budget(conn, storage(), run, core.current_outputs(conn, run['id']))))


class CapBody(Write):
    inr: float = Field(gt=0)
    quote: str = Field(min_length=1, max_length=2048)


@app.post('/api/runs/{run_id}/visuals/cap')
def visuals_cap(run_id: UUID, body: CapBody, user=User, conn=DB):   # design/207: the owner sets another cost limit for one film, with their words
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.set_cap(conn, storage(), user, run, outputs, body.inr, body.quote))


@app.post('/api/runs/{run_id}/visuals/still')
def visuals_still(run_id: UUID, body: StillBody, user=User, conn=DB):
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.still_from_reference(storage(), user, run, outputs, body.shot_id, body.reference_id, body.quote,
                                                                                                                                 {'reason': body.reuse, 'considered': body.considered}, body.crop, body.move))


@app.post('/api/runs/{run_id}/visuals/references/{ref_id}/fix')
def visuals_fix(run_id: UUID, ref_id: str, body: Write, user=User, conn=DB):   # design/96 X1: a fix only on request
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.request_fix(conn, storage(), user, run, outputs, ref_id))


@app.post('/api/runs/{run_id}/visuals/unplace')
def visuals_unplace(run_id: UUID, body: UnplaceBody, user=User, conn=DB):   # design/94 R1.8: a shot and the operator's words
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.unplace(storage(), user, run, outputs, body.shot_id, body.quote))


@app.post('/api/runs/{run_id}/visuals/clip')
def visuals_clip(run_id: UUID, body: ClipBody, user=User, conn=DB):   # design/89 B3
    if body.propose is not None:   # phase 4 part E: the assistant proposes; the server asks the operator on a card
        return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.propose_clips(storage(), user, run, outputs, body.shot_id, body.propose))
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.fill_clip(storage(), user, run, outputs, body.shot_id, body.clip_id, body.in_s, body.quote,
                                                                                               {'reason': body.reuse, 'considered': body.considered}, body.crop))


@app.post('/api/runs/{run_id}/visuals/reuse')
def visuals_reuse(run_id: UUID, body: ReuseApprove, user=User, conn=DB):   # design/89 H7; design/207 (D2): retired, kept for an older tool: it answers that a reuse no longer needs approval
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.approve_reuse(storage(), user, run, outputs, body.shot_id, body.quote))


@app.post('/api/runs/{run_id}/visuals/likeness')
def visuals_likeness(run_id: UUID, body: Likeness, user=User, conn=DB):   # design/207 (D1): `vw visuals likeness`; the page's permission line calls the same function
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.likeness(storage(), user, run, outputs, body.element_id, body.quote, conn=conn, stand_in=body.stand_in))


@app.post('/api/runs/{run_id}/visuals/references/{ref_id}/note')
def visuals_ref_note(run_id: UUID, ref_id: str, body: RefNote, user=User, conn=DB):   # design/106 N4
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.note_reference(storage(), user, run, outputs, ref_id, body.note))


@app.post('/api/runs/{run_id}/visuals/specs')
def visuals_specs(run_id: UUID, body: SpecsApprove, user=User, conn=DB):   # design/106 D5
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.approve_specs(storage(), user, run, outputs, body.quote))


@app.post('/api/runs/{run_id}/visuals/spec-correction')
def visuals_spec_correction(run_id: UUID, body: SpecCorrection, user=User, conn=DB):   # design/106 D4
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.correct_spec(storage(), user, run, outputs, body.shot_id, body.words))


@app.post('/api/runs/{run_id}/visuals/spec')
def visuals_spec(run_id: UUID, body: SpecApprove, user=User, conn=DB):   # design/89 D4
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.approve_spec(storage(), user, run, outputs, body.shot_id, body.quote))


@app.post('/api/runs/{run_id}/visuals/measure')
def visuals_measure(run_id: UUID, body: MeasureBody, user=User, conn=DB):   # design/89 D2
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.measure(storage(), user, run, outputs, body.reference_ids, body.question))


@app.post('/api/runs/{run_id}/visuals/record', status_code=201)
def visuals_record(run_id: UUID, body: GapBody, user=User, conn=DB):
    gap_ids = body.gap_ids or ([body.gap_id] if body.gap_id else [])
    if not gap_ids:
        raise Problem(422, 'VISUALS_CONTRACT', 'Name the gaps to record (gap_ids), or all.')
    return _visuals_call(conn, user, run_id, body, lambda run, outputs: visuals_stage.record_gaps(conn, storage(), user, run, outputs, gap_ids, body.quote), 201)


# ---------- stage 2: options / master / first cut ----------

def _stage_run(conn, user, run_id, stage):
    run = core.load_run(conn, user, run_id, lock=True, stage=stage)
    if run['status'] == 'closed':
        raise Problem(409, 'RUN_CLOSED', 'This run is closed.')
    nxt = core.next_for(conn, run)
    if nxt['stage'] not in (stage if isinstance(stage, tuple) else (stage,)):   # design/98: a slide answer is taken at options or master
        raise Problem(409, 'NOT_ALLOWED', f"The next step is {nxt['stage']!r}, not {stage!r}.", next=nxt)
    outputs = core.current_outputs(conn, run['id'])
    if (run.get('film') or {}).get('language_of'):   # SK, 1 Dec 2026: a language run in the editor's flow: its recorded language film is its film
        from . import language
        outputs = language.as_film(outputs)
    return run, outputs


def _s2(conn, user, run_id, stage, body, fn, status=200):
    run, outputs = _stage_run(conn, user, run_id, stage)
    st, resp = core.with_receipt(conn, user, body_dict(body), lambda: (status, fn(run, outputs)))
    return Response(resp, status_code=st)


@app.post('/api/runs/{run_id}/options/prepare')
def options_prepare(run_id: UUID, body: Write, user=User, conn=DB):
    return _s2(conn, user, run_id, 'options', body, lambda run, outputs: stage2.prepare(conn, storage(), user, run, outputs))


@app.get('/api/runs/{run_id}/options/coverage')
def options_coverage(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response(stage2.coverage(storage(), run))


@app.post('/api/runs/{run_id}/options/scenes', dependencies=[Depends(size_guard)])
def options_scenes(run_id: UUID, body: ScenesBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'options', body, lambda run, outputs: stage2.set_scenes(conn, storage(), user, run, outputs, body.document, body.quote))


@app.post('/api/runs/{run_id}/options/check', dependencies=[Depends(size_guard)])
def options_check(run_id: UUID, body: OptionsDoc, user=User, conn=DB):
    run, _ = _stage_run(conn, user, run_id, 'options')
    return Response(stage2.check(storage(), run, body.document))


@app.post('/api/runs/{run_id}/options/propose', dependencies=[Depends(size_guard)])
def options_propose(run_id: UUID, body: OptionsDoc, user=User, conn=DB):
    return _s2(conn, user, run_id, 'options', body, lambda run, outputs: stage2.propose(conn, storage(), user, run, body.document))


@app.post('/api/runs/{run_id}/options/frames')
def options_frames(run_id: UUID, body: FramesBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'options', body, lambda run, outputs: stage2.frames(storage(), user, run, body.sub_clip_id, body.edge))


@app.post('/api/runs/{run_id}/options/library')
def options_library(run_id: UUID, body: Write, user=User, conn=DB):
    return _s2(conn, user, run_id, 'options', body, lambda run, outputs: stage2.library(conn, storage(), user, run, outputs))


@app.post('/api/runs/{run_id}/options/stills')
def options_stills(run_id: UUID, body: StillsBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'options', body, lambda run, outputs: stage2.stills(storage(), user, run, body.sub_clip_id, body.in_frame, body.out_frame, body.step_s))


@app.post('/api/runs/{run_id}/options/inspect', status_code=201)
def options_inspect(run_id: UUID, body: FramesBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'options', body, lambda run, outputs: stage2.inspect(conn, storage(), user, run, body.sub_clip_id, body.edge), 201)


@app.post('/api/runs/{run_id}/stage2/render', status_code=201)
def stage2_render(run_id: UUID, body: RenderBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'options' if body.film == 'review' else 'master', body, lambda run, outputs: stage2.render(conn, storage(), user, run, body.film), 201)


@app.get('/api/runs/{run_id}/stage2')
def stage2_status(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)   # it saves the session (ticket 9)
    return Response(stage2.status(conn, storage(), run))


@app.get('/api/runs/{run_id}/options/{option_number}')
def options_show(run_id: UUID, option_number: int, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response(stage2.show(storage(), run, option_number))


@app.get('/api/runs/{run_id}/options/log/{unit}')
def options_log(run_id: UUID, unit: str, user=User, conn=DB):
    run = core.load_run(conn, user, run_id)
    return Response(stage2.log_key(storage(), run, core.current_outputs(conn, run['id']), unit))


@app.post('/api/runs/{run_id}/options/record', status_code=201)
def options_record(run_id: UUID, body: Quote, user=User, conn=DB):
    return _s2(conn, user, run_id, 'options', body, lambda run, outputs: stage2.record_options(conn, storage(), user, run, body.quote), 201)


@app.post('/api/runs/{run_id}/master/decide')
def master_decide(run_id: UUID, body: DecideBody, user=User, conn=DB):
    return _s2(conn, user, run_id, ('options', 'master'), body, lambda run, outputs: stage2.decide(conn, storage(), user, run, body.slide, body.action, body.note, body.edit, body.sub_clip_id))


@app.get('/api/runs/{run_id}/master/others')
def master_others(run_id: UUID, slide: str, user=User, conn=DB):
    """SK, 23 Nov 2026: the other clips of one row, in the server's order; the review page shows the same list."""
    run, _ = _stage_run(conn, user, run_id, ('options', 'master'))
    return Response(stage2.others(storage(), run, slide))


@app.get('/api/runs/{run_id}/master/slides')
def master_slides(run_id: UUID, user=User, conn=DB):
    run, _ = _stage_run(conn, user, run_id, 'master')
    return Response(stage2.slides_view(storage(), run))


@app.post('/api/runs/{run_id}/master/rule')
def master_rule(run_id: UUID, body: RuleBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'master', body, lambda run, outputs: stage2.add_rule(storage(), user, run, body.rule, body.quote))


@app.post('/api/runs/{run_id}/master/build')
def master_build(run_id: UUID, body: Write, user=User, conn=DB):
    return _s2(conn, user, run_id, 'master', body, lambda run, outputs: stage2.build_master(conn, storage(), user, run))


@app.post('/api/runs/{run_id}/master/record', status_code=201)
def master_record(run_id: UUID, body: Quote, user=User, conn=DB):
    return _s2(conn, user, run_id, 'master', body, lambda run, outputs: stage2.record_master(conn, storage(), user, run, body.quote), 201)


@app.post('/api/runs/{run_id}/first-cut/record', status_code=201)
def first_cut_record(run_id: UUID, body: Quote, user=User, conn=DB):
    return _s2(conn, user, run_id, 'first_cut', body, lambda run, outputs: stage2.record_first_cut(conn, storage(), user, run, outputs, body.quote), 201)


# ---------- stage 3: assembly / delivery ----------

@app.post('/api/runs/{run_id}/assembly/prepare')
def assembly_prepare(run_id: UUID, body: Write, user=User, conn=DB):
    return _s2(conn, user, run_id, 'assembly', body, lambda run, outputs: stage3.prepare(conn, storage(), user, run, outputs))


@app.post('/api/runs/{run_id}/assembly/choose')
def assembly_choose(run_id: UUID, body: ChooseBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'assembly', body, lambda run, outputs: stage3.choose(storage(), user, run, body.shot_id, body.offset_frames, body.end_policy, body.accept_as_is))


class ZoomBody(Write):   # 29 Dec 2026: a slow zoom-in on a finished AI video take; a missing quote or a wrong figure is refused by the server in plain words
    shot_id: str = Field(min_length=1, max_length=120)
    to: float | None = None
    x: float | None = None
    y: float | None = None
    off: bool = False
    quote: str = Field(default='', max_length=2000)


@app.post('/api/runs/{run_id}/assembly/zoom')
def assembly_zoom(run_id: UUID, body: ZoomBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'assembly', body, lambda run, outputs: stage3.zoom(conn, storage(), user, run, outputs, body.shot_id, body.to, body.x, body.y, body.quote, body.off))


@app.post('/api/runs/{run_id}/assembly/stabilize')
def assembly_stabilize(run_id: UUID, body: StabBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'assembly', body, lambda run, outputs: stage3.stabilize(storage(), user, run, body.sub_clip_id, body.choice))


@app.post('/api/runs/{run_id}/assembly/build')
def assembly_build(run_id: UUID, body: Write, user=User, conn=DB):
    return _s2(conn, user, run_id, 'assembly', body, lambda run, outputs: stage3.build(conn, storage(), user, run, outputs))


class MusicStep(Write):
    what: Literal['words', 'approve', 'sample', 'accept', 'none', 'make']
    words: str = Field(default='', max_length=2000)
    quote: str = Field(default='', max_length=2000)
    again: bool = False
    sample_job_id: str | None = Field(default=None, max_length=128)


@app.get('/api/runs/{run_id}/music')
def music_status(run_id: UUID, user=User, conn=DB):
    """Background music under the voice (SK, 10 Dec 2026): where it stands and what is next. The chat tool and a page read the same answer."""
    from . import music
    run, _ = _stage_run(conn, user, run_id, 'assembly')
    return Response(music.step(conn, storage(), run, user, 'status'))


@app.post('/api/runs/{run_id}/music')
def music_step(run_id: UUID, body: MusicStep, user=User, conn=DB):
    from . import music
    return _s2(conn, user, run_id, 'assembly', body, lambda run, outputs: music.step(conn, storage(), run, user, body.what, body.words, body.quote, body.again, sample_job_id=body.sample_job_id))


@app.post('/api/runs/{run_id}/assembly/render', status_code=201)
def assembly_render(run_id: UUID, body: Write, user=User, conn=DB):
    return _s2(conn, user, run_id, 'assembly', body, lambda run, outputs: stage3.render(conn, storage(), user, run), 201)


@app.get('/api/runs/{run_id}/stage3')
def stage3_status(run_id: UUID, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)   # it saves the session (ticket 9)
    return Response(stage3.status(conn, storage(), run))


@app.post('/api/runs/{run_id}/assembly/review')
def assembly_review(run_id: UUID, body: ReviewBody, user=User, conn=DB):
    return _s2(conn, user, run_id, 'assembly', body, lambda run, outputs: stage3.review(conn, storage(), user, run, body.decision, body.notes, body.frame_notes, body.quote))


@app.post('/api/runs/{run_id}/assembly/record', status_code=201)
def assembly_record(run_id: UUID, body: Quote, user=User, conn=DB):
    return _s2(conn, user, run_id, 'assembly', body, lambda run, outputs: stage3.record(conn, storage(), user, run, body.quote), 201)


class OverlayStart(Write):
    answer: str
    kinds: list[str] | None = None
    look: dict | None = None
    quote: str = Field(min_length=1, max_length=2000)


# ---------- the mascot (big release of 1 Dec 2026, Part B): a client's mascot and its clips; the step of the film after the text overlays ----------

class MascotAdd(Write):
    name: str = Field(min_length=1, max_length=120)
    lock: str = Field(min_length=1, max_length=2000)      # the character's fixed description
    pictures: list[dict]                                   # [{'name', 'key'}], the main reference picture first; each uploaded by the tool (`mascot.uploaded`)
    quote: str = Field(min_length=1, max_length=2000)


class MascotClip(Write):
    name: str = Field(min_length=1, max_length=120)
    best_for: str = ''
    key: str | None = None                                 # add: the six-second clip on green, uploaded by the tool (`mascot.uploaded`)
    decision: str | None = None                            # approve, reject, never-use
    quote: str = Field(min_length=1, max_length=2000)


class MascotStart(Write):
    answer: str
    quote: str = Field(min_length=1, max_length=2000)


class MascotList(Write):
    document: dict


class MascotDecision(Write):
    moment: str
    decision: str                                          # approve, remove, change
    row: dict | None = None                                # change: the moment written whole
    quote: str = Field(min_length=1, max_length=2000)


def _mascot_write(conn, user, run_id, body, fn):
    """A write on the client's mascot: it belongs to the client, so it is not tied to a step of the film; the film only names the client."""
    run = core.load_run(conn, user, run_id, lock=True)
    if not run.get('client_id'):
        raise Problem(409, 'NOT_ALLOWED', 'This film names no client yet; a mascot belongs to a client.')
    from . import mascot
    mascot.lock(conn, run['client_id'])   # two films of one client writing the library at once: one waits for the other
    st, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, fn(run)))
    return Response(resp, status_code=st)


def _mascot_library(store, run, pictures=False):
    import base64
    from . import mascot
    lib = mascot.library(store, run.get('client_id'))
    if not lib:
        return {'mascot': None, 'clips': []}
    out = {'mascot': lib['name'], 'lock': lib['lock'], 'clips': [{k: c.get(k) for k in ('name', 'best_for', 'status', 'never_use', 'words', 'source')} for c in lib['clips']]}
    if pictures:   # for the chat: the main reference picture, and the dark-and-light picture of each clip that waits for the operator
        out['picture_base64'] = base64.b64encode(store.get(lib['pictures'][0]['key'])).decode()
        for c, shown in zip(lib['clips'], out['clips']):
            if c['status'] == 'pending':
                shown['check_base64'] = base64.b64encode(store.get(c['check_key'])).decode()
                shown['clip_key'] = c['key']   # the moving clip, for the operator to watch before approving it
    return out


@app.get('/api/runs/{run_id}/mascot/library')
def mascot_library(run_id: UUID, user=User, conn=DB):
    """The mascot of this film's client: its clips, and the pictures the operator approves a new clip on."""
    return Response(_mascot_library(storage(), core.load_run(conn, user, run_id), pictures=True))


@app.post('/api/runs/{run_id}/mascot/library', dependencies=[Depends(plan_size_guard)])
def mascot_add(run_id: UUID, body: MascotAdd, user=User, conn=DB):
    import base64 as b64
    from . import mascot

    def fn(run):
        kinds = {'png': 'image/png', 'jpg': 'image/jpeg', 'jpeg': 'image/jpeg'}
        pictures = [(str(p.get('name') or ''), mascot.uploaded(storage(), run, p.get('key')), kinds.get(str(p.get('name') or '').rsplit('.', 1)[-1].lower())) for p in body.pictures]
        mascot.add_mascot(storage(), run['client_id'], body.name, body.lock, pictures)
        return _mascot_library(storage(), run)
    return _mascot_write(conn, user, run_id, body, fn)


@app.post('/api/runs/{run_id}/mascot/clip', dependencies=[Depends(plan_size_guard)])
def mascot_clip(run_id: UUID, body: MascotClip, user=User, conn=DB):
    """Add a clip to the client's mascot (it then waits for the operator, shown on dark and light), or record the operator's word on one."""
    import base64 as b64
    import tempfile
    from . import mascot

    def fn(run):
        store = storage()
        if body.key:
            with tempfile.TemporaryDirectory() as folder:   # ponytail: FFmpeg runs inside the request (a six-second clip, a few seconds); a worker job if clips ever get long
                mascot.add_clip(store, run['client_id'], body.name, body.best_for, mascot.uploaded(store, run, body.key), folder)
        elif body.decision in ('approve', 'reject'):
            mascot.decide_clip(store, run['client_id'], body.name, body.decision == 'approve', body.quote)
        elif body.decision == 'never-use':
            mascot.never_use(store, run['client_id'], body.name, body.quote)
        else:
            raise Problem(422, 'MASCOT_CLIP', 'Give the clip as a file to add it, or a decision: approve, reject, never-use.')
        return _mascot_library(store, run)
    return _mascot_write(conn, user, run_id, body, fn)


@app.get('/api/runs/{run_id}/mascot/start')
def mascot_start_card(run_id: UUID, user=User, conn=DB):
    """The start question: does this film have a mascot? With the client's mascot when it has one."""
    from . import mascot_stage
    run = core.load_run(conn, user, run_id)
    store = storage()
    return Response({**_mascot_library(store, run, pictures=True), 'answers': [{'id': a, 'label': label} for a, label in mascot_stage.ANSWERS],
                     'recorded': mascot_stage.session_of(store, run).get('start')})


@app.post('/api/runs/{run_id}/mascot/start')
def mascot_start_answer(run_id: UUID, body: MascotStart, user=User, conn=DB):
    from . import mascot, mascot_stage, overlay_stage

    def fn(run, outputs):
        store = storage()
        lib = mascot.library(store, run.get('client_id'))
        session = mascot_stage.session_of(store, run)
        problems = mascot_stage.answer(store, run, session, body.answer, lib)
        if problems:
            raise Problem(422, 'MASCOT_START', problems[0])
        out = {'start': session['start'], 'open': mascot_stage.open_points(session, lib)}
        if body.answer == 'yes':   # the advice, the client's mascot and the film's shots with their numbered words: what the list is written from
            guide = (Path(__file__).resolve().parents[1] / 'procedures' / 'mascot-guide.md').read_text(encoding='utf-8') + mascot_stage.library_part(lib)
            try:
                film_, _page, events, _keys, _overlays, _lib = mascot_stage.context(store, run, outputs, conn)
            except Problem:
                film_, events = None, ()
            out['guide'] = guide + overlay_stage.film_part(film_, events, overlay_stage.drawn_ids(store, run, outputs))
        return out
    return _s2(conn, user, run_id, ('visuals', 'assembly'), body, fn)


@app.get('/api/runs/{run_id}/mascot')
def mascot_show(run_id: UUID, user=User, conn=DB):
    """The mascot step: the moments with their pictures, what the worker is busy with, what the editor's package still waits for."""
    from . import mascot_stage
    run = core.load_run(conn, user, run_id, lock=True)   # the workers' results are taken into the record here, so under the run's lock
    store = storage()
    film_, page, events, keys, overlays, lib = mascot_stage.context(store, run, core.current_outputs(conn, run['id']), conn)
    return Response(mascot_stage.after(conn, store, run, mascot_stage.session_of(store, run), film_, page, events, keys, lib, (), overlays))


@app.post('/api/runs/{run_id}/mascot/list', dependencies=[Depends(size_guard)])
def mascot_list(run_id: UUID, body: MascotList, user=User, conn=DB):
    from . import mascot_stage

    def fn(run, outputs):
        store = storage()
        film_, page, events, keys, overlays, lib = mascot_stage.context(store, run, outputs, conn)
        session = mascot_stage.session_of(store, run)
        out = mascot_stage.propose(store, run, session, body.document, film_, lib, overlays)
        if out['problems']:
            raise Problem(422, 'MASCOT_LIST', 'The list was not recorded. ' + ' | '.join(out['problems']), problems=out['problems'])
        return mascot_stage.after(conn, store, run, session, film_, page, events, keys, lib, out['to_draw'], overlays)
    return _s2(conn, user, run_id, ('visuals', 'assembly'), body, fn)


class MascotNew(Write):
    moment: str
    pose: str | None = None                                # the end pose in words: asks the end-pose picture (paid)
    approve_pose: bool = False                             # the operator's yes to the end-pose picture
    video: str | None = None                               # the movement (by pictures) or the one change (an edit): asks the six-second video (paid)
    name: str = ''                                         # the new clip's name in the library
    best_for: str = ''
    quote: str = Field(min_length=1, max_length=2000)


@app.post('/api/runs/{run_id}/mascot/new', dependencies=[Depends(size_guard)])
def mascot_new_clip(run_id: UUID, body: MascotNew, user=User, conn=DB):
    """A new clip of the mascot for one moment: its end-pose picture, the operator's yes to it, then its video. Each paid call counts against the film's cost limit."""
    from . import mascot_new, mascot_stage, visuals_stage

    def fn(run, outputs):
        store = storage()
        film_, page, events, keys, overlays, lib = mascot_stage.context(store, run, outputs, conn)
        session = mascot_stage.session_of(store, run)
        if (session.get('start') or {}).get('answer') != 'yes':
            raise Problem(409, 'MASCOT_NEW', 'This film has no mascot step open (`vw mascot start`).')
        visuals = visuals_stage.session_of(store, run, outputs)
        if body.pose:
            mascot_new.ask_pose(conn, store, run, session, visuals, lib, body.moment, body.pose)
        elif body.approve_pose:
            mascot_new.pose_approved(mascot_new.making(session, body.moment), body.quote)
        elif body.video:
            mascot_new.ask_video(conn, store, run, session, visuals, lib, body.moment, body.video, body.name, body.best_for)
        else:
            raise Problem(422, 'MASCOT_NEW', 'Give one of: the end pose (`--pose`), the yes to it (`--approve-pose`), or the video (`--video`).')
        mascot_stage.save_session(store, run, session)
        return mascot_stage.after(conn, store, run, session, film_, page, events, keys, lib, (), overlays)
    return _s2(conn, user, run_id, ('visuals', 'assembly'), body, fn)


@app.post('/api/runs/{run_id}/mascot/decide', dependencies=[Depends(size_guard)])
def mascot_decide(run_id: UUID, body: MascotDecision, user=User, conn=DB):
    from . import mascot_stage

    def fn(run, outputs):
        store = storage()
        film_, page, events, keys, overlays, lib = mascot_stage.context(store, run, outputs, conn)
        session = mascot_stage.session_of(store, run)
        out = mascot_stage.decide(store, run, session, body.moment, body.decision, film_, lib, body.row, overlays)
        if out['problems']:
            raise Problem(422, 'MASCOT_DECISION', out['problems'][0])
        return mascot_stage.after(conn, store, run, session, film_, page, events, keys, lib, out['to_draw'], overlays)
    return _s2(conn, user, run_id, ('visuals', 'assembly'), body, fn)


def _overlay_film(run, outputs):
    """What the start card needs of the film: its font and the scripts it is written in."""
    return {'font': film.font(run), 'scripts': sorted(_film_scripts(outputs)) or ['latin'], 'colours': film.colours(run)}   # colours: Set 4, the heading colour said on the start card


@app.get('/api/runs/{run_id}/overlays/start')
def overlays_start_card(run_id: UUID, user=User, conn=DB):
    """Text overlays (28 Nov 2026): the one start card, with the sample pictures of the cards and what is recorded."""
    import base64
    from . import overlay_stage
    run = core.load_run(conn, user, run_id)
    card = overlay_stage.start_card(_overlay_film(run, core.current_outputs(conn, run['id'])), overlay_stage.kept_look(storage(), run.get('client_id')))
    for c in card['cards']:
        p = Path(__file__).resolve().parents[1] / c['sample']
        c['base64'] = base64.b64encode(p.read_bytes()).decode() if p.exists() else None
    session = overlay_stage.session_of(storage(), run)
    fonts = overlay_stage.font_picture(storage(), run, session, None, _overlay_film(run, core.current_outputs(conn, run['id'])))   # SK, 2 Dec 2026: the fonts as a picture
    return Response({**card, 'font_picture': fonts['picture'], **({'font_picture_note': fonts['note']} if fonts.get('note') else {}), 'recorded': session.get('start')})


@app.post('/api/runs/{run_id}/overlays/start')
def overlays_start_answer(run_id: UUID, body: OverlayStart, user=User, conn=DB):
    from . import overlay_stage

    def fn(run, outputs):
        session = overlay_stage.session_of(storage(), run)
        problems = overlay_stage.answer(storage(), run, session, {'answer': body.answer, 'kinds': body.kinds, 'look': body.look}, _overlay_film(run, outputs))
        if problems:
            raise Problem(422, 'OVERLAY_START', problems[0])
        guide = (Path(__file__).resolve().parents[1] / 'procedures' / 'overlay-guide.md').read_text(encoding='utf-8') if body.answer != 'none' else None
        if guide:   # ticket 73: the advice carries the film's shots and numbered words; without them no overlay can be tied to a word
            try:
                film_, _page, events, _keys = overlay_stage.context(storage(), run, outputs)
            except Problem:
                film_, events = None, ()   # the visuals are not all recorded yet
            guide += overlay_stage.film_part(film_, events, overlay_stage.drawn_ids(storage(), run, outputs)) + overlay_stage.rules_part(film.category(run))   # T8
        return {'start': session['start'], 'open': overlay_stage.open_points(session), **({'guide': guide} if guide else {})}
    return _s2(conn, user, run_id, ('visuals', 'assembly'), body, fn)


class OverlayList(Write):
    document: dict


class OverlayDecision(Write):
    overlay: str | None = None        # O01; none with "approve-all"
    decision: str                     # approve, remove, change, approve-all
    row: dict | None = None           # change: the overlay written whole
    quote: str = Field(min_length=1, max_length=2000)


@app.get('/api/runs/{run_id}/overlays')
def overlays_show(run_id: UUID, user=User, conn=DB):
    """Text overlays: the list with each overlay's still picture, what the worker is busy with, what the editor's package still waits for."""
    from . import overlay_stage
    run = core.load_run(conn, user, run_id)
    film_, page, _events, _keys = overlay_stage.context(storage(), run, core.current_outputs(conn, run['id']))
    return Response(overlay_stage.report(conn, storage(), run, overlay_stage.session_of(storage(), run), film_, page))


@app.post('/api/runs/{run_id}/overlays/list', dependencies=[Depends(size_guard)])
def overlays_list(run_id: UUID, body: OverlayList, user=User, conn=DB):
    from . import overlay_stage

    def fn(run, outputs):
        store = storage()
        film_, page, events, keys = overlay_stage.context(store, run, outputs)
        session = overlay_stage.session_of(store, run)
        out = overlay_stage.propose(store, run, session, body.document, film_)
        if out['problems']:
            raise Problem(422, 'OVERLAY_LIST', 'The list was not recorded. ' + ' | '.join(out['problems']), problems=out['problems'])
        return overlay_stage.after(conn, store, run, session, film_, page, events, keys, out['to_draw'])
    return _s2(conn, user, run_id, ('visuals', 'assembly'), body, fn)


@app.post('/api/runs/{run_id}/overlays/decide', dependencies=[Depends(size_guard)])
def overlays_decide(run_id: UUID, body: OverlayDecision, user=User, conn=DB):
    from . import overlay_stage

    def fn(run, outputs):
        store = storage()
        film_, page, events, keys = overlay_stage.context(store, run, outputs)
        session = overlay_stage.session_of(store, run)
        if body.decision == 'approve-all':
            out = {'problems': [], 'to_draw': [], 'approved': overlay_stage.approve_all(store, run, session)}
        else:
            out = overlay_stage.decide(store, run, session, body.overlay or '', body.decision, film_, body.row)
        if out['problems']:
            raise Problem(422, 'OVERLAY_DECISION', out['problems'][0])
        return overlay_stage.after(conn, store, run, session, film_, page, events, keys, out['to_draw'])
    return _s2(conn, user, run_id, ('visuals', 'assembly'), body, fn)


class OverlayAnswer(Write):
    overlay: str | None = None        # O01; none with "approve-rest"
    choice: str                       # approve, remove, approve-rest, place, size, font
    value: str | None = Field(default=None, max_length=100)   # the chosen place, size or font
    quote: str = Field(min_length=1, max_length=2000)


def _overlay_card(conn, store, run, session, film_, page, rep):
    """Overlay review by card (SK, 2 Dec 2026): the next card after the step's report, with what comes after the overlays when none waits."""
    from . import mascot_stage, overlay_stage
    then = mascot_stage.first_line(store, run) or "Then the editor's package (`vw delivery bundle`)."
    return {**overlay_stage.card(session, film_, page, rep['busy'], then), 'open': rep['open']}


@app.get('/api/runs/{run_id}/overlays/next')
def overlays_next(run_id: UUID, user=User, conn=DB):
    """The one waiting overlay the operator decides now, in film order; the chat's `vw overlays next` and a later page read this same card."""
    from . import overlay_stage
    run = core.load_run(conn, user, run_id)
    store = storage()
    session = overlay_stage.session_of(store, run)
    if not session.get('proposed'):
        return Response(overlay_stage.card(session, None, None))   # the start card or the list comes first: no film is read
    film_, page, _events, _keys = overlay_stage.context(store, run, core.current_outputs(conn, run['id']))
    return Response(_overlay_card(conn, store, run, session, film_, page, overlay_stage.report(conn, store, run, session, film_, page)))


@app.post('/api/runs/{run_id}/overlays/answer')
def overlays_answer(run_id: UUID, body: OverlayAnswer, user=User, conn=DB):
    """The operator's answer on a card, and the next card with it."""
    from . import overlay_stage

    def fn(run, outputs):
        store = storage()
        film_, page, events, keys = overlay_stage.context(store, run, outputs)
        session = overlay_stage.session_of(store, run)
        out = overlay_stage.card_answer(store, run, session, body.overlay, body.choice, body.value, film_)
        if out['problems']:
            raise Problem(422, 'OVERLAY_ANSWER', out['problems'][0])
        rep = overlay_stage.after(conn, store, run, session, film_, page, events, keys, out['to_draw'])
        return {'said': out['said'], **_overlay_card(conn, store, run, session, film_, page, rep)}
    return _s2(conn, user, run_id, ('visuals', 'assembly'), body, fn)


@app.get('/api/runs/{run_id}/overlays/fonts')
def overlays_fonts(run_id: UUID, overlay: str | None = None, user=User, conn=DB):
    """The font picture: of one overlay (its own words on its own card), or of the film before any overlay exists."""
    from . import overlay_stage
    run = core.load_run(conn, user, run_id)
    out = overlay_stage.font_picture(storage(), run, overlay_stage.session_of(storage(), run), overlay, _overlay_film(run, core.current_outputs(conn, run['id'])))
    if out.get('problem'):
        raise Problem(422, 'OVERLAY_FONTS', out['problem'])
    return Response(out)


class LanguageStart(Write):
    language: str | None = Field(default=None, max_length=40)   # the run's own language when left out (SK, 1 Dec 2026: a language run has one)
    voice: str | None = Field(default=None, max_length=100)    # 'own' (the film's own voice) or a voice id; none: the started language's voice, else asked
    sample: str | None = Field(default=None, max_length=4000)  # a few sentences in the language: spoken once (paid), to hear the voice and measure its speed
    text: str | None = Field(default=None, max_length=20)      # the on-screen text: 'same' (as in the base film) or 'language' (made in the language)


class LanguageWords(Write):
    language: str | None = Field(default=None, max_length=40)   # the run's own language when left out (SK, 1 Dec 2026: a language run has one)
    lines: dict[str, str]                                      # {line id: its text in the language}
    quote: str | None = Field(default=None, max_length=2000)   # the operator's words, when the lines are their own wording


class LanguageApproval(Write):
    language: str | None = Field(default=None, max_length=40)   # the run's own language when left out (SK, 1 Dec 2026: a language run has one)
    quote: str = Field(min_length=1, max_length=2000)


class LanguageNamed(Write):
    language: str | None = Field(default=None, max_length=40)   # the run's own language when left out (SK, 1 Dec 2026: a language run has one)


def _language_film(conn, user, run_id):
    """Language versions (30 Nov 2026): the run under its lock, the record, the lines of the finished film as it is now and the film's own voice.
    The step is open from the recorded proof film on, also on a closed film; a sample the worker finished is taken into the record.
    SK, 1 Dec 2026: the run is a language run; the film is its source run, which is only read. The record, the jobs and the cost are the language run's."""
    from . import language
    run = core.load_run(conn, user, run_id, lock=True, stage='language')
    store = storage()
    link, source, outputs, base = language.opened(conn, store, run)
    session = language.session_of(store, run)
    before = json.dumps(session, sort_keys=True)
    lines, own = language.film_now(store, source, outputs, session)
    own = {**own, 'base': base, 'link': link, 'outputs': outputs}
    language.refresh(conn, store, run, session)
    for entry in session['languages'].values():
        language.fitted(entry, language.lines_of(entry, lines))
    if json.dumps(session, sort_keys=True) != before:   # a job's result, or a project read for the first time: kept whatever the call then does
        language.save_session(store, run, session)
    return language, run, store, session, lines, own


def _language_view(language, entry, lines, own):
    return language.view(entry, language.lines_of(entry, lines), own['base'])


def _language_said(language, said, own):
    """The language of this run; a call that names another one is refused (another language is another run)."""
    link = own['link']
    if said and language.language_of(said)['code'] != link['language']:
        raise Problem(409, 'LANGUAGE', f"This run is the {link['name']} version of {link['code']}. Another language is another run: `vw convert --source {link['code']} --language {said}`.")
    return link['language']


def _language_entry(language, session, said, own):
    entry = session['languages'].get(_language_said(language, said, own))
    if not entry:
        raise Problem(409, 'LANGUAGE', f"{own['link']['name']} is not started yet: ask the operator the voice, then `vw language start --text same --voice own`.")
    return entry


def _language_write(conn, user, run_id, body, fn):
    """One write of the language step: answered once per request id, the record saved after it."""
    def work():
        language, run, store, session, lines, own = _language_film(conn, user, run_id)
        if run.get('status') == 'closed':   # review set 1 (A-F3): nothing more is spoken or made for a run that was dropped or delivered and closed
            raise Problem(409, 'RUN_CLOSED', 'This run is closed.')
        if any(o['stage'] == 'language' for o in core.current_outputs(conn, run['id'])):   # the film of the run is recorded: a change would leave it and the approved film out of step
            raise Problem(409, 'NOT_ALLOWED', f"The {own['link']['name']} film is recorded as the film of this run. To change it, reopen the step (`vw revise --stage language`), then `vw language status`.")
        out = fn(language, run, session, lines, own)
        language.save_session(store, run, session)
        return 200, out
    st, resp = core.with_receipt(conn, user, body_dict(body), work)
    return Response(resp, status_code=st)


@app.get('/api/runs/{run_id}/languages')
def languages_show(run_id: UUID, user=User, conn=DB):
    """Every language of the film: where it stands and its next step."""
    language, run, store, session, lines, own = _language_film(conn, user, run_id)
    return Response({'languages': [_language_view(language, e, lines, own) for e in session['languages'].values()], 'own_voice': own.get('name'), 'sample_english': language.sample_lines(lines)})


@app.get('/api/runs/{run_id}/languages/{said}/list')
def languages_list(run_id: UUID, said: str, user=User, conn=DB):
    """The list to translate: one line per item, in parts."""
    language, run, store, session, lines, own = _language_film(conn, user, run_id)
    entry = _language_entry(language, session, said, own)
    lines = language.lines_of(entry, lines)
    language.need_speed(entry, lines)
    return Response({**language.view(entry, lines, own['base']), 'parts': language.listing(entry, lines)})


@app.post('/api/runs/{run_id}/languages/start')
def languages_start(run_id: UUID, body: LanguageStart, user=User, conn=DB):
    def fn(language, run, session, lines, own):
        provider = elevenlabs.ElevenLabs()
        entry = language.start(session, lines, own, _language_said(language, body.language, own), body.voice, provider, lambda v: voices.ensure_on_account(conn, provider, v)[0], user, body.text)
        if body.sample:
            language.queue_sample(conn, run, entry, language.sample_request(entry, body.sample, own['source_script'], own.get('dictionaries')))
        return {**_language_view(language, entry, lines, own), 'sample_english': language.sample_lines(lines)}
    return _language_write(conn, user, run_id, body, fn)


@app.post('/api/runs/{run_id}/languages/words', dependencies=[Depends(size_guard)])
def languages_words(run_id: UUID, body: LanguageWords, user=User, conn=DB):
    def fn(language, run, session, lines, own):
        entry = _language_entry(language, session, body.language, own)
        refused = language.put_words(entry, language.lines_of(entry, lines), body.lines, body.quote, user)['refused']   # the lines that were not taken, named with what stands
        out = _language_view(language, entry, lines, own)
        return {**out, 'refused': refused, 'problems': refused + out['problems']}
    return _language_write(conn, user, run_id, body, fn)


@app.post('/api/runs/{run_id}/languages/approve')
def languages_approve(run_id: UUID, body: LanguageApproval, user=User, conn=DB):
    def fn(language, run, session, lines, own):   # the operator's yes: to the words (approval 1), or, once the language film is ready, to the film (approval 2)
        entry = _language_entry(language, session, body.language, own)
        mine = language.lines_of(entry, lines)
        if language.film_waits(entry, mine, own['base']):
            language.approve_film(entry, body.quote, user)
        elif not language.film_done(entry, mine, own['base']):
            language.approve(entry, mine, body.quote, user)
        if language.film_done(entry, mine, own['base']) and not any(o['stage'] == 'language' for o in core.current_outputs(conn, run['id'])):
            language.record(conn, storage(), user, run, entry, mine, own['outputs'], own['base'])   # approval 2 just given, or the stage reopened with the film unchanged
        return _language_view(language, entry, lines, own)
    return _language_write(conn, user, run_id, body, fn)


@app.post('/api/runs/{run_id}/languages/make')
def languages_make(run_id: UUID, body: LanguageNamed, user=User, conn=DB):
    """The next thing the server makes for an approved language: the narration (paid), then the language film."""
    def fn(language, run, session, lines, own):
        entry = _language_entry(language, session, body.language, own)
        language.make(conn, storage(), run, entry, language.lines_of(entry, lines), own, own['base'])
        return _language_view(language, entry, lines, own)
    return _language_write(conn, user, run_id, body, fn)


@app.post('/api/runs/{run_id}/languages/accept')
def languages_accept(run_id: UUID, body: LanguageApproval, user=User, conn=DB):
    """The operator's word that the sentences that start late stay as they are."""
    def fn(language, run, session, lines, own):
        entry = language.accept(_language_entry(language, session, body.language, own), body.quote, user)
        return _language_view(language, entry, lines, own)
    return _language_write(conn, user, run_id, body, fn)


@app.post('/api/runs/{run_id}/delivery/bundle', status_code=201)
def delivery_bundle(run_id: UUID, body: Write, user=User, conn=DB):
    return _s2(conn, user, run_id, ('assembly', 'delivery'), body, lambda run, outputs: deliv.bundle(conn, storage(), user, run, outputs), 201)   # design/115 H1: the early package at the assembly step


@app.post('/api/runs/{run_id}/delivery/resolve/reserve')
def delivery_reserve(run_id: UUID, body: ReserveBody, user=User, conn=DB):
    return _s2(conn, user, run_id, ('assembly', 'delivery'), body, lambda run, outputs: deliv.resolve_reserve(storage(), user, run, body.machine, body.authorization))   # handover H5: as soon as the package exists


@app.post('/api/runs/{run_id}/delivery/resolve/mark')
def delivery_mark(run_id: UUID, body: MarkBody, user=User, conn=DB):
    return _s2(conn, user, run_id, ('assembly', 'delivery'), body, lambda run, outputs: deliv.resolve_mark(storage(), user, run, body.state, body.machine, body.report, body.note))


@app.post('/api/runs/{run_id}/delivery/final', status_code=201)
def delivery_final(run_id: UUID, body: Quote, user=User, conn=DB):
    return _s2(conn, user, run_id, 'delivery', body, lambda run, outputs: deliv.final(conn, storage(), user, run, outputs, body.quote), 201)


@app.get('/health')
def health():
    import shutil
    return {'ok': True, 'disk_free_gb': round(shutil.disk_usage('/').free / 1e9, 1)}   # row 650: a low disk is seen before an operator hits it


@app.get('/api/procedures/{version}/{stage}')
def procedure(version: str, stage: str, run: UUID | None = None, user=User, conn=DB):
    """Procedure text for the executor only: it is never written to disk by the plugin and never shown in the UI. With `run` (the tool always
    sends it), the text is the one that run reads: a film with no camera footage is never given a step about clips (SK, 23 Nov 2026)."""
    if user['kind'] != 'executor':
        raise Problem(403, 'EXECUTOR_ONLY', 'Procedures are available to the operator tool only.')
    stages = core.stage_table(version)
    if stages is None:
        raise Problem(404, 'VERSION_UNKNOWN', f'Procedure version {version!r} is not published.')
    loaded = core.load_run(conn, user, run) if run else None
    st = core._stage(stages, stage, core.footage_of(loaded) if loaded else 'own', current=(lambda: core.next_for(conn, loaded).get('stage')) if loaded else None)
    return Response({k: st.get(k) for k in core.PROCEDURE_KEYS})


@app.get('/api/meta')
def meta():
    from . import keys
    return Response({'server_version': settings().SERVER_VERSION, 'plugin_min_version': settings().PLUGIN_MIN_VERSION, 'app_origin': settings().APP_ORIGIN,
                     'keys': {'pools': keys.sizes(), 'cooling': {'openai': keys.cooling('openai'), 'gemini': keys.cooling('gemini')}},   # design/114 P4: sizes and indexes, never keys
                     'chromium': __import__('app.drawn', fromlist=['available']).available(),   # design/117 §5: can this host render drawn shots
                     'hyperframes': settings().MOTION_VERSION if __import__('app.motion', fromlist=['available']).available() else None})   # design/130: the pinned CLI, when installed


# ---------- connect flow ----------

@app.post('/api/connect', status_code=201)
def connect_begin(body: ConnectBegin, conn=DB):
    return Response(connect.begin(conn, body.request_id, body.token_hash), status_code=201)


@app.get('/api/connect/{connection_id}')
def connect_status(connection_id: UUID, conn=DB):
    return Response(connect.status(conn, connection_id))


@app.post('/api/connect/{connection_id}/approve')
def connect_approve(connection_id: UUID, body: ConnectApprove, user=User, conn=DB):
    return Response(connect.approve(conn, user, connection_id, body.code))


@app.post('/api/runs/{run_id}/claim')
def post_claim(run_id: UUID, body: Claim, user=User, conn=DB):
    run = core.load_run(conn, user, run_id, lock=True)
    status, resp = core.with_receipt(conn, user, body_dict(body), lambda: (200, dict(core.claim(conn, user, run, body.machine))))
    return Response(resp, status_code=status)
