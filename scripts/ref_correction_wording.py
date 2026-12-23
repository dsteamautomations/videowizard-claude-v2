"""Row 627 (SK, 22 Dec 2026; VW-43 shot 1.3): one-line instruction in visuals `later`
saying that when a reference correction returns `affected_shots` and changes what the thing is
or how it is seen, the plan description is brought in line and the operator is asked once."""

ANCHOR = (
    'Every candidate is shown to the operator (`vw visuals fetch --ref R`) and approved by its exact hash '
    'with their words (`vw visuals approve --ref R --sha <sha> --quote "…"`).'
)
ADD = (
    " When an operator's correction on a reference returns `affected_shots` and changes what the thing is or how it is seen, "
    "bring the plan's description in line, ask the operator once with the list and redo cost, and record the answer "
    '(`vw visuals correction --element E --decision change|leave --quote "<their words>"`); no redo without their yes.'
)


def apply(prompt, parts):
    later = next(p for p in parts if p['name'] == 'later')
    assert ANCHOR in later['text'], 'ref_correction_wording: anchor not found'
    later['text'] = later['text'].replace(ANCHOR, ANCHOR + ADD, 1)
    return prompt
