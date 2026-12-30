"""The new way of making an AI video shot (integration steps B to D, SK 12 Nov 2026): a Blender guide built from a scene description, a GPT image
still made from the guide's first frame, the overlay, the operator's go-ahead, and a Gemini Omni edit of the guide.

Every step is a server function that the page and the chat tool both call. Everything of a shot lives under session['guides'][shot_id]; nothing here
touches the older pictures of a film. Paid steps check the film's cap first; the take is one creation per attempt and the same request is never sent twice.
"""
import hashlib
import re
import uuid
from datetime import datetime, timedelta, timezone

from psycopg.types.json import Jsonb

from . import draw3d, film, generations, guide_drawing, guide_spec as G, video_generators
from . import visuals_stage as VS
from .config import settings
from .errors import Problem
from .planning.digest import digest
from .visual_contract import need, route_of, video_move
from .visual_workers import WAIT_HOURS

MAKING_HOURS = WAIT_HOURS + 1   # row 642: how long a still counts as being made: the longest a picture waits at the provider, plus one hour

HOW = 'guide'   # the kind of attempt in the record of generations

STILL_OPEN = ('The FIRST image is a rough 3D layout made of plain coloured boxes. Make ONE real photograph with EXACTLY the camera angle, lens, framing, positions, '
              'sizes and light and shadow directions of the first image. Never show the boxes; replace every box with the real thing described. The small black '
              'squares on box people mark the face and chest, and the purple squares the back, so they show which way each person faces. '
              'Every piece of the place stays exactly where its box is, at the same size.')
TAKE_OPEN = ('Edit the video. It is a rough 3D blocking render made of plain coloured boxes. Turn it into real footage of the place, people and light in the image, '
             'in its exact look. The image is exactly the first frame. Keep every movement, path, position and timing of the video exactly, and keep the camera exactly '
             'as in the video (held still on a tripod: no shake, no drift). One continuous shot: no cuts, no zoom, real-time speed, no slow motion. The small black squares on box '
             'people mark their face and chest, and the purple squares their back, so they show which way each person faces. Never show the boxes; no 3D-render look, no captions, no subtitles.')
# The camera leeway (SK, 2 Dec 2026): a shot with no people whose camera move the operator asked for is made from its still and its words alone;
# the layout video is not sent (trial 1 of that day: with it the camera did not move; trial 2: without it the camera moved as asked). The words are
# the form of trial 2 (video_providers.motion_text's): the frame tag first, the writer's words, the camera line, one unbroken shot, the length last.
MOVE_OPEN = '[# Sources <FIRST_FRAME>@Image1]'
MOVE_LINES = ('Natural, unhurried motion; no sudden, exaggerated or floating movement.', 'Camera: {move}; steady, no shake; every fixed thing in the scene (structures, furniture, objects) holds its exact shape.',   # 30 Dec 2026 (row 666, D12); before: "nothing else about the frame changes"
              'No person and no animal enters the picture.', 'Light stays exactly as in the image.', 'In a single unbroken scene, one continuous shot, no scene cuts, no jump cuts. No dialogue. No music. No captions or overlay text.',
              'Use Image1 as the starting frame.', '{seconds}s')
MOVE_NEW, MOVE_WAS = 'every fixed thing in the scene (structures, furniture, objects) holds its exact shape.', 'nothing else about the frame changes.'   # the take sentence's ending now and before 0.158.0 (shoot: the same request)
# layout B (SK, 20 Nov 2026): said only when the shot's video was rendered flat (its render records the look); the first frame and the still keep EEVEE's light
FLAT_LINE = ('The video is drawn in flat colours with thin black outlines only to mark the layout; the footage shows neither: '
             'its light, shadows and surfaces are those of the image.')
LIGHT_LINE = 'Light stays exactly as in the image.'
SILENCE_LINE = 'No dialogue. No extra sound effects.'
REPAIR_OPEN = 'Change ONLY the transparent (masked) area: {words} Everything else stays exactly as it is: every person, face, object, position and the light.'
MAX_ROUNDS = 3   # release 2, the critic's point 2: a layout is rebuilt and checked this many times in a row with no word of the operator; then the shot is held (as a drawn graphic after round 3)
TOO_MANY = ("{n} input pictures; GPT image takes at most {max}, the guide's frame and the shot's two drawings included. "
            'Leave out the pictures the shot needs least and ask for the still again (`vw guide still`).')   # release 1, D4: the limit, and the next step
# design/200, Area B: said to GPT image with the shot's drawings (SK, 14 Nov 2026): it copies a reference faithfully, so it is told what not to copy
DIAGRAM_WORDS = ('The drawings are diagrams. Use them only for which way each person faces, which arm works, what each thing is and how it is built. Do not copy how they look: their clean edges, '
                 'even tones and perfect regularity are artificial. Make every surface, every person and the ground as they are in real life, with natural variation, wear and dust.')


def diagram_words(wear=None):
    """design/233 (SK, 28 Dec 2026), C1: wear and dust are asked for where the place is worn. `wear` is None on a film with no scene dressing
    recorded (the sentence as it always was), True for a place the record marks as worn, False for every other place of such a film."""
    return DIAGRAM_WORDS if wear is not False else DIAGRAM_WORDS.replace('with natural variation, wear and dust.', 'with natural variation.')


RIGHT_HAND_WORDS = ('Right-handed staging: each person works with the right hand, which is on the camera\'s side of the body and fully visible. What that hand uses is in front of the body, '
                    'within easy reach with the elbow bent. No arm reaches backward, across the body or behind the shoulders; the body, the head and the working hand point the same way. '
                    'The left hand does nothing: it rests.')
TWO_HANDS_WORDS = RIGHT_HAND_WORDS.replace('The left hand does nothing: it rests.',
                                           'The right hand leads and the left hand supports the same thing; neither arm crosses the body.')


def hand_words(spec):
    """SK, 18 Dec 2026 (fix 11): the hand staging sentence for `request_still`, or '' when no hand works in the layout."""
    if not any(p.get('hands') for p in (spec or {}).get('people') or []):
        return ''
    return TWO_HANDS_WORDS if G.has_two_hands(spec) else RIGHT_HAND_WORDS
LOOK_WORDS = ('Image {n} is a look reference. Keep its look in your picture: its real surface textures, its light, its true colours and the way it reads as an ordinary photograph. '
              'Take nothing else from it: not the positions, not the arrangement, not the state of any thing, not the people. Where it differs from Image 1 or from the facts, Image 1 and the facts win.')
# A1 (SK, 25 Nov 2026: "checker decides"): the operator's Yes on each layout drawing before its still is retired; the check's pass is the approval.
# A layout the operator corrected under the older way (its drawing `rejected`) still changes first (`rebuild`).
DRAWING_RETIRED = ("The operator's approval of a layout drawing is retired (25 Nov 2026): the checker decides. "
                   "A fault in the layout is said on the still's card.")
CORRECTED = 'The operator corrected the layout of {shot} ({words}): change the scene and send it again (`vw guide scene --shot {shot} --file …`).'

# what a take prompt never carries (the 48 failed methods; the single-run ones are precautions): (pattern, what to say)
NEVER = [
    (re.compile(r'\b(tripod|dolly|gimbal|crane|steadicam|camera rig)\b', re.I), 'camera gear words are drawn into the picture ("{0}"); the camera phrase is the fixed opening\'s'),
    (re.compile(r'\b(calm|serene|peaceful|misty|dreamy)\b', re.I), 'mood words pull people off their boxes ("{0}"); say what is seen, plainly'),
    (re.compile(r'(?:^|[.!?]\s+)(Do not|Don\'t|Keep|KEEP EXACTLY|Preserve)\b'), 'lock sentences slow the action ("{0} …"); say what happens, not what must not'),
    (re.compile(r'\b(end frame|last frame image|final frame image|Image ?2)\b', re.I), 'an end picture overrides the guide ("{0}"); only the guide and the still are sent'),
    (re.compile(r'\b(VERY FAST|FASTER|QUICKLY|HURRY|RUSH(?:ES|ING)?)\b'), 'push words about speed bring copies of people ("{0}"); the pace is the guide\'s, with plain pace words'),
    (re.compile(r'\b(light(?:ing)? (?:comes|falls|from)|sun(?:light)? from|relight|golden hour)\b', re.I), 'the light is fixed in the still ("{0}"); the take says only "' + LIGHT_LINE + '"'),
]


# release 1 (SK, 20 Nov 2026): a layout is checked by a fresh checker (design/35 row 281). A1: its pass is what the still waits for; nobody else is asked.
NOT_CHECKED = ('The layout of {shot} is not checked yet: a fresh `vw-guide-check` helper passes its check frames first (`vw guide status --shot {shot}`); '
               'the still is ordered after that.')


def now():
    return datetime.now(timezone.utc).isoformat()


def accepted(g):
    """Release 2, the critic's point 2: the operator took this scene's layout as it is, against its check (the held card's first answer)."""
    return bool(g.get('sha256')) and (g.get('accepted') or {}).get('sha256') == g.get('sha256')


def checked(g):
    """The fresh checker passed the check frames of this scene (its verdicts are this scene's: a new scene starts with none). Then, and only
    then, the guide is rendered (`verdict`) and the still can be ordered (A1: the operator is not asked about the layout). A layout the operator
    took as it is, against its check, counts as checked."""
    v = g.get('verdicts') or []
    return (bool(v) and bool(v[-1].get('pass'))) or accepted(g)


def rebuild(g):
    """The scene must change before anything else of the shot: its check failed, or the operator corrected its layout drawing (the older way,
    until 25 Nov 2026: a correction recorded then still holds)."""
    v, d = g.get('verdicts') or [], g.get('drawing') or {}
    return bool(v and not v[-1].get('pass') and not accepted(g)) or (d.get('status') == 'rejected' and d.get('sha256') == g.get('sha256'))


# Ticket 133 (VW-47, SK 28 Dec 2026): an approved start picture is kept when the first frame of a new scene is the same picture, pixel for
# pixel, as the frame the picture was made from. (Until then: a picture counted only for the exact scene it was made from, so a change of
# the times alone needed a new paid picture and a new approval.) The file's hash cannot be used: two renders of one frame differ in bytes.
KEPT_ORDER = ('The approved picture of {shot} is kept: the first frame of the new layout is the same picture. Nothing to order. '
              'To change the picture, order a repair of it.')
KEPT_LINE = ('The layout of {shot} changed, but its first frame is the same picture. Your approved picture is kept. '
             'No new picture is made and you are not asked again.')
KEPT_MAYBE = (' This shot has an approved picture from an earlier layout: the server keeps it when the new first frame is the same picture '
              '(`vw guide status --shot {shot}` says so once the first frame is made); order no still before that.')


def pixels(data):
    """The fingerprint of a picture's pixels and size, whatever the file's other bytes; None when it cannot be read (then nothing matches it)."""
    try:
        from io import BytesIO
        from PIL import Image
        im = Image.open(BytesIO(data)).convert('RGB')
        return hashlib.sha256(repr(im.size).encode() + im.tobytes()).hexdigest()
    except Exception:
        return None


def current(g, s):
    """This still counts for the scene as it is: it was made from it, or (ticket 133) the scene passed its check and its first frame is, pixel
    for pixel, the frame the still was made from. No fingerprint on either side is never a match."""
    if s.get('guide_sha256') == g.get('sha256'):
        return True
    px = s.get('frame1_pixels')
    return bool(px) and px == (g.get('render') or {}).get('frame1_pixels') and checked(g) and not rebuild(g)


def approved_still(g):
    """The approved start picture that counts for this scene, or None: the one answer for the card, the take, the page, the count line and a
    correction's face picture."""
    return next((s for s in g.get('stills') or [] if s.get('status') == 'approved' and current(g, s)), None)


def carried_still(g):
    """The approved picture of an earlier scene that counts for this one (ticket 133), or None."""
    s = approved_still(g)
    return s if s and s.get('guide_sha256') != g.get('sha256') else None


