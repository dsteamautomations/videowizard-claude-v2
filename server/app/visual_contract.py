"""Combined visual planning. Positions belong to the set, never to the camera."""
import math
import re
from contextvars import ContextVar
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from . import still_push
from .planning.digest import digest


class Model(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)


class Rule(Model):
    id: str = Field(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')
    statement: str = Field(min_length=1, max_length=4000)
    scope: str = Field(min_length=1, max_length=1000)
    source: str = Field(min_length=1, max_length=2000)


class GraphicStyle(Model):   # design/89 C2: one graphic style per film, approved once
    palette: str = Field(min_length=1, max_length=1000)
    line_weight: str = Field(min_length=1, max_length=300)
    labels: str = Field(min_length=1, max_length=500)
    background: str = Field(min_length=1, max_length=500)
    frame_fill: str = Field(min_length=1, max_length=500)


class Foundation(Model):
    treatment: str = Field(min_length=1, max_length=16000)
    appearance: str = Field(min_length=1, max_length=8000)
    world: list[Rule] = Field(default_factory=list, max_length=100)
    exclusions: list[Rule] = Field(default_factory=list, max_length=100)
    specifications: list[Rule] = Field(default_factory=list, max_length=100)
    production_constraints: list[Rule] = Field(default_factory=list, max_length=100)
    editing_constraints: list[Rule] = Field(default_factory=list, max_length=100)
    graphic_style: GraphicStyle | None = None
    studio_background: str = Field(default='', max_length=1000)   # design/91 N9: why this film may show a subject on a plain background; empty: never


class Element(Model):
    id: str = Field(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')
    name: str = Field(min_length=1, max_length=200)
    kind: Literal['person', 'object', 'place', 'graphic', 'animal', 'material', 'process', 'technique']   # design/91 N6: a material or a process; design/111 F14: a way of doing (pointing, plastering)
    identity: Literal['exact', 'representative']
    requirements: str = Field(min_length=1, max_length=4000)
    required_views: list[str] = Field(default_factory=list, max_length=20)
    size: list['Dimension'] = Field(default_factory=list, max_length=20)   # design/103 A5: real size, each with its source and status, never invented
    material_spec: 'MaterialSpec | None' = None   # design/111 F10
    description: str = Field(default='', max_length=3000)   # design/111 F16: a person's fixed layer (face, build, age, skin, hair), in every prompt; design/207: the clothes belong to the scene's outfit
    signs_of_use: list['SignOfUse'] = Field(default_factory=list, max_length=30)   # design/111 F18: a place's traces of use; design/233: nothing asks for them, the field is kept for stored plans
    staged_clean: str = Field(default='', max_length=1000)   # design/124-b item 4: why this place is shown clean and unused (a handover, a showroom); then no signs of use
    speaker: bool = False   # design/207 (SK, 16 Nov 2026): only marks a real, named person; the footage-only rule is gone and the field stays so stored plans load (was design/124-b decision (c))


class Position(Model):
    landmark_id: str = Field(min_length=1, max_length=80)
    relation: str = Field(min_length=1, max_length=1000)
    amount: float | None = None   # design/110 F2: the measured distance from the landmark, in a unit the picture shows
    unit: str = Field(default='', max_length=40)   # paces, body-lengths, hands, a doorway


class Heading(Model):   # design/110 F6: which way the front points, against a landmark and a frame edge, and the side toward the camera
    landmark_id: str = Field(min_length=1, max_length=80)
    edge: Literal['left', 'right', 'top', 'bottom', 'toward camera', 'away from camera']
    camera_side: str = Field(min_length=1, max_length=200)


class Gaze(Model):   # design/111 F7: where the eyes are, per state
    target: str = Field(min_length=1, max_length=80)        # a landmark id or an element id
    head_turn: str = Field(min_length=1, max_length=200)   # 'toward the gate, about 45°'
    mouth: str = Field(min_length=1, max_length=200)       # 'closed smile'


class ObjectInFrame(Model):   # design/110 F4: a movable thing in the frame, counted and placed
    element_id: str = Field(min_length=1, max_length=80)
    count: int = Field(ge=0)
    place: Position


class State(Model):
    position: Position
    facing: Heading | str   # design/110 F6: a heading on a video shot's subject (the check requires it there); the old free words still load for a still's subject
    pose: str = Field(min_length=1, max_length=2000)
    holding: list[str] = Field(default_factory=list, max_length=20)
    progress: str = Field(min_length=1, max_length=2000)
    objects: list[ObjectInFrame] = Field(default_factory=list, max_length=30)   # design/110 F4
    gaze: Gaze | None = None   # design/111 F7: a person's eye line, head turn and mouth


class Beat(Model):
    id: str = Field(min_length=1, max_length=80)
    start_frame: int = Field(ge=0)
    end_frame: int = Field(gt=0)
    action: str = Field(min_length=1, max_length=3000)
    target: str = Field(min_length=1, max_length=1000)
    path: str = Field(min_length=1, max_length=2000)
    result: str = Field(min_length=1, max_length=2000)
    start: State
    end: State
    min_s: float = Field(default=0, ge=0)   # design/91 N2: the realistic minimum time for this action, from the facts of the process
    done: str = Field(default='', max_length=3000)   # design/110 F1: the action in the past tense ('set the third cup on the tray beside the second'); the server never invents verb forms


class PushTo(Model):   # 2 Dec 2026 (still_push.py): where a still's strong push-in ends, in per cent of the picture from its top left
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)


class Subject(Model):
    element_id: str = Field(min_length=1, max_length=80)
    role: Literal['primary', 'secondary', 'background']
    screen_position: str = Field(min_length=1, max_length=1000)
    start: State
    end: State
    behaviour: Literal['acts', 'holds']
    hold_reason: str = Field(default='', max_length=2000)
    beats: list[Beat] = Field(default_factory=list, max_length=100)
    continuity_note: str = Field(default='', max_length=3000)


class GraphicState(Model):
    """design/65: one state of a graphic sequence, an approved still; the states play as a build with holds and dissolves."""
    what_appears: str = Field(min_length=1, max_length=2000)
    hold_s: float = Field(gt=0)
    words: str = Field(default='', max_length=500)   # design/89 C3: the words this state illustrates; it starts on them


class Dimension(Model):   # design/89 D1, D3
    part: str = Field(min_length=1, max_length=200)
    measure: str = Field(min_length=1, max_length=200)
    value: float | int | None = None
    unit: str = Field(default='', max_length=40)
    source: str = Field(default='', max_length=1000)   # the client's material, the footage (clip and time), a standard's URL, an approved picture
    status: Literal['confirmed', 'measured', 'unknown', 'proposed']   # design/149 B10: proposed = recalled from a named standard, awaiting the operator's word; never past the check
    tried: str = Field(default='', max_length=1000)   # design/106 D3: for an unknown size, the sources tried and why each failed


class DrawingSpec(Model):   # design/89 D1: the parts, the sizes with their sources, the relationships that must hold
    parts: list[str] = Field(default_factory=list, max_length=40)
    dimensions: list[Dimension] = Field(default_factory=list, max_length=60)
    relationships: list[str] = Field(default_factory=list, max_length=30)
    label: str = Field(default='', max_length=200)
    proportions: list[str] = Field(default_factory=list, max_length=20)   # design/106 D2: the ratios that matter, always, even on an illustrative drawing
    illustrative: bool = False   # design/111 F19; design/207 (SK, 16 Nov 2026): true when a size is unknown, or when the drawing is not drawn to scale; the four-sources test is gone
    view: Literal['', 'cutaway', 'plan', 'side', 'elevation'] = ''   # design/111 F19: which view the drawing is; a section defaults to cutaway
    view_reason: str = Field(default='', max_length=500)


class MaterialSpec(DrawingSpec):   # design/111 F10: one measured spec per repeating material, made like a drawing spec, approved once, pasted into every prompt
    laid: str = Field(min_length=1, max_length=500)       # how the unit is laid ('on edge, header ends to the camera')
    joint: str = Field(default='', max_length=200)        # the joint in words ('10 mm mortar joints'); the number is a dimension too
    pattern: str = Field(min_length=1, max_length=1000)   # what alternates with what, how courses offset
    not_this: list[str] = Field(default_factory=list, max_length=40)   # design/111 F12: the common wrong forms, 'none of these'


class VisualFact(Model):   # design/91 N6: how something real looks and is done, with its source; an unknown fact is never invented
    id: str = Field(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')
    about: str = Field(default='', max_length=80)   # the element it describes
    looks: str = Field(min_length=1, max_length=1000)
    how: str = Field(default='', max_length=1000)
    setting: str = Field(default='', max_length=500)
    tools: str = Field(default='', max_length=500)
    source: str = Field(default='', max_length=1000)   # the client's material, the footage (clip and time), a web source on the operator's yes, an approved picture
    status: Literal['confirmed', 'observed', 'unknown']


class Change(Model):   # design/91 N1: what differs between a take's start and end picture, and the beat that causes it
    what: str = Field(min_length=1, max_length=500)
    beat_id: str = Field(min_length=1, max_length=80)


class PropEnd(Model):   # design/110 F5: where the action leaves a tool
    where: Literal['in_hand', 'set_down', 'carried_out']
    position: Position | None = None
    cause: str = Field(default='', max_length=500)


class Prop(Model):   # design/110 F5: a held tool or prop, a named thing of the shot like a person
    element_id: str = Field(min_length=1, max_length=80)
    holder: str = Field(min_length=1, max_length=80)
    start: Position
    end: PropEnd


class SignOfUse(Model):   # design/111 F18: a trace of work or living at one of the place's landmarks
    what: str = Field(min_length=1, max_length=300)
    landmark_id: str = Field(min_length=1, max_length=80)


class Group(Model):   # design/111 F17: several of a kind in frame, all alike for a reason or no two alike with a trait each
    kind: str = Field(min_length=1, max_length=80)   # an element id, or the frame's own word (workers, people, cows)
    count: int = Field(ge=2)
    mode: Literal['same', 'different', 'varied']   # design/207 (SK, 16 Nov 2026): varied is retired and refused by name in the check (use different); the word stays so the refusal can say so
    reason: str = Field(default='', max_length=500)   # same: why they are alike
    items: list[str] = Field(default_factory=list, max_length=100)   # different: one trait each (was 30: with `varied` retired a group of 40 could not be planned)


GROUP_WORDS = re.compile(r'\b(people|workers|labourers|villagers|onlookers|bystanders|crowd|men|women|children|boys|girls|cows|goats|chickens|dogs|animals)\b', re.I)


Num = float | int


class DrawnAction(Model):   # design/113 E1: keyed to a second of the shot or a word of its narration
    kind: Literal['appear', 'build', 'move', 'highlight', 'fade']
    ids: list[str] = Field(min_length=1, max_length=100)
    at_s: Num | None = None
    word: str = Field(default='', max_length=80)
    every_s: Num = 0.5           # build: the gap between one shape and the next
    path: list[list[Num]] = Field(default_factory=list, max_length=50)   # move
    seconds: Num = 1             # move, highlight, fade
    color: str = Field(default='', pattern=r'^(#[0-9A-Fa-f]{6})?$')   # design/139 R3: highlight; chosen per drawing to stand out


class SvgScene(Model):   # design/117 P2: the scene is one SVG file (data, never code), uploaded apart from the plan and named here by its hash
    sha256: str = Field(pattern=r'^[0-9a-f]{64}$')
    actions: list[DrawnAction] = Field(default_factory=list, max_length=100)


class MotionCue(Model):   # design/130: an element of the HyperFrames project that appears at a second of the shot or a word of its narration
    selector: str = Field(pattern=r'^#[A-Za-z][A-Za-z0-9_-]*$')
    at_s: Num | None = None
    word: str = Field(default='', max_length=80)


class MotionScene(Model):   # design/130: the shot's HyperFrames project, uploaded apart from the plan and named here by its hash
    sha256: str | None = Field(default=None, pattern=r'^[0-9a-f]{64}$')   # design/221 (the critic's A1): labels and cues go in with the plan; the server binds the project that passes its fact check
    labels: list[str] = Field(default_factory=list, max_length=20)   # every text the viewer reads, word for word; the server finds each in the project
    cues: list[MotionCue] = Field(default_factory=list, max_length=50)


HEX = re.compile(r'^#[0-9A-Fa-f]{6}$')
FIGURE = re.compile(r'\d')
SIZE = re.compile(r'\d(?:[\d,.]*\d)?\s*(?:°|(?:mm|cm|km|m|kg|g|t|ft|feet|foot|inch(?:es)?|metres?|meters?|millimetres?|centimetres?|kilometres?|kilograms?|grams?|tonnes?|degrees?)\b)', re.I)


def sizes_without_spec(shot):
    """SK, 2 Dec 2026 (allowed routes, answer 2): a motion graphics shot whose claims give a size (a number with a unit of measure) and that has
    no drawing spec: a warning the operator answers, not a refusal."""
    return shot.visual_type == 'drawn' and shot.drawing_spec is None and any(SIZE.search(c) for c in shot.claims)


def _dim_key(d):
    return f'{d.part} {d.measure}'.strip().lower() if hasattr(d, 'part') else f"{d.get('part', '')} {d.get('measure', '')}".strip().lower()


def motion_needs(shot, seconds):
    """design/130: a motion shot keys every cue inside the shot (a second within it or a word of its narration); one scene kind per shot."""
    label = f'shot {shot.id}'
    need(shot.scene_svg is None or shot.scene_motion is None, f"{label}: a drawn shot has scene_svg or scene_motion, not both (the film's drawn route decides which).")
    if shot.scene_motion is None:
        return
    words = ' '.join(_tokens(shot.narration))
    for n, c in enumerate(shot.scene_motion.cues, 1):
        need((c.at_s is not None) != bool(c.word.strip()), f'{label}: cue {n} ({c.selector}): give at_s or word, one of the two.')
        if c.at_s is not None and seconds is not None:
            need(0 <= c.at_s <= seconds + 0.04, f'{label}: cue {n} ({c.selector}) is at {float(c.at_s):.1f} s, past the end of {shot.id} ({seconds:.1f} s).')
        if c.word.strip():
            need(' '.join(_tokens(c.word)) in words, f"{label}: cue {n} ({c.selector}): the word '{c.word}' is not in the narration of {shot.id}.")
    for l in shot.scene_motion.labels:
        need(l.strip() and len(l) <= 120, f'{label}: a label is one to 120 characters.')


def svg_needs(shot, seconds, new_film=False):
    """design/117 P2: a drawn shot names its uploaded scene and keys every action inside the shot; the spec is required when the shot carries figures
    (a claim with a number), and its sizes are checked against the scene's text at render, when the file is read."""
    label = f'shot {shot.id}'
    # SK, 2 Dec 2026 (allowed routes, answer 2): a number alone (a counter, a price, a date) no longer needs a spec; a size does, as the warning
    # spec_for_sizes raised by the plan (sizes_without_spec). Retired: any digit in the claims refused the shot without a drawing_spec.
    if shot.scene_svg is None:   # design/124 C2: named at plan time; the scene comes after the picture search, and `draw` refuses without it
        return
    words = ' '.join(_tokens(shot.narration))
    for n, a in enumerate(shot.scene_svg.actions, 1):
        need((a.at_s is not None) != bool(a.word.strip()), f'{label}: action {n}: give at_s or word, one of the two.')
        if a.at_s is not None and seconds is not None:
            need(0 <= a.at_s <= seconds + 0.04, f'{label}: action {n} is at {float(a.at_s):.1f} s, past the end of {shot.id} ({seconds:.1f} s).')
        if a.word.strip():
            need(' '.join(_tokens(a.word)) in words, f"{label}: action {n}: the word '{a.word}' is not in the narration of {shot.id}.")
        need(a.kind != 'move' or len(a.path) >= 2, f'{label}: action {n}: move needs a path of two points or more.')
        need(a.kind != 'highlight' or a.color or not new_film, f'{label}: action {n}: a highlight names its colour (highlight_color, as color "#RRGGBB"): '
                                                                      'one that stands out against the background and everything else in the frame, the brand colours where they do (design/139 R3).')


class WarningAnswer(Model):   # design/124 Change 7: the answer to one warning of the check, kept out of the purpose and out of every picture request
    kind: str = Field(min_length=1, max_length=80)
    answer: str = Field(min_length=1, max_length=1000)


class ClaimOut(Model):   # design/89 C1: a claim spoken over a graphic and left out on purpose
    claim: str = Field(min_length=1, max_length=500)
    reason: str = Field(min_length=1, max_length=1000)


class Shot(Model):
    title: str = Field(default="", max_length=160)
    id: str = Field(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')
    start_frame: int = Field(ge=0)
    end_frame: int = Field(gt=0)
    visual_type: Literal['image', 'video', 'diagram', 'animation', 'drawn', 'footage']   # design/113: drawn, a graphic the server renders from a declarative scene; design/124-b item 1: footage, a clip stretch or a footage frame
    graphic_kind: Literal['diagram', 'chart', 'map', 'title', 'text', 'icon'] = 'diagram'   # design/96 J2: what a graphic is checked for; leader lines only on a diagram. SK, 2 Dec 2026 (decision 4): icon, a shot that shows icons, in the film's one icon style
    narration: str = Field(max_length=12000)
    purpose: str = Field(min_length=1, max_length=4000)
    relation: Literal['illustration', 'explanation', 'evocation', 'counterpoint', 'anticipation', 'bridge', 'context']
    framing: str = Field(min_length=1, max_length=2000)
    camera: str = Field(min_length=1, max_length=2000)
    camera_move_quote: str = Field(default='', max_length=300)   # 2 Dec 2026 (the camera leeway): the operator's own words asking for the move in camera_move; with them an AI-video shot's move is taken, with a warning
    camera_move: str = Field(default='', max_length=200)   # on an AI-video shot: empty or a no-move word (correction 1), or since 30 Dec 2026 (row 666) one move in plain words on a shot with no people (video_move_problem)
    end_state_exact: bool = False   # design/112 S1: the take ends on an exact end image; otherwise the start image and the motion alone
    focus: str = Field(min_length=1, max_length=2000)
    subjects: list[Subject] = Field(default_factory=list, max_length=100)
    element_ids: list[str] = Field(default_factory=list, max_length=100)
    information_progression: str = Field(default='', max_length=4000)
    appearance: str = Field(default='', max_length=2000)
    production_method: str = Field(default='', max_length=1500)
    review_notes: str = Field(default='', max_length=4000)
    states: list[GraphicState] = Field(default_factory=list, max_length=12)   # design/65: an animation shot is two to four states (validate_plan says so in words)
    motion: Literal['push_in', 'push_out', 'pan_left', 'pan_right', 'none'] = 'push_in'   # design/89 B2: a still or a graphic moves 5 % across its shot
    motion_reason: str = Field(default='', max_length=1000)   # why a still stays frozen (`none`)
    push_to: PushTo | None = None   # 2 Dec 2026 (still_push.py): the place of the main subject, where a strong push-in ends; none: the centre
    carries_text: bool = False   # design/112 K2, K4: the still shows words (a label, a title, a caption): push_in only, placed whole, never cropped or panned
    scene_svg: SvgScene | None = None   # design/117 P2 (design/113 E1 was the primitive scene)
    scene_motion: MotionScene | None = None   # design/130: the HyperFrames project of a drawn shot on a motion film
    camera_flow: Literal['', 'fixed', 'step_closer', 'pull_back', 'pan_along', 'follow', 'slow_push_in'] = ''   # design/221 section 10: a drawn shot's one camera flow (film.CAMERA); empty is fixed
    supplied: str = Field(default='', max_length=200)   # SK, 23 Nov 2026 (no footage, release 3): the operator's own picture this still shot shows, by its path in the run folder (in/<name>)
    return_of: str = Field(default='', max_length=80)         # design/89 H7: the earlier shot whose subject this one shows again, reimagined
    differs_by: str = Field(default='', max_length=1000)      # what is different: angle, distance, moment
    claims: list[str] = Field(default_factory=list, max_length=10)   # design/89 C1: the claims spoken over a graphic, one must line each
    claims_left_out: list[ClaimOut] = Field(default_factory=list, max_length=10)
    drawing_spec: DrawingSpec | None = None   # design/89 D1: a technical drawing of a real object
    changes: list[Change] = Field(default_factory=list, max_length=20)   # design/91 N1: a video shot's change list
    props: list[Prop] = Field(default_factory=list, max_length=20)   # design/110 F5
    allows: list[str] = Field(default_factory=list, max_length=10)   # design/111 F12: a named exception to an element's not-this list, in this shot only (a jali in a wall)
    face_in_frame: bool = True   # design/111 F7: false for a view from behind or hands in close; then no eye line is asked
    fixed: list[str] = Field(default_factory=list, max_length=3)   # design/111 F8: three landmark ids that must not change between the start and the end
    compare_to: str = Field(default='', max_length=80)   # design/111 F15: the thing in frame the subject's size is read against, when size is the message
    groups: list[Group] = Field(default_factory=list, max_length=20)   # design/111 F17
    fact_ids: list[str] = Field(default_factory=list, max_length=20)   # design/91 N6: the facts this shot rests on
    descriptors: list[str] = Field(default_factory=list, max_length=10)   # design/91 N8: the narration's descriptive words about the subject
    evidence: str = Field(default='', max_length=1000)   # design/91 N17: how the picture shows its claims (a test, a table, the result)
    depicts: str = Field(default='', max_length=500)   # design/91 N10: what a graphic shows, in the subject's own form or as a labelled contrast
    carries_over: list[str] = Field(default_factory=list, max_length=10)   # design/91 N14: what the step before left, still visible
    message: str = Field(default='', max_length=500)   # design/91 N11: the message this shot carries
    adds: str = Field(default='', max_length=500)   # what it adds when it carries a message shown before
    transition_in: Literal['', 'cut', 'dissolve', 'match'] = ''   # design/91 N16: chosen, with a reason; empty: the default (a dissolve at graphics, else a cut)
    transition_out: Literal['', 'cut', 'dissolve', 'match'] = ''   # only on a gap's last shot: into the footage after the gap
    transition_reason: str = Field(default='', max_length=500)
    size: Literal['', 'EWS', 'WS', 'MWS', 'MS', 'MCU', 'CU', 'ECU'] = ''   # design/103 A3: the footage analysis's own words
    recipe: Literal['', 'walker', 'one_action_close', 'transfer_close', 'other'] = ''   # integration step E: the kind of an AI video shot; design/207 (SK, 16 Nov 2026): other, a kind not tried here yet, taken with one plain warning
    size_reason: str = Field(default='', max_length=500)   # a stated reveal or repeat
    camera_reason: str = Field(default='', max_length=1000)   # design/103 A4: what the viewer should feel or read, and why this camera gives it
    claim: Literal['', 'visible', 'invisible'] = ''   # design/103 G2: a claim a camera could film, or one it cannot
    warning_answers: list[WarningAnswer] = Field(default_factory=list, max_length=60)   # design/124 Change 7


class Landmark(Model):
    id: str = Field(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')
    description: str = Field(min_length=1, max_length=3000)


class Scene(Model):
    title: str = Field(default="", max_length=160)
    id: str = Field(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')
    purpose: str = Field(min_length=1, max_length=4000)
    location_time: str = Field(min_length=1, max_length=3000)
    layout: str = Field(min_length=1, max_length=6000)
    landmarks: list[Landmark] = Field(default_factory=list, max_length=100)
    boundary_continuity: str = Field(min_length=1, max_length=4000)
    shots: list[Shot] = Field(min_length=1, max_length=100)
    activity_level: Literal['', 'quiet', 'normal', 'busy'] = ''   # design/91 N4: from the narration and the brief
    ambient: str = Field(default='', max_length=1000)   # design/101 M1: what moves around the action in a take, or 'still'
    light: str = Field(default='', max_length=1000)   # design/103 A1: the sources against the landmarks, the main one, hard or soft, colour, strength
    air: str = Field(default='', max_length=500)   # design/103 A2: what hangs in the air, lit by that light, or 'clean'
    outfit: dict[str, str] = Field(default_factory=dict)   # design/111 F16: person element id -> the garment colours of this scene
    time_jump: str = Field(default='', max_length=500)   # design/111 F16; design/207 (SK, 16 Nov 2026): what changed in time when the colours change from the scene before (later the same day, another day, another season, years later), from the script or the scene's own time
    period: str = Field(default='', max_length=60)   # SK, 23 Nov 2026 (no footage, release 2): the period of the scene, as the Direction's looks name it; '' on a film of one period
    continues_footage: bool = False   # design/124-b item 11: the scene continues the place of the footage beside the gap, which is its wider view


class SourceCandidate(Model):
    media_id: str = Field(min_length=1, max_length=100)
    source_name: str = Field(min_length=1, max_length=300)
    start_s: float = Field(ge=0)
    end_s: float = Field(gt=0)
    use: Literal['clip', 'still_in_film', 'generation_reference']
    evidence: str = Field(min_length=1, max_length=2000)
    inspected: bool = False


class Choice(Model):
    id: str = Field(min_length=1, max_length=80, pattern=r'^[A-Za-z0-9_-]+$')
    title: str = Field(min_length=1, max_length=160)
    formats: list[Literal['footage', 'frame_grab', 'ai_image', 'ai_video', 'diagram', 'graphic_overlay']] = Field(min_length=1, max_length=6)
    description: str = Field(min_length=1, max_length=4000)
    why: str = Field(min_length=1, max_length=2000)
    tradeoff: str = Field(min_length=1, max_length=2000)
    source_strategy: str = Field(min_length=1, max_length=3000)
    candidates: list[SourceCandidate] = Field(default_factory=list, max_length=30)
    scenes: list[Scene] = Field(min_length=1, max_length=100)


class Gap(Model):
    title: str = Field(default="", max_length=160)
    gap_id: str = Field(min_length=1, max_length=200)
    intent: str = Field(min_length=1, max_length=6000)
    treatment_fit: str = Field(min_length=1, max_length=4000)
    scenes: list[Scene] = Field(default_factory=list, max_length=100)
    choices: list[Choice] = Field(default_factory=list, max_length=2)
    recommended_choice: str = Field(default='', max_length=80)
    decision_reason: str = Field(default='', max_length=3000)
    source_strategy: str = Field(default='', max_length=3000)
    candidates: list[SourceCandidate] = Field(default_factory=list, max_length=30)


class ImageOut(Model):   # SK, 23 Nov 2026 (release 3): a picture the operator gave that the plan does not show, and why
    file: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=1, max_length=500)


class Plan(Model):
    images_not_used: list[ImageOut] = Field(default_factory=list, max_length=200)
    sequence_overview: str = Field(default='', max_length=12000)
    sequence_rules: list[Rule] = Field(default_factory=list, max_length=100)
    foundation: Foundation
    elements: list[Element] = Field(default_factory=list, max_length=500)
    gaps: list[Gap] = Field(default_factory=list, max_length=500)
    open_questions: list[str] = Field(default_factory=list, max_length=50)
    visual_facts: list[VisualFact] = Field(default_factory=list, max_length=100)   # design/91 N6
    # Ticket 128 (row 636): at the top of the plan, so no gap's digest reads it and no accepted gap is asked again.
    corner_note_off: str = Field(default='', max_length=300, description="The operator's own words that this film shows no corner note (\"illustrative, not to scale\") on its drawings. "
                                 'Set only on their ruling, word for word; leave it out otherwise. The label and `illustrative` of a drawing spec stay as they are.')


def _dimension_needs(label, dims, research=True):
    """design/106 D3, D6: an unknown size names what was tried and carries no number; a known one names its source.
    research=False (design/124 C2): a spec's tried sources are checked at spec approval (spec_research_needs), after the picture search."""
    for d in dims:
        need(d.status != 'proposed', f'{label}: {d.part} {d.measure} is proposed ({d.source or "no source named"}): put it to the operator in the missing-facts list and record their answer '
                                     '(confirmed, source "the operator confirmed <standard>"; or unknown) before the check.')   # design/149 B10 (SK, 3 Nov 2026)
        need(not research or d.status != 'unknown' or d.tried.strip(), f'{label}: {d.part} {d.measure} is unknown: record the sources tried and why each failed (tried): '
             'the client material, `measure` on footage frames, a standard or a maker figure, an approved picture.')
        need(d.status != 'unknown' or d.value is None, f'{label}: {d.part} {d.measure} is unknown; an unknown number is never invented: leave its value empty.')
        need(d.status == 'unknown' or d.source.strip(), f'{label}: {d.part} {d.measure} is {d.status}: give its source (the client, the footage, a standard).')


def _illustrative_needs(label, spec):
    """design/111 F19; design/207 (SK, 16 Nov 2026): a drawing with an unknown size is 'illustrative' (it carries "not to scale"). A drawing that is
    simply not drawn to scale may say so too, with every size known. An unknown size still says what was tried (_dimension_needs)."""
    if any(d.status == 'unknown' for d in spec.dimensions):
        need(spec.illustrative, f'{label}: a size is unknown: set illustrative true; the drawing then carries "not to scale" and shows no figure for that size.')


def spec_research_needs(label, spec, real_thing=False):
    """design/124 C2: the research a drawing or material spec needs before approval: every unknown size says what was tried, illustrative set whenever a size is unknown.
    design/221 row 4: real_thing (a diagram shot that names an object or a material of the plan): at least one proportion or one known size."""
    _dimension_needs(label, spec.dimensions)
    _illustrative_needs(label, spec)
    need(not real_thing or spec.proportions or any(d.status != 'unknown' and d.value is not None for d in spec.dimensions),
         f'{label}: this diagram draws a real thing of the plan, and its spec has no proportion and no known size. Add the proportions that matter '
         '(proportions, for example "a box about 3 : 2 : 1") or one known size with its source.')


def _research_warning(label, spec, **where):
    """design/124 C2: in the plan a spec's sizes may still wait for their research (after the picture search): warned, refused at spec approval."""
    try:
        _plain(lambda: spec_research_needs(label, spec))
    except ValueError as e:
        return [{**where, 'kind': 'spec_unresearched', 'message': f'{e} (refused when the spec is approved; the research comes after the picture search)'}]
    return []


def _plain(fn):
    """design/148 A1: run a check with need() raising at once, for a refusal this caller turns into a warning; nothing is recorded."""
    token = _COLLECT.set(None)
    try:
        return fn()
    finally:
        _COLLECT.reset(token)


NO_SPEC_WORDS = re.compile(r'\b(label|title|caption|chart|timeline|calendar|icon|icons)\b', re.I)   # defect 35: a graphic that is no drawing of a real object
VAGUE_PLACE = re.compile(r'(?:(?:at|in|to|on)\s+)?(?:the\s+)?(?:centre|center|middle|nearby|near|closer|further|beside|next to|close by)', re.I)   # design/110 F2


TECHNIQUE_VERBS = {'pointing': r'point(s|ed|ing)?', 'plastering': r'plaster(s|ed|ing)?', 'planing': r'plan(e|es|ed|ing)', 'rendering': r'render(s|ed|ing)?', 'curing': r'cur(e|es|ed|ing)',
                   'welding': r'weld(s|ed|ing)?', 'soldering': r'solder(s|ed|ing)?', 'grouting': r'grout(s|ed|ing)?', 'painting': r'paint(s|ed|ing)?', 'sanding': r'sand(s|ed|ing)',
                   'polishing': r'polish(es|ed|ing)?', 'chiselling': r'chisel(s|led|ling)?', 'sawing': r'saw(s|ed|ing)', 'drilling': r'drill(s|ed|ing)?', 'stitching': r'stitch(es|ed|ing)?',
                   'weaving': r'weav(e|es|ing)|wove|woven', 'kneading': r'knead(s|ed|ing)?', 'moulding': r'mould(s|ed|ing)?', 'thatching': r'thatch(es|ed|ing)?', 'tying': r'tie(s|d)?|tying'}   # design/111 F14
NOUN_BEFORE = {'the', 'a', 'an', 'his', 'her', 'their', 'its', 'in'}
SIZE_WORDS = re.compile(r'\b(small|smaller|smallest|large|larger|largest|big|bigger|biggest|thin|thinner|thick|thicker|shorter|tall|taller|heavy|heavier|tiny|huge|mini|compact|narrow|narrower|wide|wider)\b', re.I)   # design/111 F15; design/124-b item 6: light, lighter, less, fewer, short dropped
SMALL_LIFE = re.compile(r'\b(breath\w*|chew\w*|blink\w*|nod\w*|head|hands?|fingers?|tail|ears?|shifts?|sways?)\b', re.I)   # design/124-b item 3
GAZE_CAMERA = 'camera'   # design/124-b item 17
NEGATED = re.compile(r'(?:\bno|\bwithout|\bempty of|\bbefore the)\s+(?:\w+\s+)?$', re.I)   # design/124-b item 9
NAMED_BACKGROUND_MAX = 10   # design/207 (SK, 16 Nov 2026): up to ten background people are named, each with their own description; was CROWD = 3 (design/124-b decision (a))
LOOK_WORDS = re.compile(r'\b(look|looks|gaze|glance|expression|eyes|smile)\b', re.I)   # design/111 F7's words; design/207 (SK, 16 Nov 2026): a shot about a look is framed close


OUTFIT_GARMENTS = re.compile(r'\b(shirt|kurta|t-?shirt|blouse|saree|sari|dupatta|salwar|kameez|dress|frock|skirt|trousers?|pants|jeans|shorts|lungi|dhoti|veshti|mundu|'
                             r'jacket|coat|vest|waistcoat|sweater|cardigan|hoodie|apron|overalls?|uniform|cap|hat|helmet|turban|scarf|towel|sandals?|slippers?|chappals?|'
                             r'shoes?|boots?|gloves?|belt|tie|suit|gown|robe)\b', re.I)   # design/149 B2: garments, not their parts (a sleeve in a framing note is not a garment)
OUTFIT_COLOURS = re.compile(r'\b(white|black|grey|gray|red|blue|green|yellow|orange|brown|beige|cream|khaki|navy|maroon|pink|purple|violet|olive|tan|teal|'
                            r'turquoise|saffron|mustard|rust|ochre|indigo|golden?|silver|dark|light|pale|faded|bright|striped|checked|plain|printed)\b', re.I)


def outfit_key(text):
    """design/149 B2: the garments and colours an outfit line names; empty when it names none of the listed words."""
    words = re.findall(r'[A-Za-z-]+', str(text or '').lower())
    return tuple(w for w in words if OUTFIT_GARMENTS.fullmatch(w) or OUTFIT_COLOURS.fullmatch(w))


def same_outfit(a, b):
    """The same clothes when the garment and colour words match as sets; when either line names none, the words themselves must match (strict where unsure)."""
    ka, kb = outfit_key(a), outfit_key(b)
    if ka and kb:
        return set(ka) == set(kb)
    return str(a or '').strip().lower() == str(b or '').strip().lower()


STATED_FIGURE = re.compile(r'(\d+(?:[.,]\d+)?)\s*(kg\s*/\s*cm\s*[²2]|n\s*/\s*mm\s*[²2]|mpa|kn|kg|mm|cm|m|km|%|percent|per\s*cent|storeys?|stories|floors?|litres?|liters?|l|tonnes?|tons?|hours?|days?|years?)\b', re.I)


def _unit_key(u):
    u = re.sub(r'\s+', '', str(u or '').lower()).replace('²', '2')
    return {'percent': '%', 'storey': 'storeys', 'story': 'storeys', 'stories': 'storeys', 'floor': 'floors', 'liter': 'l', 'litre': 'l', 'liters': 'l', 'litres': 'l',
            'ton': 'tonnes', 'tons': 'tonnes', 'tonne': 'tonnes'}.get(u, u)


RECALLED = 'the operator confirmed'   # design/149 B10: the source prefix of a size the operator confirmed from a recalled standard


def _recalled_on_screen_needs(shot):
    """design/149 B10 (SK, 3 Nov 2026): a size confirmed on the operator's word from a recalled standard may shape a drawing; written on screen as a number it needs
    the script, the client's document or a web check. The labels are the texts the viewer reads (MotionScene.labels)."""
    labels = ' '.join((shot.scene_motion.labels if shot.scene_motion else []) or [])
    for d in (shot.drawing_spec.dimensions if shot.drawing_spec else []):
        if d.status == 'confirmed' and d.source.strip().lower().startswith(RECALLED) and d.value is not None and re.search(r'(?<![\d.])' + re.escape(f'{d.value:g}') + r'(?![\d])', labels):
            need(False, f"shot {shot.id}: {d.part} {d.measure} {d.value:g} {d.unit} is confirmed on the operator's word from a recalled standard ({d.source}) and is written on screen: "
                        "a figure the viewer reads needs the script, the client's document or a web check as its source; or take the number off the drawing.")


def _stated_figure_needs(shot, spec):
    """design/149 B6 (SK, 3 Nov 2026): a figure the shot's narration or claims state, in a unit a spec dimension carries, is confirmed from the script; marking it unknown is refused."""
    stated = {}
    for m in STATED_FIGURE.finditer(' '.join([shot.narration] + list(shot.claims))):
        stated.setdefault(_unit_key(m.group(2)), m.group(0).strip())
    for d in spec.dimensions:
        if d.status == 'unknown' and _unit_key(d.unit) in stated:
            need(False, f"shot {shot.id}: the narration states {stated[_unit_key(d.unit)]}: the spec's {d.part} {d.measure} is confirmed from the script, not unknown.")


CONTAINER = re.compile(r'\b(?:in|inside|into|from|out of)\s+(?:a|an|the|his|her|their)\s+([a-z][a-z-]+)\b', re.I)   # design/149 B9: "in the basket", "from a pan"
SCENERY = {'yard', 'room', 'kitchen', 'house', 'field', 'street', 'lane', 'site', 'shed', 'workshop', 'corner', 'middle', 'centre', 'center', 'background', 'foreground', 'frame',
           'shade', 'sun', 'light', 'distance', 'air', 'ground', 'floor', 'doorway', 'door', 'window', 'wall', 'hand', 'hands', 'arm', 'arms', 'lap', 'left', 'right',
           'palm', 'fist', 'grip', 'shoulder', 'crook', 'elbow'}   # places and the body ("in his left", "in the crook of her arm"): not containers; VW-18's plan read against it before the deploy


def container_warnings(shot, elements, landmarks):
    """design/149 B9: a start position that reads 'in the basket' names a thing that carries another; when no element of the shot and no landmark of the scene is that thing, a warning."""
    known = ' '.join([e.id + ' ' + e.name for e in elements if e.id in shot.element_ids] + [l.id + ' ' + l.description for l in landmarks]).lower()
    out, seen = [], set()
    starts = [s.start.position.relation for s in shot.subjects] + [p.start.relation for p in shot.props]
    for text in starts:
        for m in CONTAINER.finditer(str(text or '')):
            noun = m.group(1).lower()
            if noun in SCENERY or noun in seen or noun.rstrip('s') in known or noun in known:
                continue
            seen.add(noun)
            out.append({'shot_id': shot.id, 'kind': 'container_unnamed', 'message': f"shot {shot.id}: '{m.group(0)}': the {noun} carries it: name it as a prop with its end "
                                                                                     f"(set down where, or carried out by whom), or say it is scenery"})
    return out


def technique_words(text):
    """design/111 F14: the techniques a beat's words name, in order of appearance, each once."""
    found = []
    words = [m.group(0).lower() for m in re.finditer(r'[A-Za-z]+', str(text or ''))]
    for i, w in enumerate(words):
        if i and words[i - 1] in NOUN_BEFORE or (w.startswith('point') and words[i + 1:i + 2] in (['at'], ['to'])):   # design/124-b item 5: a noun (the drill, his tie) or a gesture (points at)
            continue
        for name, pat in TECHNIQUE_VERBS.items():
            if re.fullmatch(pat, w) and name not in found:
                found.append(name)
    return found


def _differs(a, b):   # design/124 C2: the state fields two states disagree on
    return ', '.join(k for k in type(a).model_fields if getattr(a, k) != getattr(b, k))


# The critic's point 9 (19 Nov 2026): a move is the camera's only in a sentence whose subject is the camera or the view (CAMERA_SUBJECT), or when the
# words are a camera term whatever the subject (the *_BARE lists): "the lid tilts up" and "a pan on the stove" are the things, not the camera.
# ponytail: word lists, a warning only; a thing named "frame" or "shot" that moves in its own sentence is flagged too.
CAMERA_SUBJECT = re.compile(r'\b(?:camera|view|frame|shot|we)\b', re.I)
CLOSER_BARE = r'push(?:es|ed|ing)?[- ]in(?:to)?|zoom(?:s|ed|ing)?[- ](?:in|out)(?:to)?|doll(?:y|ies|ying)|aerial\s+(?:push|descent)|drone\s+(?:fl(?:y|ies|ying)|push|descends?)'
SIDEWAYS_BARE = r'orbit(?:s|ed|ing)?|tracking\s+shot|truck(?:s|ed|ing)?\s+(?:left|right)|(?:lateral|sideways)\s+track'   # correction 1 (VW-26): its plans' own wording
CAMERA_CLOSER = (re.compile(rf'\b(?:{CLOSER_BARE})\b', re.I),
                 re.compile(rf'\b(?:{CLOSER_BARE}|zoom(?:s|ed|ing)?|pull(?:s|ed|ing)?[- ]back|punch(?:es|ing)?[- ]in|mov(?:es?|ed|ing)\s+(?:slowly\s+)?(?:closer|in|back|away|forward|towards?|straight|sideways|along)|drift(?:s|ed|ing)?|widen(?:s|ed|ing)?)\b', re.I))   # B1.8 (3 Dec 2026, VW-28): "the shot widens"
CAMERA_SIDEWAYS = (re.compile(rf'\b(?:{SIDEWAYS_BARE})\b', re.I),
                   re.compile(rf'\b(?:{SIDEWAYS_BARE}|pan(?:s|ned)?\s+(?:slowly\s+)?(?:along|across|left|right|up|down|over|to|from|with)|pans|panned|panning|'
                              r'track(?:s|ed|ing)?\s+(?:along|across|with|past|left|right)|tilt(?:s|ed|ing)?\s+(?:up|down)|whip(?:s|ping)?\s+(?:to|pan)|glid(?:es?|ed|ing))\b', re.I))   # B1.8: "the camera glides", the refusal's own word for a sideways move


def camera_words(shot):
    """Fix set M1 (19 Nov 2026): the words of a drawn shot that ask for a camera move its camera_flow does not allow, else '': a fixed flow (none
    named is fixed) allows none; a flow that scales the picture allows no sideways move; Pan along allows no move closer or back.
    Correction 1 (VW-26, 1 Dec 2026): read on an AI-video shot too, whose camera is one fixed position (it names no flow, so no move is allowed)."""
    flow = shot.get('camera_flow') or 'fixed'
    text = '. '.join(str(shot.get(k) or '') for k in ('depicts', 'purpose', 'message', 'framing', 'information_progression', 'camera', 'camera_move', 'production_method'))
    for sentence in re.split(r'[.;!?\n]+', text):
        for no, (bare, moved) in (('pan_along', CAMERA_SIDEWAYS), ('step_closer pull_back follow slow_push_in', CAMERA_CLOSER)):
            m = None if flow in no.split() else (moved if CAMERA_SUBJECT.search(sentence) else bare).search(sentence)
            if m:
                return m.group(0)
    return ''


NO_MOVE = re.compile(r"^\s*(none|no(\s+camera)?\s+move(ment)?|static|still|fixed|locked(?:[- ]off)?|on a tripod|held still)\b", re.I)   # correction 1 (VW-26, 1 Dec 2026)


CAMERA_CIRCLES = re.compile(r'\b(orbit\w*|circl\w+|arc(?:s|ed|ing)?\s+around|360)\b', re.I)   # 2 Dec 2026: refused on AI video, with or without the operator's words


# Camera moves on AI video (SK, 30 Dec 2026; design/35 row 666). Read on the `camera_move` field only, never on a shot's other words.
# D3: "steady, no shake", "without tilting", "with no visible camera shake": over the clause, up to a joining word ("no shake while tilting up" tilts); "bin no 4" negates nothing. (Before: 12 characters.)
MOVE_NEGATED = re.compile(r"(\b(no|not|never|without)\b(?!\.?\s*\d)|n't)(?:(?!\b(?:while|and|then|but|as)\b)[^.;,])*$", re.I)
CAMERA_FAST = re.compile(r'\b(180(?:[- ]degrees?)?\s+(?:swing|turn|arc)|fpv|div(?:e|es|ed|ing)|dolly[- ]zoom|vertigo|whip[- ]?(?:pan|zoom)\w*|crash[- ]zoom|snap[- ]zoom|hand[- ]?held|shak(?:e|es|en|y|ing))\b', re.I)
CAMERA_FOCUS = re.compile(r'\b(rack(?:s|ed|ing)?[- ]focus|focus[- ]pull\w*|pull(?:s|ed|ing)?[- ]focus)\b', re.I)
CAMERA_GEAR = re.compile(r'\b(drone|crane|jib|doll(?:y|ies)|gimbal|tripod|steadicam|camera[- ]rig)s?\b', re.I)
TILT_ENDS = re.compile(r'\bfrom\b(?!\s+(?:one|a)\s+fixed\s+(?:spot|position|place)\b)[^.;,]*?\b(?:(?:up|down)\s+to\b|to\s+(?:the|a|an|its|his|her|their)\b)', re.I)   # R6: "from the door up to the roof"; never "from one fixed spot tilt up to reveal the roof"
TILT_WORKS = 'slow, even vertical tilt upward from one fixed spot, gradually angling higher to reveal what lies above the starting frame'
GEAR_PLAIN = {'drone': 'high elevated view gliding slowly backward and gently higher', 'dolly': 'slow forward camera glide', 'crane': 'the camera rises straight up', 'jib': 'the camera lowers straight down',
              'gimbal': 'slow sideways glide to the right', 'steadicam': 'slow forward camera glide', 'tripod': 'gentle pan left from one fixed spot', 'camera rig': 'slow forward camera glide'}
HIGH_VIEW = re.compile(r"\b(high|elevated|aerial|overhead|bird'?s[- ]eye)\b", re.I)
AERIAL_LINE = re.compile(r'\b(?:and\s+)?gently\s+(?:higher|lower)\b', re.I)   # D5: from a high view, back and gently higher (or forward and gently lower) is one line of travel
MOVE_AXES = (   # D5: the three directions, by word, for a move the operator asked for and for two shots that move against each other. ponytail: plain word lists; a move nobody asked for is not read by them (PROVEN)
    ('sideways', re.compile(r'\b(pan(?:s|ned|ning)?|truck(?:s|ed|ing)?\s+(?:slowly\s+)?(?:left|right|sideways)|track(?:s|ed|ing)?\s+(?:slowly\s+)?(?:left|right|along|across|past|sideways)|tracking\s+shot|(?:lateral|sideways)\s+track|'
                            r'(?:side|sideways)\s+glide|(?:glid|slid|mov)(?:es?|ing)\s+(?:\w+\s+){0,2}(?:left|right|sideways)|glide\s+(?:\w+\s+){0,2}(?:left|right|sideways))\b', re.I)),
    ('vertical', re.compile(r'\b(tilt(?:s|ed|ing)?|pedestal(?:s|ing)?|ris(?:es?|ing)|lift(?:s|ed|ing)?|lower(?:s|ed|ing)|(?:gently|slowly|and|then)\s+(?:higher|lower))\b', re.I)),
    ('depth', re.compile(r'\b(push(?:es|ed|ing)?|pull(?:s|ed|ing)?|forwards?|backwards?|closer|zoom(?:s|ed|ing)?)\b', re.I)))
THING = ' If the word names a thing in the picture, leave the thing out of camera_move: write only what the camera does.'
MOVE_MIN_S, MOVE_SHORT_S = 1.5, 2.5   # R4, P2.2 (D7): judged at the plan check, from the shot's place in the film

# D1: a move nobody asked for must be, as a WHOLE, this closed grammar: the camera, manner words, ONE move, tails. Nothing is searched for:
# any other word (a thing's name, a second clause, a fast or circling word) and the text is not one of the seven. (Before: word lists searched in free text.)
_M = r'(?:(?:slow|slowly|gentle|gently|smooth|smoothly|steady|steadily|very|a|an|even) )*'
_LR = r'(?:(?:to the )?(?:left|right)|(?:from )?left to right|(?:from )?right to left)'
_HIGH = r'(?:a |an |the )?(?:high elevated|high|elevated|aerial) (?:view|angle|position|vantage)'
_GLIDE = r'(?:glide|glides|gliding|move|moves|moving)'
_AERIAL = rf'(?:{_GLIDE}|pull|pulls|pulling) {_M}'   # a move back only from a high view
# The independent check of 30 Dec 2026: a tail that names a way follows only its own move ("at most a quarter closer" a forward move, "what lies above" a
# tilt up, "from one fixed spot" a pan or a tilt, "lens not turning" no pan, "without tilting" and "lens level" no tilt). (Before: every tail after every move.)
_SPOT, _LEVEL, _NO_TURN, _NO_TILT = 'from one fixed spot', 'lens level', '(?:the )?lens not turning|without turning', 'without tilting|without turning or tilting'
_CLOSER = '(?:ending )?at most a quarter closer'


def _tails(*own):
    return rf'(?: (?:steady no shake|in one direction|at an even speed|from {_HIGH}{"".join("|" + t for t in own)}))*'


def _reveal(higher, above):
    return rf'(?:gradually angling {higher} to reveal|revealing) what lies {above} the (?:starting )?frame'


_MOVE = (rf'(?:forward (?:camera )?glide|(?:push|pushes|pushing) {_M}in|{_GLIDE} {_M}(?:forward|closer)){_tails(_LEVEL, _NO_TURN, _NO_TILT, _CLOSER)}'
         rf'|(?:(?:sideways|side) glide {_LR}|(?:glide|glides|gliding|slide|slides|sliding|truck|trucks|trucking|track|tracks|tracking) {_M}{_LR}'
         rf'|(?:rise|rises|rising) {_M}straight(?: up)?|(?:lower|lowers|lowering) {_M}straight(?: down)?|pedestal (?:up|down)|straight (?:rise|lowering)){_tails(_LEVEL, _NO_TURN, _NO_TILT)}')
_TURN = (rf'(?:pan|pans|panning) {_M}{_LR}{_tails(_SPOT, _LEVEL, "without tilting")}'
         rf'|(?:vertical )?(?:tilt|tilts|tilting) {_M}(?:(?:up|upward){_tails(_SPOT, _NO_TURN, _reveal("higher", "above"))}|(?:down|downward){_tails(_SPOT, _NO_TURN, _reveal("lower", "below"))})')


def _fly(high=''):
    back, forward = _tails(_LEVEL), _tails(_LEVEL, _CLOSER)
    return rf'(?:(?:back|backward)(?: and gently higher)?{back}{high and high + back}|forward and gently lower{forward}{high and high + forward})'


_CAM = rf'(?:the )?(?:camera )?{_M}'
PROVEN = re.compile(rf'(?:(?:from )?{_HIGH} )?{_CAM}(?:{_MOVE})|(?:{_SPOT} )?(?:(?:from )?{_HIGH} )?{_CAM}(?:{_TURN})|(?:from )?{_HIGH} {_CAM}{_AERIAL}{_fly()}|{_CAM}{_AERIAL}{_fly(" from " + _HIGH)}')
PROVEN_WORDS = ('slow forward glide', 'slow sideways glide left', 'slow sideways glide right', 'gentle pan left', 'gentle pan right', 'the camera rises straight up', 'the camera lowers straight down',
                'gentle tilt up', 'gentle tilt down', 'from a high elevated view, a glide backward and gently higher', 'from a high elevated view, a glide forward and gently lower')
# D6, as narrowed: a no-move word, then a comma, a semicolon, a colon or "then"; what follows is judged by `fixed_word_move`
FIXED_LEAD = re.compile(r'\s*(?:static|still|fixed|locked[- ]off|on a tripod)(?:\s+(?:camera|shot|spot|position|framing|view))?\s*(?:[,;:]\s*(?:then\s+)?|\s+then\s+)(?:it\s+)?', re.I)


def _said(pattern, text):
    """The first match of `pattern` that no "no / not / never / without" stands before (D3), else None."""
    return next((m for m in pattern.finditer(text) if not MOVE_NEGATED.search(text[:m.start()])), None)


def move_axes(cm):
    """D5: the directions a camera move names: sideways, vertical, depth. From a high view, "gently higher / lower" is part of the one line of travel."""
    cm = str(cm or '')
    text = AERIAL_LINE.sub(' ', cm) if HIGH_VIEW.search(cm) else cm
    return {name for name, words in MOVE_AXES if _said(words, text)}


def proven_move(cm):
    """D1: the whole text, without its punctuation, is one of the seven proven moves in the closed grammar `PROVEN`. A text that holds anything but
    letters, digits, spaces and plain punctuation, brackets among it (an arrow, a sign) is none of them: the raw text is what goes to the take."""
    cm = str(cm or '')
    return bool(re.fullmatch(r"""[A-Za-z0-9\s.,;:'"()-]*""", cm, re.A) and PROVEN.fullmatch(' '.join(re.findall(r'[a-z0-9]+', cm.lower()))))


def _no_move(cm):
    """The live 45859146 reading, word for word: empty, or a no-move word at the start and no camera move in the words. A text it reads as no move
    is a fixed camera in every session, whatever follows the no-move word."""
    return not cm or bool(NO_MOVE.match(cm) and not camera_words({'camera_move': cm}))


def fixed_word_move(shot_id, cm):
    """D6, as narrowed (30 Dec 2026): the refusal for a text whose words after the no-move word at its start are, as a whole, one of the seven proven
    moves ("Fixed spot, gentle pan left"), else ''. Where the text reads as no move the shot is made with a fixed camera, in every session, and only
    the plan check of a session of this release says this; where it reads as a move nobody asked for, this is its refusal."""
    cm = str(cm or '').strip()
    lead = FIXED_LEAD.match(cm)
    if not (lead and proven_move(cm[lead.end():])):
        return ''
    return (f"shot {shot_id} is AI video and its camera_move ({cm[:80]!r}) starts with a fixed-camera word, so the shot would be made with a fixed camera and the move "
            'written after it would be left out. To move the camera, write only the move, for example "slow pan left", and leave out the fixed word. '
            'For a fixed camera, leave camera_move empty.')


def move_rule(cm, treatment=False):
    """The rule of 30 Dec 2026 a camera move breaks, in plain words, else '' (R2's new words, R5, R6, R3). `treatment`: a line of free words, where only
    a fast, shaking or focus-pulling camera is looked for (gear and two directions would be found in what the people and things do)."""
    cm = str(cm or '')
    if _said(CAMERA_FAST, cm):
        return ('A fast or shaking camera move bends and smears the picture, so it is not made. '
                'Choose one slow, steady move in one direction (a forward glide, a sideways glide left or right, a gentle pan left or right, a straight rise, a gentle tilt up or down), or a fixed camera.' + ('' if treatment else THING))
    if _said(CAMERA_FOCUS, cm):
        return ('A change of focus during the shot is not made: the picture blurs and sharpens in pulses in the middle of the shot. '
                'Plan two shots instead: cut from a close shot of the detail to a wider shot.')
    if treatment:
        return ''
    gear = _said(CAMERA_GEAR, cm)
    if gear:
        word = next((k for k in GEAR_PLAIN if re.match(k[:4], gear.group(0), re.I)), 'dolly')   # by the reader that found it: "trİpod" is found, and its lower case is not "tripod"
        return (f'It names camera gear ("{gear.group(0)}"): the video model draws or copies the gear and its faults. Say what the camera does in plain words, '
                f'for example "{GEAR_PLAIN[word]}" in place of "{gear.group(0)}".' + THING)
    if _said(MOVE_AXES[1][1], cm) and re.search(r'\btilt', cm, re.I) and TILT_ENDS.search(cm):
        return (f'A tilt written from one part to another makes two pictures, and the take cuts from one to the other in the middle. Write it as: "{TILT_WORKS}" '
                '(or downward, to what lies below).')
    if len(move_axes(cm)) > 1:
        return ('Keep to one clean camera direction per shot. It names two (sideways, up or down, closer or back): choose one, or plan two shots. '
                'Only from a high elevated view may the camera glide backward and gently higher, or forward and gently lower.' + THING)
    return ''


def video_move_problem(shot_id, camera_move, quote='', people=False, strict=True):
    """The refusal for an AI-video shot's camera_move, else ''. Nothing is refused when camera_move is empty, or starts with a no-move word and names no move after it
    (`_no_move`, as on live 45859146: such a shot is a fixed camera in every session).
    Since 30 Dec 2026 (row 666): on a shot with no people the assistant may propose one of the seven proven moves (`proven_move`: the whole text, a closed
    grammar), and the operator may ask for any move (`quote`, their words). Refused whoever asks: a circling camera and a move on a shot with people (as before,
    in every session), and what `move_rule` names. `strict` False (D2, a visuals session begun before this release): what `move_rule` names is not refused on
    a move the operator asked for; the plan check warns instead (`camera_move_rule`).
    (Correction 1, 1 Dec 2026: every move refused. The camera leeway, 2 Dec 2026: taken only with the operator's words; only circling refused by name.)"""
    cm = str(camera_move or '').strip()
    if _no_move(cm):
        return ''
    if CAMERA_CIRCLES.search(cm):   # SK, 2 Dec 2026: "We can remove that circling camera for now. As we have not tested that yet"
        return (f"shot {shot_id} is AI video with a circling camera ({cm[:80]!r}): a camera that circles its subject is not tried yet and is not made. "
                'Choose a side glide left or right, a steady push-in or a static camera, or make it a still moved in the edit.')
    if people:   # R1: looked for before the operator's words; trial 1 of 2 Dec 2026: with the layout video the move is left out, and a shot with people needs its layout
        return (f"shot {shot_id} is AI video with people in it and a camera move ({cm[:80]!r}). The tool cannot make a camera move on a shot with people: "
                'such a shot is made from a box layout whose camera stands still, and the camera move would simply be left out. Keep the camera fixed: a slow zoom-in of up to 20 per cent can be '
                "added free when the film is put together (`vw assembly zoom`), and two people talking are shown as two fixed-camera shots, each over one person's shoulder, cut one after the other. "
                'Or make it a still picture that moves in the edit. Ask the operator which.')
    asked, rule = bool(str(quote or '').strip()), move_rule(cm)
    if rule and (strict or not asked):
        return f"shot {shot_id} is AI video with a camera move ({cm[:80]!r}). {rule}"
    if asked or proven_move(cm):   # the plan tells the operator (camera_move_trial, camera_move_proposed)
        return ''
    return fixed_word_move(shot_id, cm) or (
            f"shot {shot_id} is AI video with a camera move ({cm[:80]!r}) that is not one of the seven camera moves the assistant may propose on a shot with no people. "
            'The seven, with their directions, in the words to write: ' + '; '.join(f'"{w}"' for w in PROVEN_WORDS) + '. '
            '`camera_move` holds only what the camera does: what is seen belongs in the picture words. '
            'Or keep the camera fixed (camera_move empty), or make it a still (visual_type image) whose `motion` makes a gentle move in the edit (push_in, push_out, pan_left, pan_right; a still that carries words only push_in or none). '
            "Any other camera move needs the operator's own words: when the operator asked for this move, record their words in `camera_move_quote`.")


def video_move(shot, elements=None):
    """The camera move an AI-video shot is made with, else ''. A move the operator asked for in their own words (camera_move_quote), or one of the
    seven proven moves that breaks no rule (the assistant's proposal, 30 Dec 2026); on a shot with no people (still_push.shows_people), never a
    circling camera. The take is made from the still and the words alone, without the layout video (guide.effective_prompt, video_providers.build).
    The session is not known here: the operator's stored move of an older session is returned as it stands (D2)."""
    cm = str(shot.get('camera_move') or '').strip()
    ok = (shot.get('visual_type') == 'video' and not _no_move(cm) and not CAMERA_CIRCLES.search(cm) and not still_push.shows_people(elements, shot)
          and (str(shot.get('camera_move_quote') or '').strip() or (proven_move(cm) and not move_rule(cm))))
    return cm if ok else ''


def need(value, message):
    if not value:
        if _COLLECT.get() is not None:   # design/148 A1
            _COLLECT.get().append(message)
            raise _Collected(message)
        raise ValueError(message)


def unique(rows, key, label):
    values = [getattr(r, key) for r in rows]
    need(len(values) == len(set(values)), f'Duplicate {label} identity.')
    return set(values)


GRAPHIC_TYPES = ('diagram', 'animation')   # design/65: a diagram is a still, an animation a graphic sequence of stills; both are graphics for the pacing rules
STILL_TYPES = ('image', 'diagram')         # filled by one approved picture (`vw visuals still`)
MIN_STATE_S = 3                            # a state is read, not glanced
MIN_GRAPHIC_S = 3                          # a graphic shorter than this is warned
MIN_MOTION_S = 2                           # SK, 2 Dec 2026: a motion graphics beat (text arrives on its word)
ALL_ROUTES = ('still', 'graphic_sequence', 'drawn', 'video')   # film.ROUTES (kept here: the contract imports nothing from the film record)
STILL_MOVING_MAX_S = 4                     # design/89 B1 (SK, 23 Oct): a still that moves, at most 4 s
STILL_FROZEN_MAX_S = 3                     # a still marked motion none, at most 3 s
ROUTE_REASON = re.compile(r'\b(because|since|so that|needs? (?:the )?(?:motion|movement|moving))\b', re.I)   # design/112 K1: the purpose says why a short shot is not a moving still
STATE_MAX_S = 5                            # one state of a graphic, at most 5 s
GRAPHIC_BUILD_S = 4                        # a graphic on screen longer than this is a build of states or a drawn animation
FROZEN_SHARE = 0.10                        # design/89 B4 (SK): warn when frozen pictures pass 10 % of the film
PAUSE_GAP_S = 0.12                         # design/89 A3: a silence between words this long is a pause a cut may fall in
CUT_TOLERANCE_S = 0.3                      # a cut further than this from a pause is warned
WORD_TOLERANCE_S = 0.5                     # a picture that starts more than this after its words is warned
VIDEO_MIN_ON_SCREEN_S = 1   # integration step E (SK, 10 Nov 2026: cut shots): a shot may be one of several short cuts, each made at the take's 3 s and trimmed; under 1 s it is one picture. Was 2 (design/139 R9)
PEOPLE_NEAR_MAX = 4   # the method's rule 5: a default, not a proven limit; design/207 (SK, 16 Nov 2026): above it the operator is warned (people_many), nothing is refused


def _default_generator():
    """Integration step E: the limits of an AI video take are the guide take's (video_generators.GUIDE: 3 to 15 s, SK 10 Nov 2026), stated once."""
    from .video_generators import GUIDE
    return GUIDE


def route_of(shot):
    return 'footage' if shot['visual_type'] == 'footage' else 'video' if shot['visual_type'] == 'video' else 'graphic_sequence' if shot['visual_type'] == 'animation' else 'drawn' if shot['visual_type'] == 'drawn' else 'still'   # design/113


def take_seconds(seconds):
    """design/134 12: the seconds a take is generated at: the placed seconds rounded up to a whole second, at least the generator's minimum (as prepare_take)."""
    return max(_default_generator()['min_seconds'], math.ceil(round(seconds, 6)))


def routes(plan, fps=25):
    """design/65 B1: every shot is made in the pipeline. Counts and seconds per route (video takes, stills, graphic sequences), the seconds of
    graphics, and the images the plan will need: a start image per video shot and an end only where the shot's final state must be exact (design/112 S1),
    a start-only shot after an exact end starting on that end; one picture per still, one per state of a sequence."""
    out = {'video': 0, 'still': 0, 'graphic_sequence': 0, 'drawn': 0, 'footage': 0, 'seconds': {'video': 0.0, 'still': 0.0, 'graphic_sequence': 0.0, 'drawn': 0.0, 'footage': 0.0}, 'graphic_seconds': 0.0, 'images_estimated': 0,
           'still_moving': 0, 'still_frozen': 0}   # design/112 K3
    for gap in plan.get('gaps', []):
        scenes = gap.get('scenes') or []
        if gap.get('choices'):
            chosen = next((c for c in gap['choices'] if c['id'] == gap.get('recommended_choice')), gap['choices'][0])
            scenes = chosen['scenes']
        for scene in scenes:
            prev_exact = False   # design/112 S1: a start-only shot after an exact end starts on that end
            for shot in scene['shots']:
                kind = route_of(shot)
                seconds = (shot['end_frame'] - shot['start_frame']) / float(fps)
                out[kind] += 1
                out['seconds'][kind] = round(out['seconds'][kind] + seconds, 2)
                if kind == 'video':
                    out['video_take_seconds'] = out.get('video_take_seconds', 0) + take_seconds(seconds)   # design/134 12: what the takes cost
                if shot['visual_type'] in GRAPHIC_TYPES + ('drawn',):
                    out['graphic_seconds'] = round(out['graphic_seconds'] + seconds, 2)
                if kind == 'video':
                    out['images_estimated'] += 1   # integration step E: one still per AI video shot, made from its guide's first frame; no end picture, no shared start
                    prev_exact = False
                else:
                    prev_exact = False
                    if kind == 'still':   # design/112 K3
                        out['still_frozen' if (shot.get('motion') or 'push_in') == 'none' else 'still_moving'] += 1
                    if kind in ('drawn', 'footage'):   # design/113: rendered, no picture; design/124-b item 1: footage, none made
                        out['images_estimated'] -= 1
                    out['images_estimated'] += len(shot.get('states') or []) or 1 if kind == 'graphic_sequence' else 1
    return out


STOP_WORDS = {'the', 'a', 'an', 'and', 'or', 'of', 'to', 'in', 'on', 'is', 'are', 'it', 'its', 'with', 'for', 'by', 'as', 'at', 'this', 'that', 'be', 'than'}
MESSAGE_REPEAT, MESSAGE_REPEAT_NEXT = 0.6, 0.4   # design/91 N11: shared words between two messages; ponytail: word overlap, a meaning check if it misses


def _tokens(text):
    return re.findall(r"[a-z0-9']+", str(text or '').lower())


def timing_warnings(gap_id, shots, timing, fps):
    """design/89 A3: a cut falls in a pause, never inside a word; a shot's picture is on screen when its words are spoken."""
    words = (timing or {}).get('words') or []
    if not words or not fps or not shots:
        return []
    f, out = float(fps), []
    pauses = [(a['end_frame'] / f, b['start_frame'] / f) for a, b in zip(words, words[1:]) if (b['start_frame'] - a['end_frame']) / f >= PAUSE_GAP_S]
    for sh, nxt in zip(shots, shots[1:]):
        t = sh.end_frame / f
        inside = next((w for w in words if w['start_frame'] / f < t < w['end_frame'] / f), None)
        dist = min((0.0 if a <= t <= b else min(abs(t - a), abs(t - b)) for a, b in pauses), default=None)
        if inside or (dist is not None and dist > CUT_TOLERANCE_S):
            where = f"inside the word '{inside['text']}'" if inside else f'{dist:.1f} s from the nearest pause'
            out.append({'gap_id': gap_id, 'shot_id': nxt.id, 'kind': 'cut_off_pause', 'message': f'the cut from {sh.id} to {nxt.id} at {t:.1f} s falls {where}: move it into a pause between sentences or phrases'})
    flat = [(tok, w) for w in words for tok in _tokens(w['text'])]
    pos = 0   # each shot's words are found after the previous shot's words: the same phrase twice is two places
    for sh in shots:
        want = _tokens(sh.narration)[:3]
        i = next((k for k in range(pos, len(flat) - len(want) + 1) if [x[0] for x in flat[k:k + len(want)]] == want), None) if want else None
        state_start, at = sh.start_frame / f, pos if i is None else i   # design/89 C3: each state of a build starts on the words it illustrates
        for n, st in enumerate(sh.states, 1):
            sw = _tokens(st.words)[:3]
            k = next((x for x in range(at, len(flat) - len(sw) + 1) if [y[0] for y in flat[x:x + len(sw)]] == sw), None) if sw else None
            if k is not None:
                said = flat[k][1]['start_frame'] / f
                if abs(state_start - said) > WORD_TOLERANCE_S:
                    out.append({'gap_id': gap_id, 'shot_id': sh.id, 'kind': 'state_off_words', 'message': f"state {n} of shot {sh.id} starts at {state_start:.1f} s but its words ('{' '.join(sw)}…') "
                                                                                      f'are spoken at {said:.1f} s: change the holds so it appears on them'})
                at = k + len(sw)
            state_start += st.hold_s
        if i is None:
            pos = max(pos, at)
            continue
        pos = max(i + len(want), at)
        spoken = flat[i][1]['start_frame'] / f
        if spoken < sh.start_frame / f - WORD_TOLERANCE_S or spoken >= sh.end_frame / f:
            out.append({'gap_id': gap_id, 'shot_id': sh.id, 'kind': 'words_off_picture', 'message': f"shot {sh.id}: its words ('{' '.join(want)}…') are spoken at {spoken:.1f} s but the shot runs "
                                                                                         f'{sh.start_frame / f:.1f}–{sh.end_frame / f:.1f} s: start the picture on or just before its words'})
    return out


class _Collected(ValueError):
    """design/148 A1: an item's first failure, recorded by need(); the item is skipped and the next one checked."""


_COLLECT = ContextVar('vw2_plan_errors', default=None)   # the list while validate_plan runs, None elsewhere (need() then raises at once, as before)


def _raise_all(errors):
    exc = ValueError(errors[0] if len(errors) == 1 else f'{len(errors)} things to fix:\n' + '\n'.join(f'{i}. {m}' for i, m in enumerate(errors, 1)))
    exc.errors = list(errors)
    raise exc


def _raise_collected():
    if _COLLECT.get():
        _raise_all(_COLLECT.get())


def _nearest(wanted, ids):   # design/148 A5: an id that differs only in case is named, never accepted (the lookups downstream are exact)
    near = next((s for s in ids if s != wanted and s.lower() == wanted.lower()), None)
    return f' Did you mean {near}?' if near else ''


def _shape_errors(exc, document):
    """design/148 A4: Pydantic's errors as one sentence per object: where, its id when it has one, the missing fields or the message."""
    by = {}
    for err in exc.errors():
        loc = [str(x) for x in err['loc']]
        by.setdefault(tuple(loc[:-1]), []).append((err['type'], loc[-1] if loc else '', err['msg']))
    lines = []
    for path, items in by.items():
        node = document
        for part in path:
            try:
                node = node[int(part)] if part.isdigit() else node[part]
            except (KeyError, IndexError, TypeError, ValueError):
                node = None
                break
        where = ''.join(f'[{part}]' if part.isdigit() else ('.' if i else '') + part for i, part in enumerate(path)) or 'the plan'
        name = f" {node['id']}" if isinstance(node, dict) and isinstance(node.get('id'), str) else ''
        missing = [f for t, f, _ in items if t == 'missing']
        other = [f'{f}: {m}' if f else m for t, f, m in items if t != 'missing']
        parts = ([f"missing {', '.join(missing)}"] if missing else []) + other
        lines.append(f"{where}{name}: {'; '.join(parts)}.")
    return lines


def validate_plan(*args, **kwargs):
    """design/148 A1: the collector lives for one call; whatever leaves this function, need() is back to raising at once."""
    token = _COLLECT.set([])
    try:
        return _validate_plan(*args, **kwargs)
    finally:
        _COLLECT.reset(token)


def _validate_plan(document, source_gaps, fps=None, film_frames=None, frozen_limit=FROZEN_SHARE, footage=True, drawn_in_run=True, labels_drawn=False, new_film=False, routes=None, camera_rules=True):   # design/130: labels_drawn on a motion film
    """footage: the film has footage (design/124-b item 13: without it, no warning advises a frame from the footage).
    camera_rules: the camera-move rules of 30 Dec 2026 refuse (a visuals session begun on that release or later); False: they warn (D2)."""
    flagged = [str(e.get('id') or '?') for e in (document.get('elements') or []) if isinstance(e, dict) and e.get('repeating')]   # design/149 B3 (design/35: the retired way, refused by name)
    if flagged:
        _raise_all([f"`repeating` is retired (design/149): a thing built from identical units is `kind: material`; remove the flag from {', '.join(flagged)}."])
    if any(isinstance(e, dict) and 'repeating' in e for e in document.get('elements') or []):   # a plan the server stored before design/149 carries `repeating: false` on every element (model_dump): dropped, never refused
        document = {**document, 'elements': [{k: v for k, v in e.items() if k != 'repeating'} if isinstance(e, dict) else e for e in document['elements']]}
    try:
        plan = Plan.model_validate(document)
    except ValidationError as exc:   # design/148 A4: one line per object, in the tool's voice
        _raise_all(_shape_errors(exc, document))
    spec_warnings = []   # design/124 C2
    elements = unique(plan.elements, 'id', 'element')
    for e in plan.elements:   # review 27 Oct: an element's sizes (design/103 A5) are checked like a drawing spec's
        try:
            _dimension_needs(f'element {e.id}', e.size)
            need(not e.speaker or e.kind == 'person', f'element {e.id}: speaker marks a real, named person; {e.id} is a {e.kind}.')   # design/124-b decision (c); design/207
            if e.kind == 'material' and e.material_spec is not None:   # design/111 F10; design/207 (SK, 16 Nov 2026): unit sizes are asked only of a material laid as repeating units (it has a material_spec); a liquid or a loose material has none
                need(not e.size, f'element {e.id}: its sizes live in its material_spec, not in size.')
                _dimension_needs(f'material spec of {e.id}', e.material_spec.dimensions, research=False)
                spec_warnings += _research_warning(f'material spec of {e.id}', e.material_spec, element_id=e.id)   # design/111 F19; design/124 C2: refused at approval
                need(e.material_spec.dimensions, f'material spec of {e.id}: give the unit sizes (length, width, height) with their sources.')
                need(e.material_spec.proportions, f'material spec of {e.id}: give the proportions that matter.')
            elif e.kind == 'material' and e.requirements.strip(' .').lower() in ('', e.name.strip(' .').lower()):
                # ponytail: design/207 (SK, 16 Nov 2026): the amount is free words in requirements, so the only test is that they say more than the name; a word test for an amount if bricks slip through
                spec_warnings.append({'element_id': e.id, 'kind': 'material_bare', 'message': f'element {e.id} is a material with no unit sizes: say how much of it is used or how much of the surface it covers '
                                      '(requirements), or give its unit sizes (material_spec) if it is laid in repeating units'})
        except _Collected:
            continue
    unique(plan.visual_facts, 'id', 'fact')   # design/91 N6
    facts, ekind = {f.id: f for f in plan.visual_facts}, {e.id: e.kind for e in plan.elements}
    for f in plan.visual_facts:
        try:
            need(f.status == 'unknown' or f.source.strip(), f'fact {f.id} is {f.status}: give its source (the client, the footage with clip and time, a standard).')
            need(not f.about or f.about in elements, f'fact {f.id} is about {f.about}, which is not an element of the plan.')
        except _Collected:
            continue
    unique(plan.gaps, 'gap_id', 'gap')
    unique(plan.foundation.world + plan.foundation.exclusions + plan.foundation.specifications + plan.foundation.production_constraints + plan.foundation.editing_constraints + plan.sequence_rules, 'id', 'rule')
    scene_ids, shot_ids, beat_ids = set(), set(), set()
    warnings = spec_warnings
    placed = []   # (gap_id, shot_id, visual_type, start, end) in film order, for the pacing warnings (design/65 B4)
    frozen, starts, returns = 0.0, {}, []   # design/89 B4, H7
    said = []   # design/91 N11: the counted shots, for the repeated messages
    graphic_seen = False   # design/89 C2
    ticked = set(routes or ALL_ROUTES)   # SK, 2 Dec 2026 (allowed routes): the ways the operator ticked; all four for a film without the answer
    last_outfit = {}   # design/111 F16: the colours each person wore last, in film order
    place_marks = {}   # design/111 F18: the landmarks of the scenes that show each place
    scene_of = {}   # design/207 (SK, 16 Nov 2026): the scene of each counted shot, for the notes that compare two shots
    for gap in plan.gaps:
        try:
            need(gap.gap_id in source_gaps, 'Plan names an unknown first-cut gap.')
            window = source_gaps[gap.gap_id]
            if gap.choices:
                need(len(gap.choices) == 2 and not gap.scenes, 'A focused comparison needs a recommendation and an alternative, each with its own scenes.')
                choice_ids = unique(gap.choices, 'id', 'choice')
                need(gap.recommended_choice in choice_ids, 'Recommend one offered choice; this is not user selection.')
                need(not gap.candidates and not gap.source_strategy, 'Keep comparison sources with their corresponding option.')
            else:
                need(gap.scenes and not gap.recommended_choice and not gap.decision_reason, 'A single proposal needs scenes; comparison fields apply only to a focused alternative.')
            for candidate in list(gap.candidates) + [v for c in gap.choices for v in c.candidates]:
                need(candidate.end_s > candidate.start_s, 'Source candidate time window must be positive.')
            counted = next((c.scenes for c in gap.choices if c.id == gap.recommended_choice), None) if gap.choices else gap.scenes   # design/89 B4: the recommended choice counts
        except _Collected:
            continue
        for scenes in ([c.scenes for c in gap.choices] if gap.choices else [gap.scenes]):
            cursor = window['start_frame']
            gap_shots = []
            broken = False   # design/148 A1: a scene of this gap failed; its cover check would only repeat that
            for scene in scenes:
                for pid in {eid for s in scene.shots for eid in s.element_ids if ekind.get(eid) == 'place'}:   # design/111 F18; design/207 (SK, 16 Nov 2026): before the scene's own checks, so a broken scene does not blame its place's signs of use
                    place_marks.setdefault(pid, set()).update(l.id for l in scene.landmarks)
                try:
                    need(scene.id not in scene_ids, 'Duplicate scene identity.')
                    scene_ids.add(scene.id)
                    landmarks = unique(scene.landmarks, 'id', 'landmark')
                    for pid in sorted({eid for s in scene.shots for eid in s.element_ids if ekind.get(eid) == 'person'}):   # design/111 F16: the fixed layer and this scene's colours
                        need(next(e.description.strip() for e in plan.elements if e.id == pid), f"{pid} is a person: give description, the fixed layer every prompt carries: the face, build, age, skin and hair. The clothes belong to each scene's outfit.")
                        need((scene.outfit.get(pid) or '').strip(), f'scene {scene.id} shows {pid}: give outfit[{pid}], the garment colours of this scene.')
                        if pid in last_outfit and not same_outfit(last_outfit[pid], scene.outfit[pid]):   # design/149 B2: the garments and colours, not the sentence
                            need(scene.time_jump.strip(), f'scene {scene.id} changes the colours of {pid} ({last_outfit[pid]} -> {scene.outfit[pid]}): give time_jump: what changed in time (later the same day, another day, another season, years later), from the script or from the scene\'s own time, or keep the colours.')   # design/207
                        last_outfit[pid] = scene.outfit[pid]
                    for pid in scene.outfit:
                        need(ekind.get(pid) == 'person', f'scene {scene.id}: outfit names {pid}, which is not a person element.')
                    background = sorted({sub.element_id for s in scene.shots for sub in s.subjects if sub.role == 'background' and ekind.get(sub.element_id) == 'person'})
                    need(len(background) <= NAMED_BACKGROUND_MAX, f"scene {scene.id} names {len(background)} background people ({', '.join(background)}): up to {NAMED_BACKGROUND_MAX} background people are named, "
                         f'each with their own description; beyond {NAMED_BACKGROUND_MAX}, each further person is described one by one in a groups entry with mode different (one trait per head).')   # design/207 (SK, 16 Nov 2026); was three, then a loose group
                    # design/233 (SK, 28 Dec 2026): a scene is no longer asked for its activity level or for more life in the frame (`activity_missing`,
                    # `life_missing`); scene dressing is proposed once for the whole film (dressing.py). The kinds stay in the lists below for stored answers.
                    last_states = {}
                    for shot in scene.shots:
                        try:
                            need(shot.id not in shot_ids, 'Duplicate shot identity.')
                            shot_ids.add(shot.id)
                            if scenes is counted:   # a return names a shot the film shows: the recommended choice, never the alternative; design/207 (SK, 16 Nov 2026): recorded first, so a return to a broken shot is no second fault
                                starts[shot.id] = shot.start_frame
                            need(shot.start_frame == cursor and shot.end_frame > cursor,
                                 'Shots must cover their gap in order, without overlaps or missing frames.')
                            cursor = shot.end_frame
                            seconds = (shot.end_frame - shot.start_frame) / float(fps) if fps else None
                            placed.append((gap.gap_id, shot.id, shot.visual_type, shot.start_frame, shot.end_frame))
                            if scenes is counted:
                                said.append(shot)
                                scene_of[shot.id] = scene
                            if shot.visual_type == 'animation' and len(shot.claims) > len(shot.states):   # design/91 N12: a build shows every claim it covers
                                warnings.append({'shot_id': shot.id, 'kind': 'build_short', 'message': f'shot {shot.id} covers {len(shot.claims)} claims in {len(shot.states)} states: '
                                                 'give each claim its state, so the build shows all of them'})
                            if shot.visual_type == 'animation':   # design/65: a graphic sequence of states
                                if len(shot.states) == 1:
                                    need(False, f'shot {shot.id}: one state is a diagram still: plan it as a diagram, or add a state.' if 'still' in ticked else
                                         f'shot {shot.id}: a graphic sequence has two to four states: add a state (this film does not use stills).')
                                need(2 <= len(shot.states) <= 4, f'shot {shot.id}: an animation shot is a graphic sequence of two to four states (`states`).')
                                for n, st in enumerate(shot.states, 1):
                                    need(st.hold_s >= MIN_STATE_S, f'state {n} of shot {shot.id} holds {st.hold_s:.1f} s; a state holds at least {MIN_STATE_S} s.')
                                if seconds is not None:
                                    total = sum(st.hold_s for st in shot.states)
                                    need(abs(total - seconds) <= 0.2, f"shot {shot.id}: the states' holds add up to {total:.1f} s; the shot is {seconds:.1f} s.")
                            else:
                                need(not shot.states, f'states belong to an animation shot (shot {shot.id} is a {shot.visual_type}).')
                            if shot.visual_type in GRAPHIC_TYPES and scenes is counted and (any(d.status != 'unknown' and d.value is not None for d in (shot.drawing_spec.dimensions if shot.drawing_spec else []))
                                                                                            or any(re.search(r'\d', c) for c in shot.claims)) and 'drawn' in ticked:   # design/113 E6: a warning until SK approves the sample (answer 6); SK, 2 Dec 2026: only where motion graphics is ticked
                                need(False, f'shot {shot.id} is a {shot.visual_type} with exact sizes or numbers: the drawn route is the default for technical diagrams, charts, maps and timelines '
                                            + ('(visual_type drawn, a HyperFrames project named by scene_motion, rendered free and reviewed on the Takes step)' if labels_drawn else
                                               '(visual_type drawn, an uploaded SVG scene named by scene_svg, rendered free and reviewed on the Takes step)')
                                            + '; an AI-painted graphic is for a look, never for a figure.')
                            if 'drawn' not in ticked and shot.visual_type in GRAPHIC_TYPES and scenes is counted and (shot.carries_text or any(re.search(r'\d', c) for c in shot.claims)):   # SK, 2 Dec 2026 (allowed routes, answer 3)
                                warnings.append({'shot_id': shot.id, 'kind': 'ai_text_check', 'message': f'shot {shot.id} is an AI-made graphic with words or numbers on it, on a film without motion graphics: '
                                                 'every word and number is checked by eye on review'})
                            if labels_drawn and 'drawn' in ticked and shot.visual_type in GRAPHIC_TYPES and shot.carries_text and scenes is counted:   # SK, 1 Nov 2026 (design/130 §12): the blind test picked HyperFrames for every labelled diagram
                                need(False, f'shot {shot.id} is a {shot.visual_type} that carries text: on this film a labelled diagram, chart, map or timeline is drawn with HyperFrames '
                                            '(visual_type drawn, a project named by scene_motion with its labels word for word); an AI-painted graphic is for a picture without words.')
                            least = MIN_MOTION_S if shot.visual_type == 'drawn' else MIN_GRAPHIC_S   # SK, 2 Dec 2026 (open question 4): motion graphics text arrives on its word and reads faster
                            if seconds is not None and shot.visual_type in GRAPHIC_TYPES + ('drawn',) and seconds < least:
                                warnings.append({'shot_id': shot.id, 'kind': 'graphic_short', 'message': f'shot {shot.id} is a graphic of {seconds:.1f} s: at least {least:g} s to read it'})
                            moved = ''   # the camera move the shot is made with (30 Dec 2026)
                            if shot.visual_type == 'video':   # correction 1; 30 Dec 2026 (row 666): a proven move on a shot with no people is taken
                                things = [e.model_dump() for e in plan.elements]
                                move_said = video_move_problem(shot.id, shot.camera_move, shot.camera_move_quote,
                                                          people=still_push.shows_people(things, shot.model_dump()) if shot.camera_move.strip() else False, strict=camera_rules)
                                need(not move_said, move_said)
                                fixed_said = fixed_word_move(shot.id, shot.camera_move) if camera_rules and _no_move(shot.camera_move.strip()) else ''   # D6, as narrowed: an older session keeps its fixed camera in silence
                                need(not fixed_said, fixed_said)
                                moved = '' if move_said else video_move(shot.model_dump(), things)
                                ruled = [video_move_problem(shot.id, shot.camera_move, shot.camera_move_quote)] if moved and not camera_rules else []   # D2: an older session is warned
                                if moved and seconds is not None and seconds < MOVE_MIN_S - 1e-6:   # R4, D7: 38 frames at 25 a second pass, 37 do not; not judged without a frame rate
                                    ruled.append(f'shot {shot.id} is {seconds:.1f} s of AI video with a camera move ({moved[:80]!r}): under {MOVE_MIN_S} s a camera move cannot be seen. '
                                                 'Give the shot a fixed camera (camera_move empty), or make it longer.')
                                    need(not camera_rules, ruled[-1])
                                warnings.extend({'shot_id': shot.id, 'kind': 'camera_move_rule', 'message': m} for m in ruled if m)
                            if shot.visual_type in STILL_TYPES + ('animation',):   # design/89 B2: graphics move closer only; a frozen still says why
                                need(shot.visual_type not in GRAPHIC_TYPES or shot.motion in ('push_in', 'none'), f'shot {shot.id}: a graphic moves closer only (push_in) or not at all, so its labels never slide out of frame.')
                                need(not shot.carries_text or shot.motion in ('push_in', 'none'), f'shot {shot.id} carries text (a label, a title, a caption): it moves by push_in or not at all, never a pan; no crop or pan cuts into its words.')
                                need(shot.motion != 'none' or shot.motion_reason.strip(), f'shot {shot.id}: motion none needs a reason (motion_reason).')
                                if seconds is not None and shot.motion == 'none' and scenes is counted:
                                    frozen += seconds
                            if (seconds is not None and seconds < STILL_MOVING_MAX_S and scenes is counted and not ROUTE_REASON.search(shot.purpose)   # design/112 K1: a short shot with no visible action is a moving still first
                                    and shot.visual_type == 'video' and not moved and not any(s.behaviour == 'acts' and s.beats for s in shot.subjects)):   # a graphic build is never under 4 s (a state holds 3 s); D8 (30 Dec 2026): not a shot whose camera moves
                                what = 'AI video'
                                warnings.append({'shot_id': shot.id, 'kind': 'short_route', 'message': f'shot {shot.id} is {seconds:.1f} s of {what} with no visible action: under {STILL_MOVING_MAX_S} s the default is a moving still '
                                                 f"(a footage frame or an AI still with a push or a pan; a still that carries words only pushes in or stays); say why this shot needs {what} in its warning_answers (kind short_route), or make it a still"})
                            if seconds is not None and shot.visual_type == 'image':   # design/89 B1 (SK): 4 s moving, 3 s frozen
                                limit = STILL_FROZEN_MAX_S if shot.motion == 'none' else STILL_MOVING_MAX_S
                                if seconds > limit + 0.04:
                                    warnings.append({'shot_id': shot.id, 'kind': 'still_long', 'message': f"shot {shot.id} is a {'frozen ' if shot.motion == 'none' else ''}still of {seconds:.1f} s: at most {limit} s; "
                                                     'fill the stretch with several different stills or a moving shot (a clip stretch or a take)'})
                            if seconds is not None and shot.visual_type == 'diagram' and shot.graphic_kind not in ('title', 'text') and seconds > GRAPHIC_BUILD_S + 0.04:   # design/124-b item 7
                                warnings.append({'shot_id': shot.id, 'kind': 'graphic_unbuilt', 'message': f'shot {shot.id} is one graphic held {seconds:.1f} s: over {GRAPHIC_BUILD_S} s a graphic is a build of 2 to 4 states '
                                                 '(an animation shot) or a drawn animation'})
                            for fid in shot.fact_ids:   # design/91 N6
                                need(fid in facts, f'shot {shot.id} names the fact {fid}, which the plan does not have.')
                            rests_on = {fid: facts[fid] for fid in shot.fact_ids} | {f.id: f for f in plan.visual_facts if f.about and f.about in shot.element_ids}
                            if shot.size in CLOSE_SIZES or re.search(r'\bclose[- ]?up\b', shot.framing, re.I):   # design/124-b item 8: a close shot, on its subject's facts
                                subj_ = {s.element_id for s in shot.subjects} or set(shot.element_ids[:1])
                                for f in [facts[fid] for fid in shot.fact_ids] + [f for f in plan.visual_facts if f.about in subj_]:
                                    need(f.status != 'unknown', f'shot {shot.id} is close on what fact {f.id} describes, and that fact is unknown: it is never invented; '
                                                               'frame the shot wider, or ask the operator.')
                            if any(ekind.get(e) in ('material', 'process') for e in shot.element_ids) and not rests_on:
                                warnings.append({'shot_id': shot.id, 'kind': 'facts_missing', 'message': f'shot {shot.id} shows a material or a process: give the facts it rests on (visual_facts, '
                                                 'fact_ids): how it looks and is done, with the source'})
                            if shot.visual_type not in GRAPHIC_TYPES + ('drawn',) and shot.narration.strip():   # design/91 N8, N17
                                if not shot.claims and not shot.claims_left_out and not shot.descriptors:
                                    warnings.append({'shot_id': shot.id, 'kind': 'claims_missing', 'message': f'shot {shot.id}: list the claims and the descriptive words spoken over it (claims, '
                                                     'descriptors); the picture never shows their opposite'})
                                if shot.claims and not shot.evidence.strip():
                                    warnings.append({'shot_id': shot.id, 'kind': 'evidence_missing', 'message': f'shot {shot.id}: say how its picture shows its claims (evidence): a test, a table, '
                                                     'or the result in a scene, never an unrelated picture'})
                            process = any(s.behaviour == 'acts' for sh_ in [shot] + gap_shots[-1:] for s in sh_.subjects)   # design/124-b item 20: a process has acting subjects
                            if process and (re.match(r'\s*(then|next|after (that|this)|once)\b', shot.narration, re.I) or re.search(r'\bon top of\b', shot.narration, re.I)) and not shot.carries_over:
                                warnings.append({'shot_id': shot.id, 'kind': 'carries_over_missing', 'message': f'shot {shot.id} is the next step of a process: name what the step before left that '
                                                 'must still be visible (carries_over)'})   # design/91 N14
                            if shot.visual_type in GRAPHIC_TYPES + ('drawn',):   # design/89 C1, D1, D3; design/113: a drawn shot too
                                if not shot.depicts.strip():   # design/91 N10
                                    warnings.append({'shot_id': shot.id, 'kind': 'depicts_missing', 'message': f'shot {shot.id}: say what the graphic depicts (depicts), in the subject\'s own form, '
                                                     'or an alternative labelled as the contrast; the operator approves it with the treatment'})
                                graphic_seen = True
                                if shot.narration.strip() and not shot.claims and not shot.claims_left_out:
                                    warnings.append({'shot_id': shot.id, 'kind': 'claims_missing', 'message': f'shot {shot.id}: list the claims spoken over this graphic (claims), each a must line on its checklist, '
                                                     'or name one left out on purpose with the reason (claims_left_out)'})
                                if shot.drawing_spec is None:
                                    real = any(ekind.get(e) in ('object', 'material') for e in shot.element_ids) or any(FIGURE.search(c) for c in shot.claims)   # design/124-b item 19: an idea graphic draws no real object
                                    if real and shot.graphic_kind not in ('title', 'text') and not NO_SPEC_WORDS.search(shot.production_method):   # defect 35: the words the message asks for are read
                                        warnings.append({'shot_id': shot.id, 'kind': 'spec_missing', 'message': f'shot {shot.id}: a drawing of a real object (a section, a part, a profile) needs a drawing_spec with '
                                                         'its sources, and so does a chart or a timeline that carries figures; a title or a label alone needs none: say so in production_method'})   # design/124 A4 item 16
                                else:
                                    spec = shot.drawing_spec
                                    _stated_figure_needs(shot, spec)   # design/149 B6 (SK): a figure the film states is confirmed from the script, never unknown
                                    _dimension_needs(f'shot {shot.id}', spec.dimensions, research=False)
                                    warnings += _research_warning(f'shot {shot.id}', spec, shot_id=shot.id)   # design/111 F19; design/124 C2: refused at approval
                                    section = 'section' in (shot.depicts + ' ' + shot.purpose + ' ' + shot.title).lower()   # F19: a wall section defaults to cutaway
                                    if (not spec.view and not section) or (spec.view and not spec.view_reason.strip()):   # design/207 (SK, 16 Nov 2026): a note to the assistant, was a refusal
                                        warnings.append({'shot_id': shot.id, 'kind': 'view_missing', 'message': f'shot {shot.id}: give view (cutaway, plan, side or elevation) and view_reason: which view shows what the drawing is for'})
                                    real_object = shot.graphic_kind == 'diagram' and any(ekind.get(e) in ('object', 'material') for e in shot.element_ids)   # design/124 C2: not a chart, map or day strip
                                    if not spec.proportions and real_object:   # design/106 D2
                                        warnings.append({'shot_id': shot.id, 'kind': 'spec_proportions_missing', 'message': f'shot {shot.id}: give the proportions that matter (proportions), '
                                                         'for example a box about 3 : 2 : 1, both sides the same thickness; "illustrative" means no numbers printed, never free proportions'})
                                    if any(d.status == 'unknown' for d in spec.dimensions):
                                        need('not to scale' in spec.label.lower(), f'shot {shot.id}: a size is unknown, so the drawing is labelled "illustrative, not to scale" (label) and shows no figure for it.')
                                    elif spec.illustrative:   # design/207: not drawn to scale with every size known: the same words on it
                                        need('not to scale' in spec.label.lower(), f'shot {shot.id}: the drawing is marked illustrative (not drawn to scale): its label carries the words "not to scale".')
                            if shot.visual_type == 'drawn':   # design/117 P2 (after the spec's own checks, so a spec fault is named first)
                                _recalled_on_screen_needs(shot)   # design/149 B10: a figure confirmed on the operator's word alone shapes the drawing, never a label
                                svg_needs(shot, seconds, new_film)
                                if sizes_without_spec(shot) and not any(w.get('shot_id') == shot.id and w.get('kind') == 'spec_missing' for w in warnings):   # one warning about the spec, not two
                                    warnings.append({'shot_id': shot.id, 'kind': 'spec_for_sizes', 'message': f'shot {shot.id} gives a size ({"; ".join(c for c in shot.claims if SIZE.search(c))}) and has no drawing_spec: '
                                                     'give the sourced sizes as a drawing_spec, or answer that the size is only text on the screen'})
                                motion_needs(shot, seconds)   # design/130
                            for n, st in enumerate(shot.states, 1):
                                if st.hold_s > STATE_MAX_S + 0.04:
                                    warnings.append({'shot_id': shot.id, 'kind': 'state_long', 'message': f'state {n} of shot {shot.id} holds {st.hold_s:.1f} s: a graphic state holds at most {STATE_MAX_S} s; add a state'})
                            returns.append(shot)
                            gap_shots.append(shot)
                            if shot.visual_type == 'video' and seconds is not None:   # design/45 10.7; design/124 A4 decision 5: refused, Omni only
                                omni = _default_generator()
                                need(seconds <= omni['max_seconds'] + 1e-6, f"shot {shot.id} is {seconds:.1f} s; an AI video take is {omni['min_seconds']}–{omni['max_seconds']} s: "
                                                                            'split it into shots of up to that, cut where an action begins or ends')
                                need(seconds >= VIDEO_MIN_ON_SCREEN_S - 1e-6, f"shot {shot.id} is {seconds:.1f} s of AI video; a take is made at {omni['min_seconds']} s and cut to at least "
                                                                              f"{VIDEO_MIN_ON_SCREEN_S} s on screen: under that, use a single picture (a still)")
                                people = [s.element_id for s in shot.subjects if ekind.get(s.element_id) == 'person']
                                if len(people) > PEOPLE_NEAR_MAX:   # design/207 (SK, 16 Nov 2026): told to the operator, not refused; the circling refusal that stood here is gone too
                                    warnings.append({'shot_id': shot.id, 'kind': 'people_many', 'message': f'shot {shot.id} has {len(people)} people; an AI video shot with more than {PEOPLE_NEAR_MAX} often needs a second take: '
                                                     'the operator is told; take people out of the shot if it does not need them'})
                                if shot.subjects and all(s.behaviour == 'holds' and ekind.get(s.element_id) not in ('person', 'animal') for s in shot.subjects) and not moved:   # D8 (30 Dec 2026): the camera's travel is this shot's movement
                                    # correction 1 part D (VW-26, 1 Dec 2026): only ambient motion is left; the layout check always fails such a shot. A person who stays put is not warned
                                    warnings.append({'shot_id': shot.id, 'kind': 'nothing_moves', 'message': f'shot {shot.id} is AI video and nothing in it acts (only the air, smoke or light moves): '
                                                     'the layout cannot show it; make it a still moved in the edit, or give a thing an action.'})
                                if shot.recipe == 'transfer_close':
                                    need(shot.size in CLOSE_SIZES, f'shot {shot.id}: a transfer (a pour, a pick-up, a hand-over) is its own close shot: give it the size MCU, CU or ECU.')
                                    down = [p.element_id for p in shot.props if p.end.where == 'set_down']
                                    need(not down, f"shot {shot.id}: a transfer ends before the set-down: {', '.join(down)} ends in the hand (in_hand); the set-down is another shot, or is left out.")
                            need(set(shot.element_ids) <= elements, 'Shot names an unknown reference element.')
                            subjects = unique(shot.subjects, 'element_id', 'visible subject')
                            need(subjects <= set(shot.element_ids), 'Every visible subject must be a required shot element.')
                            for subject in shot.subjects:
                                states = [subject.start, subject.end]
                                previous = last_states.get(subject.element_id)
                                if previous and previous != subject.start.model_dump() and not subject.continuity_note.strip():
                                    warnings.append({'shot_id': shot.id, 'element_id': subject.element_id, 'kind': 'state_changed',
                                                     'message': 'Subject state changed between shots; explain the movement, elapsed time or intended discontinuity.'})
                                living = shot.visual_type == 'video' and ekind.get(subject.element_id) in ('person', 'animal')
                                if subject.behaviour == 'holds':
                                    need(not subject.beats and subject.hold_reason.strip(), 'A held subject needs its reason, not invented beats.')
                                    small_life = SMALL_LIFE.search(subject.hold_reason) and not ('stand' in subject.start.pose.lower() and scene.activity_level in ('normal', 'busy'))   # design/124-b item 3
                                    if living:   # design/110 F6: a living thing that is not the actor still gets its own small change
                                        pass   # integration step E: no forced move. A person who stays put is the safest case of a guide-made shot (the method's rule 9); small life is welcome, never required
                                        need(subject.start.pose == subject.end.pose and subject.start.holding == subject.end.holding and subject.start.progress == subject.end.progress,
                                             'A held subject cannot change what it holds or its progress.')
                                    else:
                                        need(subject.start == subject.end, 'A held subject cannot change position or progress.')
                                else:
                                    need(bool(subject.beats), 'Every acting subject, including background subjects, needs beats.')
                                end = shot.start_frame
                                state = subject.start
                                for beat in subject.beats:
                                    need(beat.id not in beat_ids, 'Duplicate beat identity.')
                                    beat_ids.add(beat.id)
                                    need(end <= beat.start_frame < beat.end_frame <= shot.end_frame,
                                         'A subject cannot perform overlapping beats or actions outside its shot.')
                                    need(beat.start == state, "Beat starting state must continue this subject's preceding state: "
                                         f"shot {shot.id}, subject {subject.element_id}, beat {beat.id} differs in {_differs(state, beat.start)} "
                                         "(the first beat starts exactly in the subject's start state, a later one in the previous beat's end).")
                                    need(beat.target in landmarks or beat.target in elements, f"shot {shot.id}: beat {beat.id}'s target is a landmark of the scene or an element of the plan "
                                         f"('{beat.target}' is neither): name the thing the action heads for; describe it in path and result.")
                                    need(beat.target in landmarks or beat.target in shot.element_ids, f"shot {shot.id}: beat {beat.id} heads for {beat.target}, which is not in the shot: "
                                         'add it to the shot\'s element_ids so it is in the start picture.')
                                    states.extend([beat.start, beat.end])
                                    state, end = beat.end, beat.end_frame
                                if subject.beats:
                                    need(state == subject.end, "Final beat must leave the subject in the shot's ending state: "
                                         f"shot {shot.id}, subject {subject.element_id}, beat {subject.beats[-1].id} differs in {_differs(subject.end, state)} "
                                         "(the last beat ends exactly in the subject's end state).")
                                for state in states:
                                    need(state.position.landmark_id in landmarks, 'Subject positions must refer to a named scene landmark.')
                                    need(set(state.holding) <= elements, 'Held objects must have element identities.')
                                    if shot.visual_type == 'video':   # design/110 F2: landmark + measured amount in a visible unit; a vague relation alone is refused
                                        pos = state.position
                                        need(not VAGUE_PLACE.fullmatch(pos.relation.strip()), f'shot {shot.id}: {subject.element_id}\'s position "{pos.relation}" alone says nothing a picture can place: '
                                             'name the landmark and how far from it.')
                                        need(pos.amount is not None and pos.unit.strip(), f'shot {shot.id}: {subject.element_id}\'s position "{pos.relation} {pos.landmark_id}" needs a measured amount and a '
                                             'visible unit (amount, unit: paces, body-lengths, a hand, a doorway).')
                                if shot.visual_type == 'video':   # design/110 F4, F6: counted objects; a heading on every state
                                    for state in states:
                                        need(isinstance(state.facing, Heading), f'shot {shot.id}: {subject.element_id}\'s facing is a heading: landmark_id, edge (left, right, top, bottom, toward camera, away from camera) '
                                             'and camera_side, the side that faces the camera.')
                                        need(state.facing.landmark_id in landmarks, f'shot {shot.id}: {subject.element_id}\'s heading names a landmark of the scene.')
                                        for o in state.objects:
                                            need(o.element_id in elements, f'shot {shot.id}: {subject.element_id}\'s objects name elements of the plan ({o.element_id} is not one).')
                                            need(o.place.landmark_id in landmarks, f'shot {shot.id}: the place of {o.element_id} names a landmark of the scene.')
                                    before = {o.element_id: o.count for o in subject.start.objects}
                                    after = {o.element_id: o.count for o in subject.end.objects}
                                    for eid in set(before) | set(after):
                                        if before.get(eid, 0) != after.get(eid, 0):
                                            name_ = next((e.name for e in plan.elements if e.id == eid), eid).lower()
                                            need(any(eid.lower() in ch.what.lower() or name_ in ch.what.lower() for ch in shot.changes),
                                                 f'shot {shot.id}: {subject.element_id}\'s {eid} goes from {before.get(eid, 0)} to {after.get(eid, 0)} between the start and the end; name the change that does it '
                                                 '(changes), so the counts agree with the action.')
                                if shot.visual_type == 'video' and ekind.get(subject.element_id) == 'person' and shot.face_in_frame:   # design/111 F7: the eyes have a state too
                                    for state in states:
                                        need(state.gaze is not None, f'shot {shot.id}: {subject.element_id} is a person with the face in frame: give gaze (target, head_turn, mouth) on every state, or set face_in_frame false for a back view or hands in close.')
                                        need(state.gaze.target in landmarks or state.gaze.target in elements or state.gaze.target == GAZE_CAMERA, f'shot {shot.id}: {subject.element_id}\'s gaze target is a landmark of the scene or a named element, or the camera ({state.gaze.target} is none of them).')   # design/124-b item 17
                                if shot.visual_type == 'video':   # design/110 F1: the past tense comes from the plan, never from the server
                                    for beat in subject.beats:
                                        need(beat.done.strip(), f'shot {shot.id}: beat {beat.id} needs done, its action in the past tense ("set the third cup on the tray beside the second").')
                                last_states[subject.element_id] = subject.end.model_dump()
                            for g in shot.groups:   # design/207 (SK, 16 Nov 2026): the loose way is retired (design/35), refused by name on every kind of shot
                                need(g.mode != 'varied', f'shot {shot.id}: groups mode `varied` is retired: describe the {g.kind} one by one with mode different, one trait each in items.')
                            if shot.visual_type in ('video', 'image'):   # design/111 F17: several of a kind are a group, same or different; design/207 (SK, 16 Nov 2026): a camera still too
                                several = {o.element_id for s in shot.subjects for stt in [s.start, s.end] + [x for b in s.beats for x in (b.start, b.end)] for o in stt.objects if o.count > 1}
                                text_ = shot.framing + ' ' + shot.appearance
                                several |= {m.group(0).lower() for m in GROUP_WORDS.finditer(text_) if not NEGATED.search(text_[:m.start()])}   # design/124-b item 9: "no workers yet" asks for none
                                have_ = {g.kind.lower() for g in shot.groups}
                                for k_ in sorted(several):
                                    need(k_.lower() in have_, f'shot {shot.id} shows several {k_} (more than one in frame): give groups an entry for it, mode same with the reason or different with one trait each.')
                                for g in shot.groups:
                                    if g.mode == 'same':
                                        need(g.reason.strip(), f'shot {shot.id}: the {g.kind} are all alike: give the reason (one batch, one uniform).')
                                    else:
                                        need(len([i for i in g.items if i.strip()]) >= g.count, f'shot {shot.id}: the {g.kind} are {g.count} and different: give one trait each in items.')
                            if shot.visual_type == 'video':   # design/111 F14: every technique the beats name is an element, so it gets its reference like a person or a tool
                                names_ = {e.name.lower() for e in plan.elements if e.kind == 'technique'} | {e.id.lower() for e in plan.elements if e.kind == 'technique'}
                                for s in shot.subjects:
                                    for b in s.beats:
                                        for tech in technique_words(b.action + ' ' + b.done):
                                            if tech not in names_:   # design/149 B5 (SK): the film's techniques are named once at plan-base; a stray verb warns, never refuses
                                                warnings.append({'shot_id': shot.id, 'kind': 'technique_unnamed', 'message': f"shot {shot.id}: the technique '{tech}' (beat {b.id}: {b.action}) is not among the film's techniques: "
                                                                 f"add it (kind technique, id {tech.upper()}) so it gets its own reference picture, or say why this film needs none for it"})
                            if shot.visual_type not in GRAPHIC_TYPES + ('drawn',) and SIZE_WORDS.search(' '.join(shot.claims)) and (shot.subjects or shot.element_ids):   # design/111 F15: size as the message; design/124-b item 6: a graphic shows size by its figures; design/149 B4 (SK): a size word in descriptors describes
                                subj = shot.subjects[0].element_id if shot.subjects else shot.element_ids[0]
                                el = next((e for e in plan.elements if e.id == subj), None)
                                sized_ = bool(el) and any(d.value is not None for d in (el.size or []) + list((el.material_spec.dimensions if el.material_spec else [])))
                                order_ = 'a person in frame first; with no person, a thing whose size is generally fixed (a door, a chair, a hand tool)'   # design/207 (SK, 16 Nov 2026)
                                need(sized_, f"shot {shot.id}: its claim is about size ({SIZE_WORDS.search(' '.join(shot.claims)).group(0)}): give the subject a size value and name compare_to: {order_}.")
                                need(shot.compare_to.strip(), f'shot {shot.id}: size is the message: name compare_to, what the size of {subj} is read against: {order_}.')
                                need(shot.compare_to in shot.element_ids and shot.compare_to != subj, f'shot {shot.id}: compare_to names an element in frame other than the subject ({shot.compare_to} is not): {order_}.')
                                person_ = next((e for e in shot.element_ids if ekind.get(e) == 'person' and e != subj), None)
                                if person_ and ekind.get(shot.compare_to) != 'person':
                                    warnings.append({'shot_id': shot.id, 'kind': 'compare_not_person', 'message': f'shot {shot.id}: size is the message and a person is in the shot ({person_}): '
                                                     f'read the size against the person (compare_to {person_}), not against {shot.compare_to}'})
                            if shot.visual_type == 'video' and shot.subjects:   # design/111 F8: three fixed things of the place, from the landmarks, never an element (a shot with an action: it gets an end or a take)
                                wanted = min(3, len(landmarks))
                                close_ = shot.size in CLOSE_SIZES   # design/124-b item 16: at MCU or closer, only the landmarks in frame, down to none
                                need(len(set(shot.fixed)) == len(shot.fixed) and (len(shot.fixed) <= wanted if close_ else len(shot.fixed) == wanted),
                                     f'shot {shot.id}: names three fixed things of the background in fixed (landmark ids; all of them when the scene has fewer than three; at MCU or closer, only those in frame).')
                                for lid in shot.fixed:
                                    need(lid in landmarks, f'shot {shot.id}: {lid} is not a landmark of the scene (fixed names landmarks only).')
                                    need(lid not in elements, f'shot {shot.id}: {lid} is an element, a thing that can be carried: it belongs to objects, not to fixed.')
                            if shot.changes and all(LOOK_WORDS.search(ch.what) for ch in shot.changes) and shot.size not in CLOSE_SIZES:   # design/207 (SK, 16 Nov 2026): replaces look_only, which never fired and advised the opposite
                                warnings.append({'shot_id': shot.id, 'kind': 'look_wide', 'message': f'shot {shot.id}: this shot is about a look or an expression: frame it MCU or closer with the face in frame'})
                            if shot.visual_type in ('image', 'video'):   # design/207 (SK, 16 Nov 2026): a living extra is used lightly: one kind of animal in a picture
                                animals = sorted({e.name for e in plan.elements if e.kind == 'animal' and e.id in shot.element_ids})
                                if len(animals) > 1:
                                    warnings.append({'shot_id': shot.id, 'kind': 'animals_many', 'message': f"shot {shot.id} names more than one kind of animal ({', '.join(animals)}): one shot carries one kind of animal"})
                            if shot.visual_type == 'video':   # design/149 B9 (SK): nothing in the frame vanishes; a container that brings a thing is a named prop
                                warnings += container_warnings(shot, plan.elements, scene.landmarks)
                            if shot.visual_type == 'video':   # design/110 F5: every held thing is a prop with a holder and an end
                                held = {h for s in shot.subjects for stt in [s.start, s.end] + [x for b in s.beats for x in (b.start, b.end)] for h in stt.holding}
                                props = {p.element_id: p for p in shot.props}
                                for h in held:
                                    need(h in props, f'shot {shot.id}: {h} is held but has no props entry (element_id, holder, start position, end: in_hand, set_down with its position, or carried_out with its cause).')
                                for p in shot.props:
                                    need(p.holder in {s.element_id for s in shot.subjects}, f'shot {shot.id}: the holder of {p.element_id} is a subject of the shot.')
                                    need(p.start.landmark_id in landmarks and (p.end.position is None or p.end.position.landmark_id in landmarks), f'shot {shot.id}: the places of {p.element_id} name landmarks of the scene.')
                                    need(p.end.where != 'set_down' or p.end.position is not None, f'shot {shot.id}: {p.element_id} set down needs its position (against a landmark).')
                                    need(p.end.where != 'carried_out' or p.end.cause.strip(), f'shot {shot.id}: {p.element_id} carried out needs its cause (who carries it, where).')
                            if shot.visual_type == 'video':   # design/91 N1, N2
                                own = {b.id: b for s in shot.subjects for b in s.beats}
                                for ch in shot.changes:
                                    need(ch.beat_id in own, f"shot {shot.id}: the change '{ch.what}' names {ch.beat_id}, which is not a beat of this shot.")
                                if not shot.changes and any(s.behaviour == 'acts' for s in shot.subjects):   # design/124-b item 10: an ambient-only shot changes nothing; no end_state warning on the default
                                    warnings.append({'shot_id': shot.id, 'kind': 'changes_missing', 'message': f'shot {shot.id}: list what the action changes and the beat that '
                                                     'causes each (changes); the take, and the pair where there is one, is checked against it'})   # design/124 A4 item 23
                                acting = [s for s in shot.subjects if s.behaviour == 'acts']
                                if fps:
                                    f, length = float(fps), (shot.end_frame - shot.start_frame) / float(fps)
                                    for s in acting:
                                        need_s = sum(b.min_s for b in s.beats)
                                        need(need_s <= length + 0.04, f'shot {shot.id}: the actions of {s.element_id} need {need_s:.1f} s but the shot has {length:.1f} s: drop an action or split the shot.')
                                        for b in s.beats:
                                            have = (b.end_frame - b.start_frame) / f
                                            need(have >= b.min_s - 0.04, f'shot {shot.id}: beat {b.id} ({b.action}) has {have:.1f} s for an action that needs {b.min_s:g} s: give it the time or drop it.')
                                if any(not b.min_s for s in acting for b in s.beats):
                                    warnings.append({'shot_id': shot.id, 'kind': 'min_s_missing', 'message': f'shot {shot.id}: give every beat its min_s, the realistic time its action takes, so the shot '
                                                     'holds only what fits its seconds'})
                            if not shot.subjects and shot.visual_type != 'footage':   # design/124 C2: footage is filmed, not composed
                                need(shot.information_progression.strip(), f'shot {shot.id}: describe the composition or information progression for a shot without acting subjects.')
                        except _Collected:   # design/207 (SK, 16 Nov 2026): one fault per shot, not per scene; the next shot runs from this shot's end, without this shot's half-read states
                            broken = True
                            cursor = shot.end_frame
                            for sub_ in shot.subjects:
                                last_states.pop(sub_.element_id, None)
                except _Collected:   # design/148 A1: a failure of the scene's own lines is recorded; the next scene runs
                    broken = True
                    if scene.shots:   # from the end of the skipped scene, so its neighbour is not blamed for the frames it never read
                        cursor = scene.shots[-1].end_frame
                    continue
            last = scenes[-1].shots[-1].id if scenes and scenes[-1].shots else None   # design/91 N16
            try:
                for sh in (s for sc in scenes for s in sc.shots):
                    need(not sh.transition_out or sh.id == last, f'shot {sh.id}: transition_out is for the last shot of a gap; set the next shot\'s transition_in instead.')
                    if new_film:   # design/139 R8 (SK, 2 Nov 2026, design/138 B6): the plan decides every join; a dissolve or a match gives its reason
                        out_due = sh.id == last and join_out_due(source_gaps, gap.gap_id, film_frames)   # release 4 (V5)
                        need(sh.transition_in and (sh.transition_out or not out_due), f"shot {sh.id}: name its join: transition_in (cut, dissolve or match)"
                             + (' and transition_out, into what follows the gap' if out_due else '') + '; the plan decides every join.')
                        need(not ({sh.transition_in, sh.transition_out} & {'dissolve', 'match'}) or sh.transition_reason.strip(), f'shot {sh.id}: a dissolve or a match needs its reason (transition_reason).')
                    else:   # a film from before: the older way, a graphic dissolving 8 frames and a cut elsewhere unless chosen (design/35, until it closes)
                        need(not (sh.transition_in or sh.transition_out) or sh.transition_reason.strip(), f'shot {sh.id}: a chosen transition needs its reason (transition_reason); '
                                                                                                'without a choice, a graphic dissolves 8 frames and everything else cuts.')
            except _Collected:
                broken = True
            if not broken:
                need(cursor == window['end_frame'], 'Planned pictures must cover the exact approved working gap duration. Propose a timing revision before changing it.')
            warnings += timing_warnings(gap.gap_id, gap_shots, window.get('timing'), fps)   # design/89 A3
    # design/207 (SK, 16 Nov 2026): the checks that came one a round after everything else are recorded with the rest, one fault per place and per returning shot
    # release 1 of 27 Nov 2026, phase 2 part B (SK): a place's `signs_of_use` are accepted and used nowhere; until then two or more were required, each at a landmark
    for shot in returns:   # design/89 H7: a return is reimagined, with what differs
        if shot.return_of:
            try:
                need(shot.return_of in starts and starts[shot.return_of] < shot.start_frame, f'shot {shot.id}: return_of names an earlier shot of this plan ({shot.return_of} is not one).' + _nearest(shot.return_of, starts))
                need(shot.differs_by.strip(), f'shot {shot.id} returns to {shot.return_of}: say what differs (differs_by): the angle, the distance or the moment.')
            except _Collected:
                continue
    _raise_collected()   # design/148 A1: every item's first failure, together; the cross-plan checks below wait for a plan whose items pass
    said.sort(key=lambda s: s.start_frame)   # design/91 N11: one message once, unless the later shot says what it adds
    words = [set(_tokens(s.message)) - STOP_WORDS for s in said]
    for j, later in enumerate(said):
        if not words[j] or later.adds.strip():
            continue
        for i in range(j):
            overlap = len(words[i] & words[j]) / len(words[i] | words[j]) if words[i] else 0
            consecutive = i == j - 1 and set(said[i].element_ids) & set(later.element_ids)
            if overlap >= MESSAGE_REPEAT or (consecutive and overlap >= MESSAGE_REPEAT_NEXT):
                warnings.append({'shot_id': later.id, 'kind': 'message_repeated', 'message': f'shot {later.id} carries the message of {said[i].id} again '
                                 f"('{later.message}'): merge them into one shot in context, or say what it adds (adds: a number, a cause, a consequence)"})
                break
    for a, b in zip(said, said[1:]):   # design/207 (SK, 16 Nov 2026): a living extra is not in two shots in a row, unless it carries on inside one scene
        again = [e for e in b.element_ids if ekind.get(e) == 'animal' and e in a.element_ids]
        if again and scene_of[a.id] is not scene_of[b.id] and a.visual_type in ('image', 'video') and b.visual_type in ('image', 'video'):
            warnings.append({'shot_id': b.id, 'kind': 'extra_repeated', 'message': f"shot {b.id} shows {', '.join(again)} again straight after {a.id}, in another scene: a living extra is not in two shots in a row "
                             'unless it carries on from the shot before; take it out of one, or say why it stays'})
    # ponytail: design/207 (SK, 16 Nov 2026): the same set-up twice is read from plan fields only (the person, the scene's outfit words, the place element, the size), against every earlier shot;
    # it cannot see the angle or the picture: compare the pictures themselves if this misses or cries wolf
    for j, later in enumerate(said):
        if later.visual_type not in ('image', 'video') or not later.size or later.return_of or later.differs_by.strip():   # footage is what was filmed; a graphic has no set-up
            continue
        hit = next(((p, pl, earlier) for earlier in said[:j] if earlier.size == later.size
                    for p in later.element_ids if ekind.get(p) == 'person' and p in earlier.element_ids and same_outfit(scene_of[earlier.id].outfit.get(p), scene_of[later.id].outfit.get(p))
                    for pl in later.element_ids if ekind.get(pl) == 'place' and pl in earlier.element_ids), None)
        if hit:
            warnings.append({'shot_id': later.id, 'kind': 'same_setup', 'message': f'shot {later.id} shows {hit[0]} at {hit[1]} in the same clothes and at the same size ({later.size}) as {hit[2].id}: '
                             'change the angle, the distance or the moment and say what differs (differs_by), or name the return (return_of)'})
    untried = [s.id for s in said if s.recipe == 'other' and s.visual_type == 'video']   # design/207 (SK, 16 Nov 2026): a kind of moving shot not tried here is taken; the operator is told once, on the first such shot
    if untried:
        warnings.append({'shot_id': untried[0], 'kind': 'video_untried', 'message': f"{', '.join(untried)}: this kind of moving shot has not been tried here; the first take is a trial and may need a second; the operator is told"})
    # design/65 B4: graphics back to back, inside a gap or across two gaps with no footage between; a gap of several shots that is all graphics
    placed.sort(key=lambda p: p[3])
    for prev, cur in zip(placed, placed[1:]):
        if prev[2] in GRAPHIC_TYPES and cur[2] in GRAPHIC_TYPES and (prev[0] == cur[0] or prev[4] == cur[3]):
            warnings.append({'shot_id': cur[1], 'kind': 'graphics_back_to_back', 'message': f"shots {prev[1]} and {cur[1]} are graphics back to back: say why the second stays a graphic in its warning_answers (kind graphics_back_to_back)"})
    for gap in plan.gaps:
        own = [p for p in placed if p[0] == gap.gap_id]
        if len(own) > 1 and all(p[2] in GRAPHIC_TYPES for p in own):
            warnings.append({'gap_id': gap.gap_id, 'kind': 'all_graphics', 'message': f"gap {gap.gap_id} is {len(own)} shots, all graphics: mix in {'a frame from the footage or ' if footage else ''}a scene unless each one earns its place"})   # design/124-b item 13
    if graphic_seen and plan.foundation.graphic_style is None and ticked & {'still', 'graphic_sequence'}:   # design/89 C2; SK, 2 Dec 2026 (open question 5): no style sheet picture without an AI graphic route
        warnings.append({'kind': 'style_missing', 'message': 'the plan has graphics: give foundation.graphic_style (palette from the client card, line weight, labels, background, how the frame '
                                                           'is filled); the operator approves it once as a style sheet picture and every graphic\'s first picture is made from it'})   # design/124 A4 item 24
    if film_frames and fps and frozen / (film_frames / float(fps)) > frozen_limit:   # design/89 B4
        share = frozen / (film_frames / float(fps))
        warnings.append({'kind': 'frozen_share', 'message': f'{frozen:.1f} s of frozen pictures, {share:.0%} of the film: over {frozen_limit:.0%}; give the stills movement, '
                                                          'build the graphics, or say why this film needs them still'})
    warnings.extend(course_warnings(plan, fps, drawn_in_run))   # design/103; design/126 TR1b
    warnings.extend(script_people_warnings(plan))   # design/151 Q4
    result = plan.model_dump()
    for gap in result['gaps']:   # a scene with no period is stored as it was before the field, so no stored plan's digest moves
        for scene in all_scenes(gap):
            if not scene.get('period'):
                scene.pop('period', None)
            for shot in scene['shots']:   # the same for a shot with no picture of the operator
                if not shot.get('supplied'):
                    shot.pop('supplied', None)
    if not result.get('images_not_used'):
        result.pop('images_not_used', None)
    result['corner_note_off'] = str(result.get('corner_note_off') or '').strip()   # ticket 128: the operator's words; none: the key is not stored, so a film without it keeps the plan it has
    if not result['corner_note_off']:
        result.pop('corner_note_off')
    warnings.extend(supplied_warnings(result))
    warnings.extend(unknown_answers(result))   # idle set of 5 Dec 2026 (item 12): said here once, never by the later calls of answer_warnings
    answer_warnings(result, warnings)   # design/124 Change 7
    for key in ('sequence_overview', 'sequence_rules', 'visual_facts'):
        if key not in document: result.pop(key)
    for key in ('specifications', 'production_constraints', 'editing_constraints', 'graphic_style', 'studio_background'):
        if key not in document['foundation']: result['foundation'].pop(key)
    for element, original_element in zip(result['elements'], document.get('elements', [])):
        if 'size' not in original_element: element.pop('size')   # design/103: absent stays absent
        for key in ('staged_clean', 'speaker'):   # design/124-b: absent stays absent
            if key not in original_element: element.pop(key)
        for d, od in zip(element.get('size') or [], original_element.get('size') or []):
            if 'tried' not in od: d.pop('tried', None)
    # New presentation fields must not change legacy approval digests when absent.
    for gap, original_gap in zip(result['gaps'], document.get('gaps', [])):
        for key in ('title', 'choices', 'recommended_choice', 'decision_reason', 'source_strategy', 'candidates'):
            if key not in original_gap: gap.pop(key)
        scene_pairs = list(zip(gap['scenes'], original_gap.get('scenes', [])))
        for choice, original_choice in zip(gap.get('choices', []), original_gap.get('choices', [])):
            scene_pairs.extend(zip(choice['scenes'], original_choice['scenes']))
        for scene, original_scene in scene_pairs:
            if 'title' not in original_scene: scene.pop('title')
            if 'activity_level' not in original_scene: scene.pop('activity_level')
            for key in ('ambient', 'light', 'air', 'continues_footage'):   # design/101, 103, 124-b: absent stays absent
                if key not in original_scene: scene.pop(key)
            for shot, original_shot in zip(scene['shots'], original_scene['shots']):
                for key in ('title', 'appearance', 'production_method', 'review_notes', 'states', 'motion', 'motion_reason', 'return_of', 'differs_by',
                            'claims', 'claims_left_out', 'drawing_spec', 'changes', 'fact_ids', 'descriptors', 'evidence', 'depicts', 'carries_over', 'message', 'adds',
                            'transition_in', 'transition_out', 'transition_reason', 'size', 'size_reason', 'camera_reason', 'claim', 'warning_answers', 'camera_flow'):   # design/89, 91, 103, 124, 221: absent stays absent
                    if key not in original_shot: shot.pop(key)
                if shot.get('drawing_spec') and original_shot.get('drawing_spec'):   # design/106: absent stays absent
                    if 'proportions' not in original_shot['drawing_spec']: shot['drawing_spec'].pop('proportions', None)
                    for d, od in zip(shot['drawing_spec'].get('dimensions') or [], original_shot['drawing_spec'].get('dimensions') or []):
                        if 'tried' not in od: d.pop('tried', None)
                for st, original_st in zip(shot.get('states') or [], original_shot.get('states') or []):
                    if 'words' not in original_st: st.pop('words', None)
                for sub, original_sub in zip(shot.get('subjects') or [], original_shot.get('subjects') or []):
                    for b, original_b in zip(sub.get('beats') or [], original_sub.get('beats') or []):
                        if 'min_s' not in original_b: b.pop('min_s', None)
    if not ticked & {'video', 'still'} and not footage:   # SK, 2 Dec 2026 (open question 4): no camera picture can break a run of graphics on this film
        warnings[:] = [w for w in warnings if w.get('kind') != 'graphics_run']
    return result, warnings


SCENE_NOTES, SHOT_NOTES, ELEMENT_NOTES = ('ambient', 'light', 'air'), ('size', 'size_reason', 'camera_reason', 'claim', 'warning_answers', 'scene_svg', 'scene_motion', 'drawing_spec', 'camera_flow'), ('size', 'material_spec')   # design/124 C2 fix 6: specs are researched after the picture search and approved in their own table, so they never need the gap accepted again   # design/101, 103; design/124 Change 7: an answer needs no re-acceptance and never makes a take stale; design/221: a drawn shot's camera flow is proposed with the plan and changed without reopening its gap


def _drop(d, keys):
    return {k: v for k, v in d.items() if k not in keys}


def _note_free_shot(sh):
    out = _drop(sh, SHOT_NOTES)
    if isinstance(out.get('drawing_spec'), dict):   # design/106: a spec's proportions and tried sources are approved with the spec, not the gap
        sp = _drop(out['drawing_spec'], ('proportions',))
        if 'dimensions' in sp:
            sp['dimensions'] = [_drop(d, ('tried',)) for d in sp['dimensions']]
        out['drawing_spec'] = sp
    return out


def note_free_scene(scene):
    return {**_drop(scene, SCENE_NOTES), **({'shots': [_note_free_shot(sh) for sh in scene['shots']]} if 'shots' in scene else {})}


def note_free_gap(gap):
    """design/101, 103: a gap without the notes that need no re-acceptance (ambient, light, air, size, the camera's reason, the claim's kind)."""
    out = dict(gap)
    if gap.get('scenes'):
        out['scenes'] = [note_free_scene(s) for s in gap['scenes']]
    if gap.get('choices'):
        out['choices'] = [{**c, 'scenes': [note_free_scene(s) for s in c['scenes']]} for c in gap['choices']]
    return out


def note_free_elements(elements):
    return [_drop(e, ELEMENT_NOTES) for e in elements]


CLOSE_SIZES, OPEN_SIZES = ('MCU', 'CU', 'ECU'), ('EWS', 'WS', 'MWS')
SIZE_ORDER = ['EWS', 'WS', 'MWS', 'MS', 'MCU', 'CU', 'ECU']


FOOTAGE_CITED = re.compile(r'\b(footage|clips?)\b', re.I)   # design/119 rule 7; design/124-b item 21: a door frame is no footage


def _get(o, name, default=None):
    return o.get(name, default) if isinstance(o, dict) else getattr(o, name, default)


def footage_cited(element, facts):
    """The first source line of the element's sizes or facts that cites the footage, else ''. Takes the model or the plan's dict."""
    eid = _get(element, 'id')
    sources = [_get(d, 'source') for d in _get(element, 'size') or []]
    sources += [_get(f, 'source') for f in facts or [] if _get(f, 'about') == eid]
    return next((s for s in sources if s and FOOTAGE_CITED.search(s)), '')


PEOPLE_WORDS = re.compile(r'\b(people|workers|labourers|villagers|onlookers|bystanders|crowd|men|women|children|boys|girls)\b', re.I)   # design/151: the group words that are people
TRADES = re.compile(r'\b(mason|helper|worker|labourer|carpenter|plumber|welder|painter|electrician|engineer|supervisor|foreman|farmer|driver|cook|nurse|teacher|customer|shopkeeper|technician|mechanic|operator)s?\b', re.I)


def script_people_warnings(plan):
    """design/151 Q4 (SK: warn only): a person the shot's words act with and the plan lacks, one warning per shot and word; a person element whose
    words carry that trade, or a groups entry of that kind, answers it; answered like any plan warning."""
    plan = plan.model_dump() if hasattr(plan, 'model_dump') else plan
    people = ' '.join(f"{e.get('id')} {e.get('name')} {e.get('requirements')} {e.get('description')}".lower() for e in plan.get('elements') or [] if e.get('kind') == 'person')
    out = []
    for gap in plan.get('gaps') or []:
        for scene in all_scenes(gap):
            for shot in scene.get('shots') or []:
                text = f"{shot.get('narration') or ''} {shot.get('purpose') or ''}"
                have = {str(g.get('kind') or '').lower() for g in shot.get('groups') or []}
                seen = set()
                for m in sorted(list(PEOPLE_WORDS.finditer(text)) + list(TRADES.finditer(text)), key=lambda m: m.start()):
                    w = m.group(0).lower()
                    stem = w[:-1] if w.endswith('s') and not w.endswith('ss') else w
                    if w in seen or NEGATED.search(text[:m.start()]) or w in have or stem in have or stem in people:
                        continue
                    seen.add(w)
                    out.append({'shot_id': shot['id'], 'kind': 'script_person_missing', 'word': w,
                                'message': f"shot {shot['id']}: its words act with {w} and the plan has no person element for them: add the element (a person with a beat is named, with a description) or answer this warning with the reason"})
    return out


def palette_warnings(plan, added=None):
    """design/218 B: a part that the drawing specs of two or more drawn shots show, with no colour in the palette nor one recorded since
    (`added`, the session's added_colours), named so the assistant adds it to the palette before the operator approves the plan (a warning,
    never a refusal; raised only before any gap is accepted: `visuals_stage.palette_due`). Read from the specs: before them the plan does not
    say what a drawn shot shows. ponytail: a part is its last word without a plural s, matched as a word of the palette text."""
    style = (plan.get('foundation') or {}).get('graphic_style')
    if not style:
        return []
    word = lambda w: w[:-1] if len(w) > 3 and w.endswith('s') else w
    last = lambda text: ([word(w) for w in re.findall(r'[a-z]+', str(text).lower())] or [''])[-1]
    named = {word(w) for w in re.findall(r'[a-z]+', str(style.get('palette') or '').lower())} | {last(r.get('thing') or k) for k, r in (added or {}).items()}
    seen = {}   # key: (the first name given, [shot ids])
    for gap in plan.get('gaps') or []:
        for scene in list(gap.get('scenes') or []) + [sc for c in gap.get('choices') or [] for sc in c.get('scenes') or []]:
            for shot in scene.get('shots') or []:
                if shot.get('visual_type') != 'drawn' or not shot.get('drawing_spec'):
                    continue
                for part in shot['drawing_spec'].get('parts') or []:
                    if last(part):
                        row = seen.setdefault(last(part), (part, []))
                        row[1].append(shot['id']) if shot['id'] not in row[1] else None
    return [{'kind': 'palette_missing', 'message': f"{name} is shown by drawn shots {', '.join(ids)} and the palette (foundation.graphic_style.palette) gives it no colour: "
                                                   'add its colour to the palette before the operator approves the plan, so every drawing agrees and nobody is asked during the build'}
            for key, (name, ids) in seen.items() if len(ids) > 1 and key not in named]


def course_warnings(plan, fps, drawn_in_run=True):
    """design/103: the course's planning rules (A1, A3, A4, A5) and design/93 G1, G2, on the counted scenes; warnings only in this release."""
    out = []
    kind_of = {e.id: e.kind for e in plan.elements}
    counted = lambda gap: next((c.scenes for c in gap.choices if c.id == gap.recommended_choice), []) if gap.choices else gap.scenes
    for e in plan.elements:   # A5
        if e.kind not in ('person', 'graphic') and e.identity != 'exact' and footage_cited(e, plan.visual_facts):   # design/119 rule 7
            out.append({'element_id': e.id, 'kind': 'footage_identity', 'message': f'element {e.id}: its fact or size cites the footage ({footage_cited(e, plan.visual_facts)[:80]}): a thing the footage shows is '
                                                                                   'identity exact with an approved footage frame as its identity; set identity exact and approve a frame of it before any picture'})
        # design/207 (SK, 16 Nov 2026): the passer_by note that stood here is gone (every named person may be an element); its kind is still taken as an answer
        if e.kind in ('person', 'object', 'animal') and not e.size and not e.material_spec:   # defect 35: a material's sizes live in its material_spec (design/111 F10), never in a size list
            out.append({'element_id': e.id, 'kind': 'element_size_missing', 'message': f'element {e.id} ({e.kind}): give its real size (size: height, width, depth or length, '
                                                                                       'each with its source and status: confirmed, measured or unknown); never invent one'})
    before = {}   # design/207 (SK, 16 Nov 2026): the widest size each element was seen at in the scene just before, in film order, across scenes and gaps
    for gap in sorted(plan.gaps, key=lambda g: min((sh.start_frame for sc in counted(g) for sh in sc.shots), default=0)):
        scenes = counted(gap)
        run_s, run_ids = 0.0, []
        for scene in scenes:
            if any(s.visual_type not in GRAPHIC_TYPES + ('drawn', 'footage') for s in scene.shots) and not scene.light.strip():   # A1; design/124-b item 1: footage has its own light; C2: a drawing none
                out.append({'scene_id': scene.id, 'kind': 'light_missing', 'message': f'scene {scene.id}: describe its light once (light): the sources against the landmarks, '
                                                                                      'the main one, hard or soft, colour, strength'})
            seen, sizes = {}, []   # A3: the widest size each element was seen at so far in the scene; the sizes in order
            if scene.continues_footage:   # design/124-b item 11: the footage beside the gap showed the place and its subjects wider
                seen, sizes = {e: 0 for sh in scene.shots for e in sh.element_ids}, ['footage']
            shown_wide = any(before.get(e, 99) <= SIZE_ORDER.index('MWS') for sh in scene.shots for e in sh.element_ids if kind_of.get(e) == 'place')   # design/207: the scene just before showed this place wide
            for shot in scene.shots:
                if shot.visual_type in GRAPHIC_TYPES + (('drawn',) if drawn_in_run else ()):   # design/126 TR1b: a drawn shot is a graphic in the run (VW-12 keeps today's rule)
                    run_s += (shot.end_frame - shot.start_frame) / float(fps) if fps else 0
                    run_ids.append(shot.id)
                    if shot.claim == 'visible':   # G2
                        out.append({'shot_id': shot.id, 'kind': 'claim_visible_graphic', 'message': f'shot {shot.id}: its claim is about something a camera can film; '
                                                                                                    'show it with footage first, then an AI scene, and keep graphics for what a camera cannot show'})
                    continue
                if run_s > 8:   # G1: a camera shot ends a run of graphics
                    out.append(_graphics_run(gap.gap_id, run_ids, run_s))
                run_s, run_ids = 0.0, []
                if not shot.camera_reason.strip() and shot.visual_type != 'footage':   # A4; design/124-b item 1: the footage's camera is given
                    out.append({'shot_id': shot.id, 'kind': 'camera_reason_missing',
                                'message': f'shot {shot.id}: say what the viewer should feel or read, and why this angle, size and move give it (camera_reason)'})
                if not shot.size:   # review 27 Oct: an unsized shot breaks the run and is the opener if it comes first; it is never skipped over
                    sizes.append(None)
                    continue
                reason = shot.size_reason.strip()
                if not sizes and shot.size not in OPEN_SIZES and not reason and not shown_wide:   # A3 (1)
                    out.append({'shot_id': shot.id, 'kind': 'size_open',
                                'message': f'shot {shot.id} opens scene {scene.id} at {shot.size}: a new place opens wide or medium-wide, unless a reveal is stated (size_reason)'})
                if len(sizes) >= 2 and sizes[-1] == sizes[-2] == shot.size and not reason and shot.visual_type != 'video':   # A3 (2); integration step E: not for AI video (hand actions are a run of close shots)
                    out.append({'shot_id': shot.id, 'kind': 'size_repeat', 'message': f'shot {shot.id}: three {shot.size} shots in a row; change the size, or say why (size_reason)'})
                if shot.size in CLOSE_SIZES and not reason and shot.visual_type != 'video' and shot.element_ids and not any(min(seen.get(e, 99), before.get(e, 99)) < SIZE_ORDER.index('MCU') for e in shot.element_ids):   # A3 (3); not for AI video; design/207: or seen wider in the scene just before
                    out.append({'shot_id': shot.id, 'kind': 'size_close_first',
                                'message': f'shot {shot.id} is a {shot.size} of a subject not seen wider in this scene or the one just before; show it wider first, or state the reveal (size_reason)'})
                for e in shot.element_ids:
                    seen[e] = min(seen.get(e, 99), SIZE_ORDER.index(shot.size))
                sizes.append(shot.size)
            before = seen or before   # a scene of graphics only, or of unsized shots, showed nothing: what was shown before it still counts
        if run_s > 8:
            out.append(_graphics_run(gap.gap_id, run_ids, run_s))
    return out


def _graphics_run(gap_id, ids, seconds):   # design/93 G1
    return {'gap_id': gap_id, 'kind': 'graphics_run', 'message': f"{seconds:.1f} s of graphics in a row in {gap_id} ({', '.join(ids)}): above 8 s, break it with a camera shot"
                                                              + ('; above 12 s, give the reason in the treatment' if seconds > 12 else '')}


# design/124 Change 8: the warnings that change what the operator will see, each in one plain sentence shown with its gap on the plan step;
# the technical ones stay between the assistant and the server.
WARNING_PLAIN = {
    'camera_move_trial': 'You asked for a camera move in this AI-video shot. Please read this before you decide. This shot will be made from its approved picture and its words only, not from the box layout. The camera move may not come out the way you imagine. The tool will make up what lies beyond the edge of your picture, so trees, walls or sky that are not in your picture may appear as the camera moves. If something in the shot must move (an animal, a cart, smoke), its path is not controlled. The first take is a small, low-cost one, so you can look at it before the full-size one is made. If you do not like it, you can make it again, or change the shot to a still picture that moves in the edit.',   # 2 Dec 2026: the camera leeway; 30 Dec 2026 (D8): without "tried only once"
    # 30 Dec 2026 (row 666, D8): notes on a camera move, worded so that they need no answer. The page shows the sentence; the move's own words are in the chat message.
    'camera_move_proposed': 'The assistant proposes a camera move in this AI-video shot. A moving-camera shot is made from its approved picture and its words. The scene is held firm while the camera travels: fixed things stay sharp, while leaves, water and smoke stay mostly still. If you would rather have a fixed camera (a slow zoom-in of up to 20 per cent can be added free when the film is put together), or a still picture that moves in the edit, say so. If you say nothing, the move is made as proposed.',
    'camera_move_opposing': 'This shot and the shot before it move the camera in opposite directions. Seen one after the other, that can feel as if the camera swings back. It is only a note: say so if you want one of the two changed.',
    'camera_move_short': 'This moving-camera shot is under 2.5 seconds on screen. A take is made 3 seconds long or more and then cut to the shot, so only part of the camera move will be seen. A small, gentle move reads best in a shot this short. It is only a note: say so if you want it changed.',
    'camera_move_zoom_cost': 'This AI-video shot only zooms in, and nothing in it moves. A still picture that pushes in, or a fixed-camera shot with the free zoom-in added when the film is put together, gives much the same look for less. It is only a note: say so if you want it changed.',
    'cut_off_pause': 'This cut falls in the middle of a sentence, not in a pause.',
    'words_off_picture': 'This picture is not on screen when its words are spoken.',
    'state_off_words': 'A part of this graphic appears before or after the words it shows.',
    'life_missing': 'This busy scene shows one person and nothing else going on around them.',
    'build_short': 'This graphic has more points to show than steps to show them in.',
    'graphic_short': 'This graphic is on screen too briefly to be read.',
    'ai_text_check': ('This graphic is made by the picture AI and has words or numbers on it. Picture AI sometimes spells words wrongly or changes a number. '
                      'When you review it, read every word and number on it. Motion graphics would make the text exactly right, but this film does not use them.'),   # SK, 2 Dec 2026 (allowed routes, answer 3)
    'spec_for_sizes': ('This moving graphic gives a real size, such as a length, a weight or an angle, but it has no drawing spec. A drawing spec is the list of '
                       'real measurements, with where each one comes from, that keeps the drawing true to size. If the drawing shows a real object at its '
                       'real size, add the drawing spec. If the number is only words on the screen, say so and carry on.'),   # SK, 2 Dec 2026 (allowed routes, answer 2)
    'still_long': 'This still picture stays on screen longer than a still should.',
    'stills_many': 'Still pictures take up a large part of the film.',   # design/202
    'supplied_repeat': 'The same picture of yours is shown twice, next to each other or framed the same way.',   # SK, 23 Nov 2026 (release 3, F18)
    'over_limit': "The estimate for this film is above its cost limit.",   # SK, 23 Nov 2026 (no footage, V1)
    'still_more_than_agreed': 'This gap has more still picture than you accepted in the treatment.',   # design/207 (SK, 16 Nov 2026): this and the next two are raised by other parts of the server
    'route_departed': 'This gap uses a different visual route than you accepted in the treatment.',   # design/226 (SK, 15 Dec 2026): downgraded from hard block to Plan-card warning
    'text_card': "This is a card of words; this kind of film carries no words on the picture beyond a diagram's labels.",
    'stand_in_real': 'This person is real and named, but the picture will be a made-up stand-in.',
    'people_many': 'This moving shot has more than four people; expect a second take.',
    'video_untried': 'This kind of moving shot has not been tried here; the first take is a trial and may need a second.',
    'graphic_unbuilt': 'This graphic stays on screen a long time without building up.',
    'state_long': 'One step of this graphic stays on screen too long.',
    'message_repeated': 'This shot says again what an earlier shot already said.',
    'graphics_back_to_back': 'Two graphics follow each other with no camera picture between them.',
    'all_graphics': 'Every shot of this gap is a graphic, with nothing from the footage or a scene.',
    'graphics_run': 'Graphics run for more than 8 seconds here without a camera picture.',
    'claim_visible_graphic': 'This graphic shows something a camera could film.',
    'supplied_missing': 'This shot shows a logo or a brand picture, and its file has not been given yet.',   # release 3, C3 (SK, 20 Nov 2026): raised by the visuals stage, at the plan
}
WARNING_TECHNICAL = ('activity_missing', 'ambient_missing', 'camera_reason_missing', 'carries_over_missing', 'changes_missing', 'claims_missing', 'depicts_missing',
                     'element_size_missing', 'end_state', 'evidence_missing', 'facts_missing', 'footage_identity', 'frozen_share', 'light_missing', 'min_s_missing',
                     'passer_by', 'short_route', 'spec_missing', 'spec_proportions_missing', 'spec_unresearched', 'state_changed', 'style_missing',
                     'technique_unnamed', 'container_unnamed', 'script_person_missing',   # design/149 B5, B9; design/151 Q4
                     'size_open', 'size_repeat', 'size_close_first', 'look_alike', 'look_only',   # design/207 (SK, 16 Nov 2026): moved from the operator's list; look_only and passer_by are no longer raised, kept so old answers load
                     'material_bare', 'compare_not_person', 'view_missing', 'look_wide', 'extra_repeated', 'animals_many', 'same_setup',
                     'cue_late', 'cue_twice',   # release 1 of 27 Nov 2026, phase 3 parts E and F: raised by the visuals stage (`cue_warnings`)
                     'people_alike', 'palette_missing',   # raised by the visuals stage: every pair of people whose descriptions read alike, before the reference round refuses them
                     'camera_words', 'camera_on_video', 'camera_move_rule', 'nothing_moves', 'continues_apart', 'end_change_large',   # fix set M1, M2, M4 (19 Nov 2026): settled with the plan, not at the build
                     'labels_missing',   # release 3, C4 (SK, 20 Nov 2026): a drawn shot that carries text and lists no labels, named at the plan
                     'camera_flow', 'icon_kind', 'icons_painted',   # idle set of 5 Dec 2026 (item 12): raised by the visuals stage since 19 Nov and 2 Dec, and never listed, so an answer to them was refused
                     'answer_unknown')   # the same set: an answer that names no warning (`unknown_answers`)


def join_out_due(source_gaps, gap_id, film_frames):
    """SK, 23 Nov 2026 (no footage, release 4, V5): the last shot of a gap names its join out only when a camera cut follows the gap: not when
    another gap starts where it ends (the next shot's join in decides), and not when the film ends there."""
    end = (source_gaps.get(gap_id) or {}).get('end_frame')
    return not (end is not None and (any(g.get('start_frame') == end for k, g in source_gaps.items() if k != gap_id) or (film_frames and end >= film_frames)))


def supplied_warnings(plan):
    """SK, 23 Nov 2026 (release 3, F15, F18): the operator's own picture fills a still shot only (refused elsewhere); the same picture may be
    shown in two shots, with a warning when the second comes straight after the first or has the same framing."""
    flat = lambda v: ' '.join(str(v or '').lower().split())
    shots = sorted((sh for gap in plan['gaps'] for scene in all_scenes(gap) for sh in scene['shots']), key=lambda s: s['start_frame'])
    out, seen = [], {}
    for n, sh in enumerate(shots):
        name = flat(sh.get('supplied'))
        if not name:
            continue
        need(sh['visual_type'] == 'image', f"shot {sh['id']}: `supplied` names the operator's own picture, and that fills a still shot only (visual_type image).")
        first = next((f for m, f in seen.get(name, []) if m == n - 1 or flat(f.get('framing')) == flat(sh.get('framing'))), None)
        if first:
            out.append({'shot_id': sh['id'], 'kind': 'supplied_repeat', 'message': f"shot {sh['id']} shows the operator's picture {sh['supplied']} again, after {first['id']}, straight after it or with the "
                                                                                 'same framing: give the second showing another framing or another place, or keep it with the operator\'s word'})
        seen.setdefault(name, []).append((n, sh))
    return out


def unknown_answers(plan):
    """Idle set of 5 Dec 2026 (item 12; flags warn, do not block): one warning for each shot whose warning_answers name a kind that is no
    warning's, with the nearest real name when one is close. The older way (the whole plan refused, one name a round) is removed: an answer is
    optional, so a misspelt one is said and not counted."""
    import difflib
    known = list(WARNING_PLAIN) + list(WARNING_TECHNICAL)
    out = []
    for gap in plan['gaps']:
        for scene in all_scenes(gap):
            for shot in scene['shots']:
                bad = list(dict.fromkeys(a['kind'] for a in shot.get('warning_answers') or [] if a['kind'] not in known))
                if bad:
                    names = ', '.join(repr(k) + (f' (nearest: {near[0]})' if (near := difflib.get_close_matches(k, known, 1, 0.6)) else '') for k in bad)
                    out.append({'shot_id': shot['id'], 'kind': 'answer_unknown',
                                'message': f"shot {shot['id']}: warning_answers names {names}: no kind of warning, so the answer is not counted. Answer a warning by the "
                                           '`kind` this check returns with it, or take the answer out.'})
    return out


def answer_warnings(plan, warnings):
    """design/124 Change 7: a warning counts as answered when its shot (else its scene, its gap, else any shot of the plan) has a warning_answers entry of its kind."""
    where = {}
    for gap in plan['gaps']:
        for scene in all_scenes(gap):
            for shot in scene['shots']:
                answers = {}
                for a in shot.get('warning_answers') or []:
                    if a['kind'] in WARNING_PLAIN or a['kind'] in WARNING_TECHNICAL:   # idle set of 5 Dec 2026 (item 12): a name that is no warning's answers nothing (`unknown_answers` says so)
                        answers[a['kind']] = a['answer']
                where[('shot', shot['id'])] = answers
                for k in (('scene', scene['id']), ('gap', gap['gap_id']), ('plan',)):
                    where[k] = {**answers, **where.get(k, {})}
    for w in warnings:
        at = ('shot', w['shot_id']) if w.get('shot_id') else ('scene', w['scene_id']) if w.get('scene_id') else ('gap', w['gap_id']) if w.get('gap_id') else ('plan',)
        answer = (where.get(at) or {}).get(w.get('kind'))
        w['answered'] = answer is not None or w.get('kind') in ('camera_move_proposed', 'camera_move_short', 'camera_move_opposing', 'camera_move_zoom_cost')   # row 666: notes that need no answer are not counted as unanswered
        if answer is not None:
            w['answer'] = answer
    return warnings


def gap_digest(plan, gap):
    """Only relevant elements invalidate a gap; descriptive edits elsewhere do not."""
    used = {eid for scene in all_scenes(gap) for shot in scene['shots'] for eid in shot['element_ids']}
    content = {'foundation': plan['foundation'], 'gap': note_free_gap(gap),   # design/101, 103: the notes need no re-acceptance
               'elements': note_free_elements([e for e in plan['elements'] if e['id'] in used])}
    if plan.get('sequence_rules'): content['sequence_rules'] = plan['sequence_rules']
    return digest(content)


def gap_own_digest(plan, gap):
    """design/191: the gap's own content alone (the gap and the elements it uses, without their notes): `gap_digest` without the part every gap shares."""
    used = {eid for scene in all_scenes(gap) for shot in scene['shots'] for eid in shot['element_ids']}
    return digest({'gap': note_free_gap(gap), 'elements': note_free_elements([e for e in plan['elements'] if e['id'] in used])})


def shared_digest(plan):
    """design/191: the part every gap shares (the foundation and the sequence rules)."""
    return digest({'foundation': plan['foundation'], **({'sequence_rules': plan['sequence_rules']} if plan.get('sequence_rules') else {})})


def all_scenes(gap):
    return [scene for choice in gap.get('choices', []) for scene in choice['scenes']] if gap.get('choices') else gap['scenes']


def chosen_scenes(gap, selection):
    if not gap.get('choices'): return gap['scenes']
    identity = (selection or {}).get('choice_id')
    choice = next((c for c in gap['choices'] if c['id'] == identity), None)
    need(choice, 'Resolve the focused visual alternative before accepting this gap.')
    return choice['scenes']