def keep_video(conn, store, run, shot_id, g):
    """Ticket 133: the video of a layout the server uses after three failed checks is queued when its picture is ordered (S6). With a kept
    picture nobody orders one, so it is queued here, once. Returns what was queued."""
    r = g.get('render') or {}
    return _render(conn, store, run, shot_id, g) if carried_still(g) and not r.get('job_id') and r.get('status') != 'ready' else []


def held(g):
    """Release 2, the critic's point 2: the third check in a row failed with no word of the operator between (`rounds_from`: the round at their
    last word): nothing more is built for the shot; one card asks the operator (`chat_flow._layout_items`, `held_answer`)."""
    v = g.get('verdicts') or []
    return bool(v) and not v[-1].get('pass') and not accepted(g) and int(v[-1].get('round') or 0) - int(g.get('rounds_from') or 0) >= MAX_ROUNDS


def finding(g, n=2):
    """What the checker found on this scene, in a sentence: its failed looks, each with where it is; the first `n`, then how many more."""
    bad = [x for x in ((g.get('verdicts') or [{}])[-1].get('looks') or []) if not x.get('pass')]
    said = [str(x.get('look')) + (f" ({x['where']})" if x.get('where') else '') for x in bad[:n]]
    return '; '.join(said) + (f' (and {len(bad) - n} more)' if len(bad) > n else '')


# Lighter checks, T2 (SK, 29 Dec 2026): "not seen" (`VS.NOT_SEEN`, the motion fact check's value) is a third answer to a look: the three check
# frames do not show it. It is not a fail and causes no rebuild; it carries its reason in `where`. D12, D9: a verdict with more than half of its
# looks not seen is refused once, and the second for the same scene is a failed round (the frames are fixed: without a stop it would repeat
# without end). Older way: such a look was answered as a fail ("not visible in the check frames"), and the server took only true or false.
NOT_ENOUGH = 'the check frames do not show enough to judge'
LOOK_SHAPE = ('A verdict lists every look with "look" and "pass": [{"look": "…", "pass": true, "where": "…"}]. '
              '"pass" is true, false or exactly "not seen" (the check frames do not show it; say why in "where").')
UNSEEN_WHERE = 'The look "{look}" is answered "not seen" with no reason: say in its "where", in a few words, why the check frames do not show it.'
UNSEEN_MOST = ('{n} of the {of} looks are answered "not seen": that is too many to judge the layout. Nothing was recorded. '
               'Look again at the three check frames and answer each look yes or no (true or false).')
PASS_RULE = 'The verdict passes when no look fails ("not seen" is not a fail); a failed look names what to change.'


def unseen(v):
    """T2.5: the looks of a verdict answered "not seen", each with its reason: what the page line and the chat answer show."""
    return [str(x.get('look')) + (f" ({x['where']})" if x.get('where') else '') for x in (v or {}).get('looks') or [] if x.get('pass') == VS.NOT_SEEN]


def unseen_line(v):
    return ' Not seen in the check frames: ' + '; '.join(unseen(v)) + '.' if unseen(v) else ''


HELD = ('The layout of {shot} failed its check {n} times in a row: the shot is held and the operator is asked in the chat (`vw visuals next`). '
        'Send no new scene of it until they answer.')
HELD_NOT = 'This layout does not wait for this answer any more (`vw visuals next`).'
# S7 (27 Dec 2026): every failed look in one edit, checked without a send, then sent once. (Until then: "Change the scene (one thing at a time)
# and upload it again", and each try was a send: a median of three layouts between two checks on VW-42, VW-45 and VW-46.)
CHANGE_NEXT = ('Change the scene: fix every failed look in one edit, check it with `vw guide scene --check` until nothing is refused, '
               'then send it once: `vw guide scene`.')
JUDGED = 'This scene of {shot} is already judged (round {round}: {how}): a scene gets one verdict. {then}'


GOES_ON = 'the third failed check in a row: the layout goes on as it is, by the server (the operator never approves a layout)'
HELD_RETIRED = ('The card of a layout that failed its check three times is retired (SK, 27 Nov 2026): the operator never approves a layout. '
                'The layout goes on as it is and the still is ordered. Run `vw visuals next`.')


def go_on(conn, store, run, session, shot_id, g):
    """Release 1 of 27 Nov 2026, phase 4 part A (SK: "the operator never approves a Blender layout, in this step or any other"): after the third
    failed check in a row the server takes the layout as it is, by itself: what the held card's "Use this layout as it is" did. Recorded as the
    server's decision with the checker's finding, in the shot's record and the run's log. The session is changed, not saved.
    Retired: the held-layout card and its three answers (`held_answer`, kept for a layout held before this release)."""
    from . import runlog
    rnd, found = int(g['verdicts'][-1].get('round') or 0), finding(g, 99)
    who = {'quote': GOES_ON, 'by': 'server', 'by_name': 'server', 'at': now()}
    d = _ensure_drawing(store, run, session, g, VS.load_json(store, g['key']))
    g['accepted'] = {'sha256': g['sha256'], 'round': rnd, 'finding': found, **who}
    d.update(status='approved', verdict={'approved': True, 'against_check': True, 'notes': '', **who})
    _render(conn, store, run, shot_id, g, video=False)   # S6: six of eight such layouts of VW-46 were replaced within ten minutes; the video waits for the picture's order
    keep_video(conn, store, run, shot_id, g)   # ticket 133: unless its approved picture is kept (a first frame used again from storage is known here)
    generations.add(conn, run['id'], shot_id, HOW, {'kind': 'held layout: use (the server)', 'round': rnd, 'sha256': g['sha256'], 'finding': found, 'by': 'server', 'by_name': 'server'})
    runlog.write(conn, {'run_id': run['id'], 'stage': 'visuals', 'kind': 'decision', 'about': f'shot {shot_id}', 'rule': 'release 1 of 27 Nov 2026, phase 4 part A',
                        'entry': f'the layout failed its check {MAX_ROUNDS} times in a row and goes on as it is, against its check: {found}'[:3800],
                        'by_kind': 'server', 'by_name': '', 'quote': '', 'request_id': None})


def held_answer(conn, store, user, run, outputs, shot_id, sha256, choice, quote, notes=''):
    """The operator's answer on a held layout (one flow: the chat's card calls this). `use`: the layout goes on as it is, against its check: it
    counts as checked and approved and its guide is rendered. `again`: three more rounds. `change`: their words on what the shot becomes; the
    next-step line (`takes.held_due`) says what the assistant does with them."""
    VS.need_free(conn, store, run, [shot_id])   # the critic's point 1 on release 3: an open defect on this shot, or on the drawing it continues from, holds it on every path
    session = VS.session_of(store, run, outputs)
    g = entry_of(session, shot_id)
    need(g['sha256'] == sha256 and held(g), HELD_NOT)
    need(choice in ('use', 'again', 'change'), 'A held layout is answered with use, again or change.')
    quote, notes = str(quote or '').strip(), str(notes or '').strip()
    need(quote, "An answer carries the operator's own words.")
    need(choice != 'change' or notes, 'Ask the operator what the shot becomes, in their words.')
    rnd, who = int(g['verdicts'][-1].get('round') or 0), {'quote': quote[:500], 'by': user['id'], 'by_name': user.get('name') or '', 'at': now()}
    if choice == 'use':
        d = _ensure_drawing(store, run, session, g, VS.load_json(store, g['key']))
        g['accepted'] = {'sha256': g['sha256'], 'round': rnd, **who}
        d.update(status='approved', verdict={'approved': True, 'against_check': True, 'notes': '', **who})
        _render(conn, store, run, shot_id, g)
        nxt = f'The layout goes on as it is, against its check. {RENDER_NEXT.format(shot=shot_id)}'
    else:
        g['rounds_from'] = rnd   # their word: the count of rounds in a row starts again
        if choice == 'change':
            g['change'] = {'words': notes[:2000], 'round': rnd, **who}
        nxt = ('Three more rounds are allowed: change the scene and send it again (`vw guide scene`).' if choice == 'again'
               else 'Do what the operator said (the next-step line of `vw visuals next` says it).')
    VS.save_session(store, run, session)
    generations.add(conn, run['id'], shot_id, HOW, {'kind': 'held layout: ' + choice, 'round': rnd, 'sha256': sha256, 'quote': who['quote'], 'notes': notes[:2000], 'by': user['id'], 'by_name': user.get('name') or ''})
    return {'shot_id': shot_id, 'answer': choice, 'next': nxt}


def entry_of(session, shot_id):
    g = (session.get('guides') or {}).get(shot_id)
    need(g, f'{shot_id} has no guide yet: `vw guide scene --shot {shot_id} --file work/guide/{shot_id}/scene.json`.')
    return g


def _queue(conn, run, shot_id, provider, request):
    row = conn.execute("insert into vw2_jobs(run_id, stage, unit, provider, request, request_id) values (%s,'visuals',%s,%s,%s, gen_random_uuid()) returning id",
                       (run['id'], shot_id, provider, Jsonb(request))).fetchone()
    return str(row['id'])


# Release 4 (SK, 20 Nov 2026): the first frame of a layout first, its video behind it. The still needs only frame 1; the video is needed only for
# the take. Both are kept on g['render']: `frame1_key` (the still can be ordered) and `status` 'ready' with `guide_key` (the take can be sent).
# A record of the older code (one job for both) has both and reads as before. (Until then: one job, and the still waited for the video; design/35 row 302.)
FRAME_S = 4   # seconds of rendering one frame of the video on the server (design/181); only for the "about N minutes" of a sentence
RENDER_NEXT = ('The first frame of the layout is being made (free, under a minute); then the still: `vw guide still --shot {shot} --file …`. '
               'The layout video renders behind it (free, several minutes) and is needed only for the take.')
HELD_NEXT = ('The first frame of the layout is being made (free, under a minute); then the still: `vw guide still --shot {shot} --file …`. '
             'The layout video is rendered when its start picture is ordered (free, several minutes) and is needed only for the take.')   # S6
RETRY = 'send the same scene again to render it again (`vw guide scene --shot {shot} --file work/guide/{shot}/scene.json`)'


def _render(conn, store, run, shot_id, g, video=True):
    """What a checked scene still lacks is queued: its first frame (a quick job) and then its video (the render lane); a file of this same scene
    still in storage is used again (a scene sent again after another). A job that failed is queued again. Returns what was queued, in words.
    `video` False (stage 1 of the layout speed work, 27 Dec 2026, S6): the first frame alone, for a layout the server uses after three failed
    checks; its video is queued when its start picture is ordered (`request_still`)."""
    r, req, out = g.setdefault('render', {}), {'shot_id': shot_id, 'sha256': g['sha256'], 'spec_key': g['key'], 'seconds': g['seconds']}, []
    for key, sha, name in (('frame1_key', 'frame1_sha256', 'frame1.png'), ('guide_key', 'sha256', 'guide.mp4')):
        k = VS.key(run, f"guides/{g['sha256']}/{name}")
        if not r.get(key) and store.exists(k):
            data = store.get(k)
            r.update({key: k, sha: hashlib.sha256(data).hexdigest(), 'reused': True}, **({'status': 'ready', 'bytes': len(data)} if key == 'guide_key' else {}),
                     **({'frame1_pixels': pixels(data)} if key == 'frame1_key' and pixels(data) else {}))   # ticket 133
    if not r.get('frame1_key') and (not r.get('frame1_job_id') or r.get('frame1_error')):
        r.pop('frame1_error', None)
        r['frame1_job_id'] = _queue(conn, run, shot_id, 'guide', {'kind': 'guide-frame1', **req})
        out.append('first frame')
    if video and r.get('status') != 'ready' and (not r.get('job_id') or r.get('status') == 'failed'):
        r.pop('error', None)
        r.update(job_id=_queue(conn, run, shot_id, 'guide', {'kind': 'guide-render', **req, 'split': True}), status='queued')   # `split`: its first frame is another job
        out.append('layout video')
    return out


def render_line(shot_id, g):
    """Where the shot's first frame and its video stand, in one sentence for the status, the refused take and the next-step line; '' when both are ready."""
    r, retry = g.get('render') or {}, RETRY.format(shot=shot_id)
    if r.get('status') == 'ready':
        return ''
    if r.get('status') == 'failed':
        return f"The layout video of {shot_id} failed ({r.get('error')}): {retry}."
    if not r.get('job_id'):   # S6: a layout the server uses after three failed checks: no video is asked until its picture is
        return (f'The layout video of {shot_id} is rendered when its start picture is ordered (needed only for the take).' if r.get('frame1_key') else
                f"The first frame of {shot_id} failed ({r['frame1_error']}): no still can be ordered yet; to make it again, {retry}." if r.get('frame1_error') else
                f'The first frame of {shot_id} is being made (free, under a minute of rendering); the still can be ordered when it is ready.')
    if r.get('frame1_key'):
        return (f'The layout video of {shot_id} is still being rendered (needed only for the take; about {max(1, round(g["seconds"] * G.FPS * FRAME_S / 60))} minutes of rendering, '
                'one video at a time).')
    if r.get('frame1_error'):
        return (f"The first frame of {shot_id} failed ({r['frame1_error']}): no still can be ordered yet. It is made again with the layout video, which is rendering; "
                f'to make it at once, {retry}.')
    return f'The first frame of {shot_id} is being made (free, under a minute of rendering); the still can be ordered when it is ready.'


def _slot_seconds(session, shot):
    return (shot['end_frame'] - shot['start_frame']) / float(session['source']['fps'])


def _people_of(plan, shot):
    kinds = {e['id']: e.get('kind') for e in plan.get('elements') or []}
    return [i for i in shot.get('element_ids') or [] if kinds.get(i) == 'person']


# ---------- step B: the scene, the checks before spend, the check frames ----------

TOO_LONG_PROMPT = ("The still's request would be {n:,} characters; OpenAI takes at most {max:,}. The parts: {parts}, the server's fixed lines {rest:,}. "
                   'Nothing was ordered or paid. Shorten the largest part (your words in the still\'s file, or the scene: fewer, larger background pieces) '
                   'and send it again (`vw guide still --shot {shot} --file …`).')   # hotfix 21 Nov 2026


def _things(store, session):
    """The approved drawing sets of the film's things: {element id: its drawing set}."""
    return {eid: VS.load_json(store, r['key']) for eid, r in (session.get('drawings') or {}).items() if r.get('status') == 'approved'}


def _drawable(store, session, spec):
    """The shot's drawing as a description, in memory, refused when it cannot be drawn: (description, notes). Nothing is stored (`check_scene`)."""
    d, notes = guide_drawing.description(spec, _things(store, session))
    wrong = draw3d.problems(d)
    need(not wrong, 'The shot cannot be drawn: ' + ' '.join(wrong[:4]))
    return d, notes


def _draw(store, run, session, spec, sha):
    """design/200: the shot's drawing, from the scene's own numbers: through the camera and from above, both sheets of each stored. Free. It goes
    with the still's request; its record keeps `status` 'proposed' (A1: nobody approves it any more)."""
    import hashlib
    from . import drawings
    d, notes = _drawable(store, session, spec)
    views = []
    for s in draw3d.render(d):
        row = {'id': s['view'], 'name': s['name'], 'kind': s['kind'], 'width': s['width'], 'height': s['height']}
        for which, ops in (('labelled', s['labelled_ops']), ('plain', s['plain_ops'])):
            data = drawings.png(ops)
            k = VS.key(run, f"guides/{sha}/drawing-{s['view']}{'-plain' if which == 'plain' else ''}.png")
            store.put(k, data, 'image/png')
            row[f'{which}_key'], row[f'{which}_sha256'] = k, hashlib.sha256(data).hexdigest()
        views.append(row)
    return {'status': 'proposed', 'sha256': sha, 'views': views, 'how': draw3d.how_to_read(d, [v['id'] for v in views], first=2),
            'changes': [str(c).strip() for c in spec.get('changed_from_plan') or []], 'notes': notes, 'at': now()}


def _ensure_drawing(store, run, session, g, spec):
    """A guide made before design/200 has no drawing: it is made now (free)."""
    if (g.get('drawing') or {}).get('sha256') != g['sha256']:
        g['drawing'] = _draw(store, run, session, spec, g['sha256'])
        VS.save_session(store, run, session)
    return g['drawing']


def drawing_verdict(*args, **kw):
    """The operator's Yes or correction on a shot's layout drawing (design/200 Area B; release 1): retired, refused by name. The route stays for
    an older tool (`vw guide drawing-approve`, `drawing-reject`)."""
    need(False, DRAWING_RETIRED)


def layout_lines(g):
    """A1: what the retired layout card showed of the layout, now on the still's card: what the scene changed from the plan, and the drawing's
    notes. [] when it has neither, or when the drawing is of another scene."""
    d = g.get('drawing') or {}
    if d.get('sha256') != g.get('sha256'):
        return []
    return ((['Changed from the plan to make the shot possible:'] + [f'- {c}' for c in d['changes']]) if d.get('changes') else []) \
        + ((['Notes:'] + [f'- {c}' for c in d['notes']]) if d.get('notes') else [])


def _drawn_facts(session, parents):
    """The facts of every drawn thing among a still's parent pictures, one plain line each, under the thing's name."""
    from . import drawings
    out, seen = [], set()
    for p in parents or []:
        eid = ((session.get('references') or {}).get(p.get('id')) or {}).get('element_id')
        if eid and eid not in seen:
            seen.add(eid)
            name = ((session.get('drawings') or {}).get(eid) or {}).get('name') or eid
            out += [f'{name}: {f}' for f in drawings.must_be_true(session, eid)]
    return out


def carried(old):
    """design/222 (the critic's S5): what a new scene keeps of the shot's entry besides its approved stills and its takes: the operator's word for
    one more take given on the page ("Make another"), while it is not used."""
    return {'again': old['again']} if old.get('again') and not old['again'].get('sent') else {}


def _checked(conn, store, run, outputs, shot_id, spec, overrides, every=False):
    """Every check of a scene that needs no Blender and writes nothing, for the send (`set_scene`) and the check (`check_scene`):
    (session, the scene as it is stored, its check rows, the overrides, its hash, the shot's entry before it). `every`: a refusal lists every
    shape error and every refused check (the send names six and five, as before)."""
    VS.need_free(conn, store, run, [shot_id])   # the critic's point 1 on release 3: an open defect on this shot, or on the drawing it continues from, holds it on every path
    session = VS.session_of(store, run, outputs)
    plan, gap, scene, shot = VS.guarded(lambda: VS.locate(store, session, shot_id))
    need(route_of(shot) == 'video', f'{shot_id} is not an AI video shot; a guide is made only for AI video shots.')
    upright = VS.vertical_video(run, {'gaps': [{'scenes': [{'shots': [shot]}]}]})   # release 1, C5: a plan from before the plan's own refusal: the same sentence, before anything is rendered or paid
    need(not upright, ''.join(upright))
    VS._no_question(session, shot_id)
    wrong = G.problems(spec)
    n = len(wrong) if every else 6
    need(not wrong, 'The scene description cannot be built: ' + ' '.join(wrong[:n]) + (f' (and {len(wrong) - n} more)' if len(wrong) > n else '')
         + f' Correct the scene file and send it again (`vw guide scene --shot {shot_id} --file work/guide/{shot_id}/scene.json`).')   # release 1, D4: a refusal ends with the next step
    spec = {k: v for k, v in spec.items() if k != 'frame'}   # vertical AI video (SK, 11 Dec 2026): the frame is the film's, never the helper's word
    if film.frame(run, video=True) == '9:16':
        spec['frame'] = '9:16'
    slot = _slot_seconds(session, shot)
    need(spec['seconds'] >= slot - 1e-6, f"The guide runs {spec['seconds']} s and the shot's slot is {slot:.1f} s: a take is made as long as its guide, a little longer than its slot, and trimmed.")
    rows = G.checks(spec, subjects=_people_of(plan, shot), flat=settings().GUIDE_VIDEO_LOOK == 'flat')   # layout B: the flat video gives every person stripes
    overrides = {k: str(v).strip() for k, v in (overrides or {}).items() if str(v or '').strip()}
    need(set(overrides) <= {'support'}, 'Only the support check can be overridden, with its reason; every other refusal is fixed in the scene.')
    refused = [r for r in G.refusals(rows) if not (r['check'] == 'support' and overrides.get('support'))]
    n = len(refused) if every else 5
    need(not refused, 'Refused before any spend: ' + ' '.join(r['message'] for r in refused[:n]) + (f' (and {len(refused) - n} more)' if len(refused) > n else ''))
    sha = digest(spec)
    old = (session.get('guides') or {}).get(shot_id) or {}
    need(not held(old), HELD.format(shot=shot_id, n=MAX_ROUNDS))   # release 2, the critic's point 2: the gate: no further scene of a held shot without the operator
    return session, spec, rows, overrides, sha, old


CHECKED_ONLY = ('Checked only (free). Nothing was stored, rendered or queued. When nothing is refused and every warning is fixed or has its reason, '
                'send the scene once: `vw guide scene --shot {shot} --file work/guide/{shot}/scene.json`.')
CHECKED_STORED = 'This scene is already stored; the check queued nothing (`vw guide status --shot {shot}` says where it stands).'


def check_scene(conn, store, run, outputs, shot_id, spec, overrides=None):
    """Stage 1 of the layout speed work (SK, 27 Dec 2026), S1 to S3: the checks of a scene with nothing sent: the same refusals, warnings,
    layout numbers and drawing notes as `set_scene`, every refusal listed; no file, no job, no record, and the session is not saved.
    (Until then a helper found each fault by sending the scene: a stored scene, a check-frame job and a drawing for every try.)"""
    session, spec, rows, _, sha, old = _checked(conn, store, run, outputs, shot_id, spec, overrides, every=True)
    notes = _drawable(store, session, spec)[1]
    stored = old.get('sha256') == sha
    return {'shot_id': shot_id, 'sha256': sha, 'checked_only': True, **({'stored': True} if stored else {}),
            'warnings': [r['message'] for r in rows if r['level'] == 'warn'], 'info': [r['message'] for r in rows if r['level'] == 'info'],
            'cannot_see': G.BLIND, 'layout': G.layout_block(spec), 'drawing_notes': notes, 'next': (CHECKED_STORED if stored else CHECKED_ONLY).format(shot=shot_id)}


def set_scene(conn, store, user, run, outputs, shot_id, spec, overrides=None):
    """A helper's scene description for a shot: its shape, then every check that needs no Blender; refused before anything is rendered or paid.
    `overrides`: {'support': '<why>'} is the one refusal that can be overridden, with its reason on the record."""
    session, spec, rows, overrides, sha, old = _checked(conn, store, run, outputs, shot_id, spec, overrides)
    guides = session.setdefault('guides', {})
    if old.get('sha256') == sha:
        asked = bool(old.get('render') and (old['render'].get('job_id') or old['render'].get('status')))   # S6: no video for a layout whose video waits for its picture
        again = _render(conn, store, run, shot_id, old, video=asked) if old.get('render') and checked(old) and not rebuild(old) else []   # release 4: the retry of a first frame or a video that failed
        if again:
            VS.save_session(store, run, session)
            return {'shot_id': shot_id, 'sha256': sha, 'unchanged': True, 'job_id': (old.get('frames') or {}).get('job_id'),
                    'next': f"This scene is already stored: its {' and its '.join(again)} is queued again (free)."}
        d = old.get('drawing') or {}
        same = ('This scene is already stored; nothing was queued.' if not rebuild(old) else   # the critic's point 3: the scene that failed, sent again, says so
                f"This is the scene whose layout the operator corrected ({(d.get('verdict') or {}).get('notes')}): nothing was queued. The new scene must differ from it: make their correction and send it again."
                if d.get('status') == 'rejected' else
                f'This is the scene whose check failed ({finding(old)}): nothing was queued. The new scene must differ from it: change what the check names and send it again.')
        return {'shot_id': shot_id, 'sha256': sha, 'unchanged': True, 'job_id': (old.get('frames') or {}).get('job_id'), 'next': same}
    k = VS.key(run, f'guides/{sha}/scene.json')
    VS.save_json(store, k, spec)
    for s in old.get('stills') or []:   # ticket 133: a picture approved before that release gets the fingerprint of its own scene's first frame, from storage
        if s.get('status') == 'approved' and not s.get('frame1_pixels') and s.get('guide_sha256'):
            try:
                px = pixels(store.get(VS.key(run, f"guides/{s['guide_sha256']}/frame1.png")))
            except Exception:   # the file is gone: the picture is not kept, as before
                px = None
            if px:
                s['frame1_pixels'] = px
    n = int(round(spec['seconds'] * G.FPS))
    frames = sorted({1, max(1, n // 2), n})
    job_id = _queue(conn, run, shot_id, 'guide', {'kind': 'guide-frames', 'shot_id': shot_id, 'sha256': sha, 'spec_key': k, 'frames': frames})
    guides[shot_id] = {'sha256': sha, 'key': k, 'seconds': spec['seconds'], 'recipe': spec['recipe'], 'process_note': spec['process_note'], 'marks': spec.get('marks') or {},
                       **({'fronts': G.fronted(spec)} if G.fronted(spec) else {}),   # layout B: the take's words name the things with front panels
                       'checks': rows, 'overrides': [{'check': c, 'reason': why, 'by': user['id'], 'by_name': user.get('name') or '', 'at': now()} for c, why in overrides.items()],
                       'frames': {'job_id': job_id, 'status': 'queued'}, 'verdicts': [], 'rounds_before': len(old.get('verdicts') or []) + int(old.get('rounds_before') or 0),
                       **carried(old), **({'rounds_from': old['rounds_from']} if old.get('rounds_from') else {}), 'stills': [s for s in old.get('stills') or [] if s.get('status') == 'approved'], 'takes': old.get('takes') or [], 'by': user['id'], 'at': now()}
    guides[shot_id]['drawing'] = _draw(store, run, session, spec, sha)   # design/200: free; it goes with the still's request
    VS.save_session(store, run, session)
    generations.add(conn, run['id'], shot_id, HOW, {'kind': 'scene', 'sha256': sha, 'key': k, 'recipe': spec['recipe'], 'process_note': spec['process_note'], 'seconds': spec['seconds'],
                                                    'checks': [{'check': r['check'], 'level': r['level'], 'message': r['message']} for r in rows if r['level'] != 'info'],
                                                    'overrides': overrides, 'by': user['id'], 'by_name': user.get('name') or ''})
    return {'shot_id': shot_id, 'sha256': sha, 'job_id': job_id, 'frames': frames,
            'warnings': [r['message'] for r in rows if r['level'] == 'warn'], 'info': [r['message'] for r in rows if r['level'] == 'info'],
            'cannot_see': G.BLIND, 'layout': G.layout_block(spec), 'drawing_notes': guides[shot_id]['drawing']['notes'],
            'next': f'Check frames {frames} are being rendered (free). Then a fresh vw-guide-check helper looks at them: `vw guide frames --shot {shot_id}`, `vw guide verdict --shot {shot_id} --file …`. '
                    'After the check passes the still is ordered: the operator is not asked about the layout.'}


def verdict(conn, store, user, run, outputs, shot_id, sha256, passed, looks, notes='', request_id=None):
    """The double check of every guide (SK's requirement B4): a fresh checker's verdict on the check frames. The server counts the rounds; a pass queues the render.
    `request_id`: the request's own id, when the route gives it: a refused request leaves no receipt, so the same request sent again is told apart here (T2.3a)."""
    VS.need_free(conn, store, run, [shot_id])   # the critic's point 1 on release 3: an open defect on this shot, or on the drawing it continues from, holds it on every path
    session = VS.session_of(store, run, outputs)
    g = entry_of(session, shot_id)
    need(g['sha256'] == sha256, 'The scene changed since these frames were made; look at the frames of the current scene (`vw guide frames`).')
    need((g.get('frames') or {}).get('status') == 'ready', 'The check frames are not ready yet (`vw guide status`).')
    need(isinstance(looks, list) and looks and all(isinstance(x, dict) and isinstance(x.get('look'), str)
                                                   and (isinstance(x.get('pass'), bool) or x.get('pass') == VS.NOT_SEEN) for x in looks), LOOK_SHAPE)
    blind = [x['look'] for x in looks if x['pass'] == VS.NOT_SEEN]   # T2: neither passed nor failed
    # second read of 29 Dec 2026: the reason is text with a letter or a digit in it (until then anything not empty: a zero-width space, a dict)
    bare = [x['look'] for x in looks if x['pass'] == VS.NOT_SEEN and not (isinstance(x.get('where'), str) and any(map(str.isalnum, x['where'])))]
    need(not bare, UNSEEN_WHERE.format(look=bare[0] if bare else ''))
    failed = [x['look'] for x in looks if x['pass'] is False]
    # release 2, the critic's point 8: one verdict per scene (two checkers on one scene: the later one, failing after a pass, flipped a shot whose render, card or still had moved on)
    last = (g['verdicts'] or [{}])[-1]
    need(not g['verdicts'], JUDGED.format(shot=shot_id, round=last.get('round'), how='passed' if last.get('pass') else 'failed',
                                         then=f'Its first frame is made, then its still is ordered (`vw guide status --shot {shot_id}`).' if last.get('pass')
                                         else f'The operator took the layout as it is (`vw guide status --shot {shot_id}`).' if accepted(g)
                                         else HELD.format(shot=shot_id, n=MAX_ROUNDS) if held(g) else f'Change the scene and send it again (`vw guide scene --shot {shot_id} --file …`).'))
    # D12: more than half (so every look too). Review of 29 Dec 2026: whatever `pass` it sent (until then a `pass` false got the pass rule and never this
    # refusal), and only when no look fails: a verdict with a real failed look is an ordinary failed round at once (until then: refused first)
    if len(blind) * 2 > len(looks) and not failed:
        if g.get('unseen_refused') in (None, request_id):   # T2.3: refused; no verdict, no round. Only this mark is kept, on the scene (a new scene starts with none)
            # the request's id, or 1: the same request sent again (the tool's re-send after a broken connection) gets the same refusal, never the failed round
            g['unseen_refused'] = request_id or 1
            VS.save_session(store, run, session)
            need(False, UNSEEN_MOST.format(n=len(blind), of=len(looks)))
        # T2.3a, D9: the second for this scene is a failed round, whatever `pass` it sent; its reason is a failed look, so every reader of a failed round says it
        looks = [{'look': NOT_ENOUGH, 'pass': False, 'where': f'{len(blind)} of {len(looks)} looks not seen',
                  'fix': 'change the scene so that its first, middle and last frame show what these looks ask'}] + looks
        failed, passed = [NOT_ENOUGH], False
    need(bool(passed) == (not failed), PASS_RULE)   # T2.9. Older way: "passes only when every look passes"
    rnd = len(g['verdicts']) + int(g.get('rounds_before') or 0) + 1
    g['verdicts'].append({'round': rnd, 'sha256': sha256, 'pass': bool(passed),
                          'looks': [{**{k: x.get(k) for k in ('look', 'pass', 'where', 'fix')}, 'where': x.get('where') and str(x['where'])[:300]} for x in looks[:60]], 'notes': str(notes or '')[:2000],   # T2.2: `where` cut
                          'by': user['id'], 'by_name': user.get('name') or '', 'at': now()})
    out = {'shot_id': shot_id, 'round': rnd, 'pass': bool(passed), 'failed': failed, 'not_seen': blind}
    if passed:   # S5: whenever the scene has no video ready or waiting (`_render` queues only what is missing); until then: only a scene that never had a job
        _render(conn, store, run, shot_id, g)   # release 4: the first frame, then the video (until then: one `guide-render` job for both)
        r = g['render']
        out.update(job_id=r.get('job_id'), next=('The first frame and the video of this scene were rendered before and are used again: the still can be ordered '
                                                  f'(`vw guide still --shot {shot_id} --file …`).' if r.get('status') == 'ready' else RENDER_NEXT.format(shot=shot_id)))
        if carried_still(g):   # ticket 133: the frame is known already (used again from storage)
            out['next'] = KEPT_LINE.format(shot=shot_id) + ' ' + render_line(shot_id, g)
        elif any(s.get('status') == 'approved' and s.get('frame1_pixels') for s in g.get('stills') or []) and not approved_still(g):
            out['next'] += KEPT_MAYBE.format(shot=shot_id)
    elif not passed:
        # release 2, the critic's point 2: the third failure in a row holds the shot (until then: "show the operator what is still open" from round 2, with no card and no gate; design/35 row 293)
        if held(g):   # phase 4 part A: the server goes on by itself; nobody is asked about a layout
            go_on(conn, store, run, session, shot_id, g)
            out['next'] = (f'Round {rnd} failed, the third check in a row: the layout goes on as it is, by the server; the operator is not asked about a layout. '
                           f'{HELD_NEXT.format(shot=shot_id)} Still open on the layout: ' + '; '.join(failed))
            if any(s.get('status') == 'approved' and s.get('frame1_pixels') for s in g.get('stills') or []):   # ticket 133
                out['next'] += KEPT_MAYBE.format(shot=shot_id)
        else:
            out['next'] = CHANGE_NEXT
    out['next'] += unseen_line(g['verdicts'][-1])   # T2.5: the chat tool prints `next`
    VS.save_session(store, run, session)
    generations.add(conn, run['id'], shot_id, HOW, {'kind': 'guide check', 'round': rnd, 'pass': bool(passed), 'failed': failed, 'not_seen': blind, 'notes': str(notes or '')[:2000], 'by': user['id'], 'by_name': user.get('name') or ''})
    return out


# ---------- step C: the still, the overlay ----------

def _render_ready(g):
    r = g.get('render') or {}   # release 4: the still needs the first frame only, not the video (until then: `status` ready too)
    need(r.get('frame1_key'), 'The first frame of the layout is not rendered yet: it is rendered, before the video, after a fresh checker passes the check frames (`vw guide status`).')
    return r


def _input(store, run, session, shot_id, p, people):
    """One input picture of a still: an approved reference of the film, or an approved still of this film's guides (a crop of the scene's first still).
    design/207 (D1): a picture of a person goes in only as it would into any other picture (VS.person_picture_refused; people: {person id: name})."""
    pid = p.get('id')
    row = VS.film_picture(session, pid)   # ticket 129: the one lookup (a reference, else a still of a shot)
    need(row is not None, f'{pid} is not a picture of this film.')
    need(row.get('status') == 'approved' and row.get('key'), f'{pid} is not approved; only approved pictures go into a still.')
    need(not VS.person_picture_refused(session, people, row), VS.person_picture_refused(session, people, row))
    need(str(p.get('job') or '').strip(), f'{pid}: say what the picture is for, in a few words (for example "the father: copy his face, hair, build and clothes").')
    return VS.cropped_parent(store, run, row, p.get('crop')), str(p['job']).strip()


PLACE_VIEW = 'Take the camera angle, the framing and every position from Image 1 only, never from this picture.'
PLACE_JOB = 'the place ({name}): keep its walls, floor, surfaces, colours and fixed things. ' + PLACE_VIEW
# Top five, item 2 (SK, 10 Dec 2026): an order given while a reference of what the shot shows is not approved yet is kept, and the server makes the
# picture by itself when the last one is approved (`kept_due`). (Until then: refused, "Nothing was ordered; the server names it as due when they
# are", and ordered later by the assistant; release 1 of 27 Nov 2026, phase 4 part C rule 4.)
KEPT = ('Ordered: the picture that starts {shot} is kept and waits for the approved reference of {names}. Nothing is made or charged yet: '
        'the server makes it by itself when the last one is approved. Order nothing again for it.')
KEPT_REFUSED = 'The picture ordered earlier for {shot} was not made: {words} Order it again (`vw guide still --shot {shot} --file still.json`).'


def with_places(session, plan, shot, parents):
    """Release 1 of 27 Nov 2026, phase 4 part C (SK): the pictures of a still's request with the approved picture of each place the shot names,
    added by the server with its job in the server's own words: the place's golden picture, else the first approved picture of its set. A picture
    the assistant already named is not added twice: its job gets the sentence about the camera angle. A place the operator left without a
    reference adds nothing. Why: four stills of VW-25 showed a place other than the references.
    Retired: a still of an AI video shot made with no picture of its place."""
    out, refs = [dict(p) for p in parents], session.get('references') or {}
    left = (session.get('round') or {}).get('elements') or {}
    ok = lambda r: bool(r) and r.get('status') == 'approved' and r.get('key')
    for e in plan.get('elements') or []:
        if e.get('kind') != 'place' or e['id'] not in (shot.get('element_ids') or []) or (left.get(e['id']) or {}).get('ignored'):   # 6. left without a reference
            continue
        gold = refs.get(VS.golden_of(session, e['id']) or '')
        row = gold if ok(gold) else next((r for r in refs.values() if r.get('element_id') == e['id'] and r.get('kind') in ('sheet', 'frame', 'supplied') and ok(r)), None)
        if not row:
            continue
        named = next((p for p in out if p.get('id') == row['id']), None)
        if named is None:
            out.append({'id': row['id'], 'job': PLACE_JOB.format(name=e.get('name') or e['id'])})
        elif PLACE_VIEW not in str(named.get('job') or ''):
            named['job'] = str(named.get('job') or '').strip().rstrip('.') + '. ' + PLACE_VIEW
    return out


def request_still(conn, store, user, run, outputs, shot_id, prompt, parents, repair_of=None, region=None, look=None):
    """The still of a shot: GPT image 2.6 whatever the film's picture AI (SK, 10 Nov); Image 1 is the guide's first frame; then the given approved pictures,
    each with its job; the layout numbers are written by the server from the scene. With `repair_of` and `region`: a masked repair of one wrong part."""
    VS.need_free(conn, store, run, [shot_id])   # the critic's point 1 on release 3: an open defect on this shot, or on the drawing it continues from, holds it on every path
    session = VS.session_of(store, run, outputs)
    g = entry_of(session, shot_id)
    VS._no_question(session, shot_id)
    render = _render_ready(g)
    words = str(prompt or '').strip()
    need(len(words.split()) >= (4 if repair_of else 25), 'Say in words what is wrong and what it becomes.' if repair_of else
         'The still needs its words: the view, the place, each box and who or what it is, the moment, the light.')
    need(not any(s.get('status') == 'generating' for s in g.get('stills') or []), 'A still of this shot is being made; wait for it (`vw guide status`).')
    need(repair_of or not carried_still(g), KEPT_ORDER.format(shot=shot_id))   # ticket 133: no second paid picture by instruction
    spec = VS.load_json(store, g['key'])
    still = video_generators.still_for(film.frame(run, video=True))
    sheets = []
    dress = kept = None   # design/233: the shot's scene dressing, None on a film with none recorded and on a repair; `kept`: the stamp the picture carries
    d = _ensure_drawing(store, run, session, g, spec)   # design/200, Area B
    # A1: the scene's check passed, or the operator took a held layout as it is; a masked repair too (a still kept from an earlier scene is not
    # repaired under a layout nobody checked). (Until 25 Nov 2026: the operator's Yes on this scene's layout drawing; retired.)
    need(checked(g), NOT_CHECKED.format(shot=shot_id))
    need(not rebuild(g), CORRECTED.format(shot=shot_id, words=(d.get('verdict') or {}).get('notes')))
    if repair_of:
        base = next((s for s in g['stills'] if s['id'] == repair_of and s.get('key') and s.get('status') in ('candidate', 'approved')), None)
        need(base, f'{repair_of} is not a finished still of this shot.')
        kept = base.get('dressing')   # a repair changes one part: the rest of the picture, its scene dressing with it, is still in the frame
        need(isinstance(region, dict) and all(isinstance(region.get(k), (int, float)) for k in ('left', 'top', 'width', 'height')),
             'A repair names its region: {"left", "top", "width", "height"} as fractions of the picture.')
        inputs, jobs_ = [{'id': base['id'], 'key': base['key'], 'sha256': base['sha256']}], []
        effective = REPAIR_OPEN.format(words=words)
        parts = {'your words': len(words)}
    else:
        need(isinstance(parents, list), 'parents: a list of {"id", "job", "crop"?}.')
        plan_, _, _, shot_ = VS.guarded(lambda: VS.locate(store, session, shot_id))
        held_ = VS.refs_waited(session, plan_, shot_)   # phase 4 part C rule 4 (SK: everything the shot shows): as a still picture's (phase 2 part C)
        if held_:   # item 2: kept, with the layout it was written for; the last order counts
            g['kept_still'] = {'prompt': words, 'parents': parents, **({'look': look} if look else {}), 'guide_sha256': g['sha256'], 'by': user['id'], 'by_name': user.get('name') or '', 'at': now()}
            g.pop('kept_refused', None)
            VS.save_session(store, run, session)
            names = [e.get('name') or e['id'] for e in held_]
            return {'shot_id': shot_id, 'kept': True, 'waits_for': names, 'next': KEPT.format(shot=shot_id, names=', '.join(names))}
        parents = with_places(session, plan_, shot_, parents)
        people = VS.people_of(VS.guarded(lambda: VS.current_plan(store, session)))
        pairs = [_input(store, run, session, shot_id, p, people) for p in parents]
        sheets = [{'id': f"shot-drawing-{v['id']}-{g['sha256'][:12]}", 'key': v['plain_key'], 'sha256': v['plain_sha256']} for v in d['views']]
        looks = [_input(store, run, session, shot_id, {'id': look, 'job': 'a look reference'}, people)[0]] if look else []
        inputs = [{'id': 'guide-frame-' + g['sha256'][:12], 'key': render['frame1_key'], 'sha256': render['frame1_sha256']}] + sheets + [a for a, _ in pairs] + looks
        jobs_ = [j for _, j in pairs]
        need(len(inputs) <= still['max_inputs'], TOO_MANY.format(n=len(inputs), max=still['max_inputs']))
        roles = ['Image 1 is the layout: take from it positions and framing only.'] + [f'Image {n} is {j}' + ('' if j.endswith('.') else '.') for n, j in enumerate(jobs_, 2 + len(sheets))]
        facts = _drawn_facts(session, parents)
        size = VS.size_line(*VS.guarded(lambda: VS.locate(store, session, shot_id))[::3])   # design/207: (plan, shot): the size sentence, when size is the message
        from . import dressing
        dress = kept = dressing.for_shot(session, plan_, shot_)   # design/233: in words only: a thing of the dressing is never a box of the layout

        def build(how, block):
            return '\n'.join(x for x in [STILL_OPEN, marks_line(spec.get('marks'), 'image', fronts=G.fronted(spec)), how, diagram_words(dress['wear'] if dress else None), words, (dress or {}).get('line'), block, ' '.join(roles), size,
                                         hand_words(spec),
                                         ('What must be true:\n' + '\n'.join(f'- {f}' for f in facts)) if facts else '',
                                         LOOK_WORDS.format(n=len(inputs)) if looks else ''] if x)
        how, block = d['how'], G.layout_block(spec)
        effective = build(how, block)
        if len(effective) > still['max_prompt']:   # hotfix (SK, 21 Nov 2026, "B1 shorten"): the least seen background pieces are summed up, five at a time
            desc = guide_drawing.description(spec, _things(store, session))[0]
            far = G.background(spec)
            for n in range(5, len(far) + 5, 5):
                how, block = draw3d.how_to_read(desc, [v['id'] for v in d['views']], first=2, drop=far[:n]), G.layout_block(spec, drop=far[:n])
                effective = build(how, block)
                if len(effective) <= still['max_prompt']:
                    break
        parts = {'the colour key': len(how), 'the layout block': len(block), 'your words': len(words), **({'the scene dressing': len(dress['line'])} if dress and dress['line'] else {})}
    need(len(effective) <= still['max_prompt'], TOO_LONG_PROMPT.format(n=len(effective), max=still['max_prompt'], shot=shot_id,
                                                                    parts=', '.join(f'{k} {v:,}' for k, v in parts.items()), rest=len(effective) - sum(parts.values())))
    from . import pictures as P   # release 1 of 27 Nov 2026, phase 4 part A rule 6: this order is the one remake of a start still whose check failed
    retried = next((s for s in g.get('stills') or [] if P.start_retry_due(session, shot_id, g, s)), None)
    try:
        VS.check_cap(conn, run, session, VS.image_price_inr(run, provider='openai'), 'this still')
    except Problem as e:
        if retried:   # at the cost limit there is no remake: the first picture goes to the operator with the check's finding
            session.setdefault('still_retries', {})[shot_id] = {'of': retried['id'], 'gave_up': str(getattr(e, 'message', None) or e)}
            VS.save_session(store, run, session)
        raise
    still_id = uuid.uuid4().hex
    request = {'kind': 'guide-still', 'op': 'edit', 'provider': 'openai', 'model': still['model'], 'prompt': effective, 'size': still['size'], 'quality': still['quality'],
               'parents': inputs, 'reference': {'id': still_id}, 'shot_id': shot_id, 'sha256': g['sha256'], **({'region': region} if repair_of else {})}
    if not render.get('job_id') and render.get('status') != 'ready':   # S6: the video of a layout the server uses after three failed checks, with its picture
        _render(conn, store, run, shot_id, g)
    job_id = _queue(conn, run, shot_id, 'guide-still', request)
    g.pop('kept_still', None), g.pop('kept_refused', None)   # item 2: this order stands in for one kept earlier, and for the word that one was not made
    g.setdefault('stills', []).append({'id': still_id, 'job_id': job_id, 'status': 'generating', 'guide_sha256': g['sha256'], 'prompt': words, 'effective_prompt': effective,
                                       **({'frame1_pixels': render['frame1_pixels']} if render.get('frame1_pixels') else {}),   # ticket 133: the frame it is made from (a repair: the frame it is approved on)
                                       'inputs': [{'id': i['id'], 'job': j} for i, j in zip(inputs[1 + len(sheets):], jobs_)], **({'look': look} if look and not repair_of else {}), **({'repair_of': repair_of, 'region': region} if repair_of else {}),
                                       **({'dressing': dict(kept)} if kept else {}), 'model': still['model'], 'by': user['id'], 'by_name': user.get('name') or '', 'at': now()})
    if retried:   # counted once for the shot; the first picture stays in the record as the earlier try
        lines_ = ' '.join(P._failed_lines(retried))
        session.setdefault('still_retries', {})[shot_id] = {'of': retried['id'], 'by': still_id, 'lines': lines_, 'at': now()}
        retried.update(status='rejected', rejection={'notes': f"Made again once by itself: Claude's check failed: {lines_}", 'quote': '', 'by': 'server', 'at': now()})
    VS.save_session(store, run, session)
    generations.add(conn, run['id'], shot_id, HOW, {'kind': 'still repair asked' if repair_of else 'still asked', 'still_id': still_id, 'model': still['model'], 'prompt': effective,
                                                    'inputs': [i['id'] for i in inputs], **({'repair_of': repair_of, 'region': region} if repair_of else {}), 'by': user['id'], 'by_name': user.get('name') or ''})
    return {'shot_id': shot_id, 'still_id': still_id, 'job_id': job_id, 'model': still['model'],
            'next': 'The still is being made. Claude checks it first; then the server puts it to the operator on a card (`vw visuals next`).'}


def _still(g, still_id):
    s = next((s for s in g.get('stills') or [] if s['id'] == still_id), None)
    need(s, f'{still_id} is not a still of this shot.')
    return s


SHOOT_ON_APPROVAL = ("The picture is approved and its take is paid for on this answer: the server orders it as soon as the take's words and its layout "
                     "video are both there. Write the take's words now (`vw guide prompt --shot {shot} --file …`), then run `vw visuals next`.")
SHOOT_LATER = ("The picture is approved. No take is ordered: the operator said not yet. Write the take's words meanwhile (`vw guide prompt --shot {shot} --file …`); "
               'when the operator says so, order the take with their words: `vw guide shoot --shot {shot} --quote "…"`.')
SHOOT_REFUSED = '{name} ({shot}): its take was not ordered: {words} When that is settled, order it with the operator\'s words: `vw guide shoot --shot {shot} --quote "…"`.'
SHOOT_KEPT = ('{name} ({shot}): the layout changed after its picture was approved; the first frame is the same picture, so the approved picture is kept. '
              'Its take ({seconds} s, about {inr:.0f} rupees) is not ordered: the word given for the take was for the earlier layout. Ask the operator; '
              'on their word: `vw guide shoot --shot {shot} --quote "…"`.')   # ticket 133 (SK, 28 Dec 2026): the paid take asks again, with the new length and price
SHOOT_WAITS = '{name} ({shot}): its picture is approved and everything for its take is ready, but its take is not ordered: the operator has not given the word for it. On their word: `vw guide shoot --shot {shot} --quote "…"`.'


def _being_made(g, now=None):
    """Row 642 (VW-44, 23 Dec 2026): a still of the scene as it is is being made, ordered less than MAKING_HOURS ago. A still whose job was lost
    stays `generating` in the record for ever; past that time, or with no readable time, it no longer counts, so a card is never hidden for ever."""
    now = now or datetime.now(timezone.utc)
    for s in g.get('stills') or []:
        if s.get('status') == 'generating' and s.get('guide_sha256') == g.get('sha256'):
            try:
                if now - datetime.fromisoformat(s.get('at')) < timedelta(hours=MAKING_HOURS):
                    return True
            except (TypeError, ValueError):
                pass
    return False


def waiting_still(g, now=None):
    """Ticket 127 (VW-44, 23 Dec 2026; row 635): the still of this shot that waits for the operator's answer: the newest finished still of the
    scene as it is, and only while it is a candidate. A repair that landed is asked, not the still it repairs; under a newer approved still an
    older candidate is never asked again, also in a record written before this. (Until then: the oldest candidate, so a repair never got its card.)
    Row 642: while a still of the shot is being made, nothing waits: the older still is not offered (and not paid for) while its repair is on the
    way. (Until then the older waiting still kept its card meanwhile.)"""
    if _being_made(g, now):
        return None
    s = next((s for s in reversed(g.get('stills') or []) if s.get('status') in ('candidate', 'approved') and s.get('guide_sha256') == g.get('sha256') and s.get('key')), None)
    return s if s and s['status'] == 'candidate' else None


def approve_still(conn, store, user, run, outputs, shot_id, still_id, sha256, quote, shoot=False):
    """The operator approves the exact file. One approved still per guide. Release 1 of 27 Nov 2026, phase 4 part B (SK: one approving button):
    with `shoot` the approval is also the operator's word for the paid first take (the price is on the card they answered): `order_due` orders it
    when the take's words and the layout video both exist. Without it (a typed "not yet", the page, the tool) the still alone is approved.
    Part A: nobody approves on the overlay any more; it stays required, as the input of Claude's check.
    Retired: the separate Shoot card of a first take, and "it is approved on its overlay"."""
    VS.need_free(conn, store, run, [shot_id])   # the critic's point 1 on release 3: an open defect on this shot, or on the drawing it continues from, holds it on every path
    session = VS.session_of(store, run, outputs)
    g = entry_of(session, shot_id)
    s = _still(g, still_id)
    need(s.get('status') in ('candidate', 'approved') and s.get('key'), 'Approve a finished still.')
    if s.get('sha256') != sha256:
        raise Problem(409, 'REFERENCE_MISMATCH', 'The still changed since it was looked at; look at the current file and approve that.')
    need(s.get('overlay_key'), 'This still is not ready yet: its check has not got its files. Run `vw guide status` and try again.')
    need(s.get('guide_sha256') == g['sha256'], 'The scene changed since this still was made; make the still again from the current guide.')
    for other in g['stills']:   # ticket 127 (row 635): a waiting still is retired too, never one being made (it is paid: it lands as a card). (Until then: only an approved one, so a still that was repaired stayed a waiting decision.)
        if other is not s and other.get('status') in ('approved', 'candidate'):
            other['status'] = 'superseded'
    s.update(status='approved', approval={'by': user['id'], 'by_name': user.get('name') or '', 'at': now(), 'sha256': sha256, 'quote': VS.said(quote, 'Approved', user), **({'shoot': True} if shoot else {})})
    VS.save_session(store, run, session)
    generations.add(conn, run['id'], shot_id, HOW, {'kind': 'still approved', 'still_id': still_id, 'sha256': sha256, 'quote': s['approval']['quote'], 'by': user['id'], 'by_name': user.get('name') or '',
                                                    **({'take': 'paid for on this answer'} if shoot else {})})
    return {'shot_id': shot_id, 'still_id': still_id, 'status': 'approved', 'next': (SHOOT_ON_APPROVAL if shoot else SHOOT_LATER).format(shot=shot_id)}


def _shoot_stamp(g, still):
    """The state of a shot a take is ordered for: its approved still, its words and its layout video. An order is tried once for each."""
    return '|'.join(str(x) for x in (still.get('sha256'), (g.get('take_prompt') or {}).get('at') or (g.get('take_prompt') or {}).get('prompt'), (g.get('render') or {}).get('sha256')))


def shoot_state(session, shot_id):
    """Part B: where a shot's first take stands once everything for it exists: None (not ready, a take was already sent, or a take is selected),
    else ('order', stamp): to be ordered now on the operator's approval; ('refused', words): the order was refused, in the refusal's words;
    ('later', ''): the operator approved the picture and said not yet."""
    g = (session.get('guides') or {}).get(shot_id) or {}
    if not g or g.get('takes') or shot_id in (session.get('selections') or {}) or not ready_card(session, shot_id, 0)['ready']:
        return None
    if (session.get('questions') or {}).get(shot_id):   # an open question on the shot: nothing is ordered or said yet; the order is tried when it is answered
        return None
    still = approved_still(g)
    if not (still.get('approval') or {}).get('shoot') or carried_still(g):   # ticket 133 (SK, 28 Dec 2026): the word for a paid take is not carried to another scene
        return 'later', ''
    stamp, tried = _shoot_stamp(g, still), g.get('auto_shoot') or {}
    return ('refused', tried.get('refused') or '') if tried.get('stamp') == stamp else ('order', stamp)


def order_due(conn, store, user, run, outputs):
    """Part B, rule 2: the first take of every shot whose picture the operator approved with "Approve and shoot", ordered by the server once the
    take's words and the layout video both exist, whichever came last, with the operator's words on the still as the word for the paid call
    (`shoot`: its cost limit and every other gate as before). A refusal keeps the approval and is never silent: its words are kept on the shot and
    said in the next-step line (`takes.render_due`); the order is tried once for each state of the shot. Called where the chat fetches its next
    step. Returns the shots it ordered."""
    session, sent = VS.session_of(store, run, outputs), []
    for shot_id in list(session.get('guides') or {}):
        state = shoot_state(session, shot_id)
        if not state or state[0] != 'order':
            continue
        still = approved_still(session['guides'][shot_id])
        refused = None
        try:
            shoot(conn, store, user, run, outputs, shot_id, still['approval']['quote'])
            sent.append(shot_id)
        except (Problem, ValueError) as e:
            refused = str(getattr(e, 'message', None) or e)
        session = VS.session_of(store, run, outputs)   # `shoot` saved its own
        session['guides'][shot_id]['auto_shoot'] = {'stamp': state[1], 'at': now(), **({'refused': refused} if refused else {})}
        VS.save_session(store, run, session)
    return sent


def kept_due(conn, store, user, run, outputs):
    """Top five, item 2: every start picture ordered early (`kept_still`) whose references are all approved now is ordered by the server, once, in
    the name of who ordered it, through `request_still`: the cost limit, an open defect and every other gate as at any order. A kept order written
    for an older layout is dropped (the shot is named to order again by the hand-over line); one that cannot be made at this moment is dropped and
    its reason is kept on the shot and said in the next-step line (`takes.render_due`): never silent. Called where the chat fetches its next
    step, as `order_due`. Returns the shots it ordered."""
    session, sent = VS.session_of(store, run, outputs), []
    for shot_id, g in list((session.get('guides') or {}).items()):
        k, refused = g.get('kept_still'), None
        if not k:
            continue
        if k.get('guide_sha256') == g.get('sha256'):
            try:
                plan_, _, _, shot_ = VS.locate(store, session, shot_id)
                if VS.refs_waited(session, plan_, shot_):
                    continue   # a reference is not approved (or was rejected, or the operator's own picture was withdrawn): it waits on
                if request_still(conn, store, {'id': k['by'], 'name': k.get('by_name') or ''}, run, outputs, shot_id, k['prompt'], k['parents'], look=k.get('look')).get('kept'):
                    continue
                sent.append(shot_id)
            except (Problem, ValueError) as e:
                refused = str(getattr(e, 'message', None) or e)
        session = VS.session_of(store, run, outputs)   # `request_still` saved its own
        e_ = session['guides'][shot_id]
        e_.pop('kept_still', None)
        if refused:
            e_['kept_refused'] = {'words': refused, 'at': now()}
        VS.save_session(store, run, session)
    return sent


def reject_still(conn, store, user, run, outputs, shot_id, still_id, notes, quote):
    VS.need_free(conn, store, run, [shot_id])   # the critic's point 1 on release 3: an open defect on this shot, or on the drawing it continues from, holds it on every path
    session = VS.session_of(store, run, outputs)
    g = entry_of(session, shot_id)
    s = _still(g, still_id)
    need(s.get('status') in ('candidate', 'approved'), 'Reject a finished still.')
    need(str(notes or '').strip(), 'Say what is wrong with the still; the words go on the record.')
    s.update(status='rejected', rejection={'notes': str(notes).strip(), 'quote': VS.said(quote, 'Rejected', user), 'by': user['id'], 'at': now()})
    VS.save_session(store, run, session)
    generations.add(conn, run['id'], shot_id, HOW, {'kind': 'still rejected', 'still_id': still_id, 'notes': str(notes).strip(), 'by': user['id'], 'by_name': user.get('name') or ''})
    return {'shot_id': shot_id, 'still_id': still_id, 'status': 'rejected',
            'next': 'A wrong part: a masked repair (`vw guide repair`). A still off the guide: a new still. A fault in the guide itself: change the scene.'}


# ---------- step D: the take ----------

def prompt_problems(text):
    """What a take prompt must not carry, each with the reason; empty when it may be sent."""
    out = []
    for pattern, why in NEVER:
        m = pattern.search(text)
        if m:
            out.append(why.format(m.group(1) if m.groups() else m.group(0)))
    return out


def marks_line(marks, of, flat=False, fronts=()):
    """The line that explains the band, the stripes and the front panels of a guide, for the video or for the image made from its first frame; '' without them.
    flat: the video is rendered flat, where every person has stripes (layout B); fronts: the names of the things with a front panel."""
    marks, fronts = marks or {}, list(fronts or [])
    stripes = flat or marks.get('stripes')
    if not (marks.get('band') or stripes or fronts):
        return ''
    return f'How to read the {of}: ' + ' '.join((['the coloured band on the ground only marks where the walking line runs; it is not a thing in the place and is never shown.'] if marks.get('band') else [])
                                               + (["the thin yellow stripe down the side of each box person marks that person's side."] if stripes else [])
                                               + ([f"the black panel marks the front of {' and '.join([', '.join(fronts[:-1])] + fronts[-1:]) if len(fronts) > 1 else fronts[0]}, "
                                                   f"the purple panel {'their' if len(fronts) > 1 else 'its'} back; the panels are never shown."] if fronts else []))


def effective_prompt(g, words):
    """The prompt as sent: the fixed opening, the flat look explained when the video has it, the line that explains the marks when the guide has them,
    the writer's blocks, the two fixed closing lines."""
    if g.get('camera_move'):
        return '\n'.join([MOVE_OPEN, words.strip()] + [l.replace('{move}', g['camera_move'].rstrip('. ')).replace('{seconds}', str(int(g.get('seconds') or 0)))
                                                        for l in MOVE_LINES])
    flat = (g.get('render') or {}).get('look') == 'flat'
    lines = [TAKE_OPEN] + ([FLAT_LINE] if flat else []) + [x for x in [marks_line(g.get('marks'), 'video', flat, g.get('fronts'))] if x]
    lines.append(words.strip())
    lines += [g['mover']] if g.get('mover') else []   # design/233: what moves by itself behind the action, from the film's scene dressing
    lines += [l for l in (LIGHT_LINE, SILENCE_LINE) if l.lower() not in words.lower()]
    return '\n'.join(lines)


def set_prompt(conn, store, user, run, outputs, shot_id, prompt):
    """The writer's words for the take, kept until the take is ordered. Refused when it carries what the tests showed to fail."""
    VS.need_free(conn, store, run, [shot_id])   # the critic's point 1 on release 3: an open defect on this shot, or on the drawing it continues from, holds it on every path
    session = VS.session_of(store, run, outputs)
    g = entry_of(session, shot_id)
    words = str(prompt or '').strip()
    need(len(words.split()) >= 20, 'The take needs its words: which box is who, the ONE action with its seconds (the guide\'s own times), who stays in place, the exact count of people.')
    need(len(words) <= 6000, 'The take\'s words are too long; keep to the shot\'s one action.')
    wrong = prompt_problems(words)
    need(not wrong, 'Not sent as written: ' + '; '.join(wrong) + '.')
    need('ONE action only' in words, 'Open the action paragraph with "ONE action only:" and give a second on every move, repeating the guide\'s own times.')
    g['take_prompt'] = {'prompt': words, 'by': user['id'], 'by_name': user.get('name') or '', 'at': now()}
    plan, _, _, shot = VS.guarded(lambda: VS.locate(store, session, shot_id))
    g['camera_move'] = video_move(shot, plan.get('elements'))   # 2 Dec 2026: the move the operator asked for on a shot with no people, from the plan
    from . import dressing
    g['mover'] = dressing.mover(session, plan, shot_id)   # design/233
    VS.save_session(store, run, session)
    return {'shot_id': shot_id, 'words': len(words.split()), 'prompt': effective_prompt(g, words),
            'next': 'Run `vw visuals next`: the server orders the take itself when the operator approved the picture with "Approve and shoot"; no card asks for it.'}


def ready_card(session, shot_id, price_per_s):
    """What the operator sees before any video is paid for, and what is still missing. design/207: the scene's warnings that matter before a paid
    take (an untried kind, a run, people whose paths overlap, nothing moving) are repeated here, in the line both front ends already show."""
    g = entry_of(session, shot_id)
    warnings = [r['message'] for r in g.get('checks') or [] if r.get('before_take')]
    still = approved_still(g)   # ticket 133: also a picture kept from an earlier scene with the same first frame
    missing = [what for ok, what in (((g.get('render') or {}).get('status') == 'ready', 'the rendered guide'), (still is not None, 'an approved still made from this guide'),
                                     (bool(still and still.get('overlay_key')), 'the overlay'), (bool(g.get('take_prompt')), "the take's words")) if not ok]
    return {'shot_id': shot_id, 'ready': not missing, 'missing': missing, 'seconds': g['seconds'], 'cost_inr': round(g['seconds'] * price_per_s, 2),
            'guide_key': (g.get('render') or {}).get('guide_key'), 'strip_key': (g.get('frames') or {}).get('strip_key'), 'still': still,
            'prompt': effective_prompt(g, g['take_prompt']['prompt']) if g.get('take_prompt') else None, 'warnings': warnings,
            'look_for': 'Before you pay: ' + ' '.join(warnings) if warnings else ''}   # phase 4 part A: no word about the overlay or its outlines


def take_price():
    """design/223: what one second of the first take is counted at: the price of its size (360p)."""
    return VS.video_price(video_generators.GUIDE['resolution'])


def same_of(render_sha, still_sha, prompt, shot_print):
    """The request's identity: the same guide, still and words for the same shot is never sent twice. Release 1 of 27 Nov 2026, part I row 2:
    the shot's own fingerprint (until then the whole plan's, the critic's S4: after a change to another shot the same take could be paid again)."""
    return digest({'guide': render_sha, 'still': still_sha, 'prompt': prompt, 'shot': shot_print})


def shoot(conn, store, user, run, outputs, shot_id, quote, again=False, same=False):
    """The operator's go-ahead: one Gemini edit of the guide: the first take, made once, at `video_generators.GUIDE`'s size (design/223: 360p), and shown
    as it is. Refused while anything of the card is missing, while a take is open, and when nothing changed since the last take: the same request is
    never sent twice, except `again`, once, after a call that failed at the provider (design/223, E9), and `same`, the third route of a correction
    (nothing of the take is usable: `corrections.send`), each time on the operator's words.
    (Until design/223: 720p; a cause had to be named for a rejected take; at most two takes from one camera; design/35 rows 316, 321, 322.)"""
    VS.need_free(conn, store, run, [shot_id])   # the critic's point 1 on release 3: an open defect on this shot, or on the drawing it continues from, holds it on every path
    session = VS.session_of(store, run, outputs)
    plan, gap, scene, shot = VS.guarded(lambda: VS.locate(store, session, shot_id))
    VS._no_question(session, shot_id)
    g = entry_of(session, shot_id)
    g['camera_move'] = video_move(shot, plan.get('elements'))   # 2 Dec 2026: read again at the order, so a plan changed since the words is honoured
    from . import dressing
    g['mover'] = dressing.mover(session, plan, shot_id)   # design/233: read again at the order: an item the operator removed since is in no take
    need(shot_id not in (session.get('selections') or {}), f'{shot_id} has a take selected: no new take is made while it stands. To make another, the operator rejects the selected take first.')   # design/222, the second critic's point 3
    card = ready_card(session, shot_id, take_price())
    need(card['missing'] != ['the rendered guide'],   # release 4: only the video is awaited: said plainly; no take is ever sent without the whole video
         render_line(shot_id, g) + f' No take is sent without it: send this again when `vw guide status --shot {shot_id}` says it is ready.')
    need(card['ready'], 'Not ready to shoot; still missing: ' + ', '.join(card['missing']) + '.')
    need(str(quote or '').strip(), "A take is paid for on the operator's word: give their words (--quote).")
    render, still = g['render'], card['still']
    camera = digest(VS.load_json(store, g['key'])['camera'])
    open_job = conn.execute("select id from vw2_jobs where run_id=%s and stage='visuals' and unit=%s and provider='video' and status in ('queued','running','submitted','submission_unknown','storage_pending')",
                            (run['id'], shot_id)).fetchone()
    if open_job:
        raise Problem(409, 'JOB_OPEN', 'A take for this shot is still open; wait, recover or resolve it first.', job_id=str(open_job['id']))
    prompt = card['prompt']
    same_id = same_of(render['sha256'], still['sha256'], prompt, VS.shot_print(plan, shot_id))
    was_id = same_of(render['sha256'], still['sha256'], prompt.replace(MOVE_NEW, MOVE_WAS), VS.shot_print(plan, shot_id))   # a take sent before 0.158.0 carried the older take sentence: still the same request
    before = [t for t in g.get('takes') or [] if t.get('same') in (same_id, was_id)]
    if before and not same:
        was = next((j for j in VS.take_jobs(conn, run, shot_id) if str(j['id']) == str(before[-1].get('job_id'))), None)
        failed = bool(was and was['status'] in ('failed', 'cancelled'))
        need(again and failed, 'Nothing changed since the last take of this shot: the same request is never sent twice. Change the guide, the still or the words (one thing), or cut the shot.'
             if not failed else 'The last take could not be made at the provider. To send the same request once more, the operator says so: `vw guide shoot --again --quote "…"`.')
        need(len(before) < 2, 'This request was already sent twice; change the guide, the still or the words.')
    seconds = int(g['seconds'])
    VS.check_cap(conn, run, session, seconds * take_price(), f'a {seconds} s take')
    gen = video_generators.guide_for(film.frame(run, video=True))
    fps = float(session['source']['fps'])
    record = {'contract': 'videowizard-guide-take-v1', 'kind': 'guide', 'run_id': str(run['id']), 'shot_id': shot_id, 'plan_digest': digest(plan), 'shot_print': VS.shot_print(plan, shot_id), 'attempt': len(g.get('takes') or []) + 1,
              'guide': {'key': render['guide_key'], 'sha256': render['sha256'], 'seconds': seconds, 'scene_sha256': g['sha256']},
              'start_image': {'reference_id': still['id'], 'sha256': still['sha256'], 'key': still['key'], 'mime_type': 'image/png', 'width': still.get('width'), 'height': still.get('height')},
              'prompt': g['take_prompt']['prompt'], 'effective_prompt': prompt, 'provider': gen['provider'], 'model': gen['model'], 'aspect_ratio': gen['aspect_ratio'], 'resolution': gen['resolution'],
              'duration_seconds': seconds, 'recipe': g.get('recipe'), **({'camera_move': g.get('camera_move') or ''} if g.get('camera_move') else {}),   # 2 Dec 2026: a take with the operator's camera move is sent without the layout video
              'placement': {'start_frame': shot['start_frame'], 'end_frame': shot['end_frame'], 'film_fps': session['source']['fps'],
                            'duration_seconds': str((shot['end_frame'] - shot['start_frame']) / fps), 'exact_seconds': (shot['end_frame'] - shot['start_frame']) / fps}}
    identity = VS.own_identity(record)
    k = VS.key(run, f'takes/{identity}.request.json')
    VS.save_json(store, k, record)
    session['preparations'][shot_id] = {'preparation_id': identity, 'key': k, 'guide': True}
    job_id = _queue(conn, run, shot_id, 'video', {'kind': 'take', 'preparation_id': identity, 'request_key': k, 'provider': gen['provider'], 'model': gen['model'], 'duration_seconds': seconds,
                                                  'resolution': gen['resolution'], 'plan_digest': record['plan_digest'], 'shot_print': record['shot_print']})   # release 1 of 27 Nov 2026, part B: its own shot's fingerprint; design/222: the page counts a take shot for another plan as "must be made again"
    g.setdefault('takes', []).append({'job_id': job_id, 'same': same_id, 'camera': camera, 'preparation_id': identity, 'quote': str(quote).strip(), 'by': user['id'], 'at': now()})
    VS.save_session(store, run, session)
    generations.add(conn, run['id'], shot_id, HOW, {'kind': 'take sent', 'job_id': job_id, 'model': gen['model'], 'seconds': seconds, 'prompt': prompt, 'guide_sha256': render['sha256'], 'still_sha256': still['sha256'],
                                                    'request_key': k, 'quote': str(quote).strip(), 'again': bool(before), 'by': user['id'], 'by_name': user.get('name') or ''})
    return {'shot_id': shot_id, 'job_id': job_id, 'seconds': seconds, 'model': gen['model'], 'next': 'The take is being made (one to three minutes). It is shown to the operator as it is, on the page, when every take is made, or at a quarter hour 15 minutes or more from now: `vw visuals status`.'}


# ---------- what the worker writes back (under the run's lock) ----------

def apply_result(session, job, status, result, error):
    """A finished guide job's result on the shot's entry; ignored when the scene changed meanwhile. Returns the entry for the record of generations, or None."""
    req = job['request']
    g = (session.get('guides') or {}).get(req.get('shot_id'))
    if not g or g.get('sha256') != req.get('sha256'):
        return None
    if req['kind'] == 'guide-render' and str(job['id']) != str((g.get('render') or {}).get('job_id')):   # S5: only the job the shot waits for (a scene sent again after another has the same hash)
        return None
    g['moved_at'] = now()   # phase 4 part D: a result that came back is the shot's newest mark (`pictures.stuck_of`)
    ok = status in ('ready', 'retained')
    if req['kind'] == 'guide-frames':
        g['frames'] = {'job_id': str(job['id']), 'status': 'ready' if ok else 'failed', **({'frames': result['frames'], 'strip_key': result['strip_key']} if ok else {'error': error})}
        return {'kind': 'check frames', 'ok': ok, **({'strip_key': result['strip_key']} if ok else {'error': error})}
    if req['kind'] == 'guide-frame1':   # release 4: the first frame alone: the still can be ordered; the video's own record is untouched
        r = g.setdefault('render', {})
        r.pop('frame1_error', None)
        r.update({k: result[k] for k in ('frame1_key', 'frame1_sha256', 'frame1_pixels') if k in result} if ok else {'frame1_error': error})
        return {'kind': 'first frame made', 'ok': ok, **({'frame1_key': result['frame1_key']} if ok else {'error': error})}
    if req['kind'] == 'guide-render':
        kept = {k: v for k, v in (g.get('render') or {}).items() if k in ('frame1_key', 'frame1_sha256', 'frame1_pixels', 'frame1_job_id')}   # a video that failed does not take the first frame with it
        g['render'] = {**kept, 'job_id': str(job['id']), 'status': 'ready' if ok else 'failed', **({k: result[k] for k in ('guide_key', 'sha256', 'bytes', 'frame1_key', 'frame1_sha256', 'render_seconds')} if ok else {'error': error}),
                       **({'frame1_pixels': result['frame1_pixels']} if ok and result.get('frame1_pixels') else {}),
                       **({'look': result['look']} if ok and result.get('look') else {})}   # layout B: the take's words say how the video looks
        return {'kind': 'guide rendered', 'ok': ok, **({'guide_key': result['guide_key'], 'sha256': result['sha256'], 'render_seconds': result['render_seconds']} if ok else {'error': error})}
    if req['kind'] == 'guide-still':
        s = next((s for s in g.get('stills') or [] if s['id'] == req['reference']['id']), None)
        if s is None or s.get('status') != 'generating':
            return None
        if ok:
            s.update(status='candidate', **{k: result.get(k) for k in ('key', 'sha256', 'bytes', 'width', 'height', 'overlay_key')}, cost=result.get('cost'))
        else:
            s.update(status='failed', error=error)
        return {'kind': 'still made', 'still_id': s['id'], 'ok': ok, **({'key': result.get('key'), 'sha256': result.get('sha256'), 'overlay_key': result.get('overlay_key')} if ok else {'error': error})}
    return None


def view(session, shot_id, url):
    """The guide of a shot for the page and the chat tool: where it stands and every picture to look at."""
    g = (session.get('guides') or {}).get(shot_id)
    if not g:
        return None
    frames, render = g.get('frames') or {}, g.get('render') or {}
    return {'sha256': g['sha256'], 'recipe': g.get('recipe'), 'seconds': g['seconds'], 'process_note': g.get('process_note'),
            'warnings': [r['message'] for r in g.get('checks') or [] if r['level'] == 'warn'], 'overrides': g.get('overrides') or [], 'cannot_see': G.BLIND,
            'frames': {'status': frames.get('status'), 'error': frames.get('error'), 'strip_url': url(frames.get('strip_key')) if frames.get('strip_key') else None,
                       'urls': [url(f['key']) for f in frames.get('frames') or []]},
            'verdicts': [{**{k: v.get(k) for k in ('round', 'pass', 'looks', 'notes', 'by_name')}, 'not_seen': unseen(v)} for v in g.get('verdicts') or []],   # T2.5
            'render': {'status': render.get('status'), 'error': render.get('error'), 'guide_url': url(render.get('guide_key')) if render.get('guide_key') else None,
                       'frame1_url': url(render.get('frame1_key')) if render.get('frame1_key') else None},
            'stills': [{'id': s['id'], 'status': s['status'], 'sha256': s.get('sha256'), 'error': s.get('error'), 'repair_of': s.get('repair_of'), 'prompt': s.get('prompt'),
                        'url': url(s['key']) if s.get('key') else None, 'overlay_url': url(s['overlay_key']) if s.get('overlay_key') else None,
                        'current': current(g, s)} for s in g.get('stills') or [] if s.get('status') != 'superseded'],
            'drawing': {k: (g.get('drawing') or {}).get(k) for k in ('status', 'sha256', 'changes', 'notes')},
            'take_prompt': (g.get('take_prompt') or {}).get('prompt'), 'card': {k: v for k, v in ready_card(session, shot_id, take_price()).items() if k in ('ready', 'missing', 'seconds', 'cost_inr', 'prompt', 'look_for')}}


def status(conn, store, run, outputs, shot_id):
    """Where a shot's guide stands, for the chat tool: the same view the page shows (keys in place of links), the files it can fetch, and what comes next."""
    session = VS.session_of(store, run, outputs)
    VS.guarded(lambda: VS.locate(store, session, shot_id))
    v = view(session, shot_id, lambda k: k)
    if v is None:
        return {'shot_id': shot_id, 'guide': None, 'next': f'No guide yet: write the scene description and send it, `vw guide scene --shot {shot_id} --file work/guide/{shot_id}/scene.json`.'}
    g = session['guides'][shot_id]
    names = (['strip'] + [f"check-{f['n']:04d}" for f in (g.get('frames') or {}).get('frames') or []] if (g.get('frames') or {}).get('status') == 'ready' else []) \
        + (['frame1'] if (g.get('render') or {}).get('frame1_key') else []) + (['guide'] if (g.get('render') or {}).get('status') == 'ready' else []) \
        + [n for s in g.get('stills') or [] if s.get('key') for n in (['still-' + s['id']] + (['overlay-' + s['id']] if s.get('overlay_key') else []))]
    names += ['drawing-' + x['id'] for x in (g.get('drawing') or {}).get('views') or []]
    f, r, card = v['frames'], v['render'], v['card']
    if f['status'] != 'ready':
        nxt = 'The check frames failed: ' + str(f['error']) if f['status'] == 'failed' else 'The check frames are being rendered; ask again in a minute.'
    elif held(g):   # release 2, the critic's point 2: the same as the next-step line: held, the operator is asked
        nxt = (f"The check of this scene failed for the third time in a row ({'; '.join(x['look'] for x in v['verdicts'][-1]['looks'] or [] if not x.get('pass'))}): the shot is held and the operator "
               'is asked in the chat (`vw visuals next`); send no new scene of it until they answer.')
    elif v['verdicts'] and not v['verdicts'][-1]['pass'] and not accepted(g):   # release 1: a scene that has its verdict is not checked again: it changes first
        nxt = f"The check of this scene failed ({'; '.join(x['look'] for x in v['verdicts'][-1]['looks'] or [] if not x.get('pass'))}): change the scene (every failed look in one edit; check it first with `vw guide scene --check`) and send it again (`vw guide scene --shot {shot_id} --file …`)."
    elif not v['verdicts']:
        nxt = f'A fresh vw-guide-check helper looks at the check frames (`vw guide frames --shot {shot_id}`) and gives its verdict (`vw guide verdict`).'
    elif not r['frame1_url']:   # release 4: the first frame is what the still waits for (until then: the whole render)
        nxt = render_line(shot_id, g)
    elif card['ready']:
        nxt = SHOOT_KEPT.format(name=shot_id, shot=shot_id, seconds=card['seconds'], inr=card['cost_inr']) if carried_still(g) else (f"Everything for the take is ready ({card['seconds']} s, about {card['cost_inr']:.0f} rupees). The server orders it on the operator's approval of the picture: "   # phase 4 part B
               f"run `vw visuals next`. When they approved the picture and said not yet, on their word: `vw guide shoot --shot {shot_id} --quote \"…\"`.")
    else:   # release 4: the first frame is ready: the still goes on while the video renders; the two are said apart
        rest = [m for m in card['missing'] if m != 'the rendered guide']
        ordered = any(current(g, s) and s.get('status') in ('generating', 'candidate', 'approved') for s in g.get('stills') or [])
        nxt = ' '.join(x for x in ((KEPT_LINE.format(shot=shot_id) if carried_still(g) else ''), (f'First frame ready: the still can be ordered (`vw guide still --shot {shot_id} --file …`).' if not ordered
                                    else 'Still missing before the take: ' + ', '.join(rest) + '.' if rest
                                    else 'Everything else for the take is ready: the server orders the take when the layout video is ready (`vw visuals next`).'), render_line(shot_id, g)) if x)
    nxt += unseen_line((g.get('verdicts') or [None])[-1])   # T2.5: the same looks the page line shows
    d = g.get('drawing') or {}
    if d.get('status') == 'rejected' and d.get('sha256') == g.get('sha256'):   # a correction of the older way (until 25 Nov 2026): the scene changes first, whatever else is ready
        nxt = CORRECTED.format(shot=shot_id, words=(d.get('verdict') or {}).get('notes'))
    return {'shot_id': shot_id, 'guide': v, 'files': names, 'next': nxt}


def file(store, run, outputs, shot_id, name):
    """One picture (or the guide video) of a shot's guide, for the chat tool to save and look at."""
    import base64
    session = VS.session_of(store, run, outputs)
    g = entry_of(session, shot_id)
    frames, render = g.get('frames') or {}, g.get('render') or {}
    keys = {'strip': (frames.get('strip_key'), 'image/jpeg', 'jpg'), 'frame1': (render.get('frame1_key'), 'image/png', 'png'), 'guide': (render.get('guide_key'), 'video/mp4', 'mp4')}
    keys.update({f"check-{f['n']:04d}": (f['key'], 'image/png', 'png') for f in frames.get('frames') or []})
    keys.update({'drawing-' + v['id']: (v['labelled_key'], 'image/png', 'png') for v in (g.get('drawing') or {}).get('views') or []})   # design/200: the operator's sheets of the shot's drawing
    for s in g.get('stills') or []:
        keys['still-' + s['id']] = (s.get('key'), 'image/png', 'png')
        keys['overlay-' + s['id']] = (s.get('overlay_key'), 'image/jpeg', 'jpg')
    k, mime, ext = keys.get(name) or (None, None, None)
    need(k, f'{name} is not a file of this guide yet (`vw guide status --shot {shot_id}` lists them).')
    return {'name': name, 'file': f'{name}.{ext}', 'mime': mime, 'base64': base64.b64encode(store.get(k)).decode()}


# ---------- the older way, retired by name (SK, 12 Nov 2026: no switch; each step deletes the part it replaces) ----------

TAKE_RETIRED = ('The picture-to-video take (a start picture, an end picture and a motion text) is retired. An AI video shot is made from a guide: load the vw:guide skill, '
                'then `vw guide scene --shot S --file work/guide/S/scene.json`.')
START_PICTURE_RETIRED = ('A start picture composed from words is retired for an AI video shot. Its still is made from the guide\'s first frame: '
                         '`vw guide still --shot S --file …` as soon as that first frame is rendered (the vw:guide skill).')   # release 4 (until then: "after the guide is rendered")


def older_take_retired(*_):
    raise Problem(410, 'RETIRED', TAKE_RETIRED)


def older_start_picture_retired(store, run, outputs, body):
    """A keyframe asked for an AI video shot is the older way's start (or end) picture: refused by name. Every other picture is untouched."""
    if body.get('kind') != 'keyframe' or not body.get('shot_id'):
        return
    session = VS.session_of(store, run, outputs)
    try:
        shot = VS.locate(store, session, body['shot_id'])[3]
    except ValueError:
        return   # the picture's own gates answer an unknown shot
    if route_of(shot) == 'video':
        raise Problem(410, 'RETIRED', START_PICTURE_RETIRED)


# ---------- when a take is wrong (design/223, SK 22 Nov 2026) ----------
# The operator says what is wrong, in plain words; the assistant chooses the route of the correction (`corrections.RULE`, `corrections.send`); there is
# no limit on rounds. The older way is retired by name: a cause named for a rejected take (still, guide, words, model), "change one thing", at most two
# takes from one camera and the ladder after them (design/35 rows 321, 322).

CAUSE_RETIRED = ('Naming a cause for a rejected take is retired (design/223). The operator says what is wrong with a take, and you choose the route of its '
                 'correction: `vw guide corrections` gives the rule, the frames and the pictures; then `vw guide correct --shot S --file work/guide/S/correction.json`.')
ORDER_RETIRED = ('"Make another" and its withdrawal are retired (design/223). To withdraw a correction the operator asked for: '
                 '`vw guide correct --shot S --withdraw --reason "<their words>"`.')


def cause_retired(*_):
    raise Problem(410, 'RETIRED', CAUSE_RETIRED)


def order_retired(*_):
    raise Problem(410, 'RETIRED', ORDER_RETIRED)
