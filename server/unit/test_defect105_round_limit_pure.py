"""Defect 105 (hotfix 0.147.4, SK 16 Dec 2026): raise reference-round and page-answer list limits from 80 to 120
so longer films (e.g. VW-40 with 96 reference things) are not blocked at proposals, looks, page record, or step 2."""
import pytest
from pydantic import ValidationError

from app.main import Looks, PageAnswer, PageAnswers, RoundLooks, RoundRewrite, RoundStart, RoundThings

RID = '00000000-0000-0000-0000-000000000001'


def test_round_and_page_models_accept_120_and_reject_121():
    ans = PageAnswer(key='ref:E1', choice='use')
    assert len(RoundStart(request_id=RID, elements=[{'id': f'E{i}'} for i in range(120)]).elements) == 120
    assert len(PageAnswers(request_id=RID, answers=[ans] * 120).answers) == 120
    assert len(Looks(request_id=RID, by='claude', things=[{'id': f'E{i}'} for i in range(120)]).things) == 120
    assert len(RoundLooks(request_id=RID, sets=[{'id': f'E{i}'} for i in range(120)]).sets) == 120
    assert len(RoundRewrite(request_id=RID, rows=[{'id': f'E{i}'} for i in range(120)]).rows) == 120
    assert len(RoundThings(request_id=RID, rows=[{'id': f'E{i}'} for i in range(120)]).rows) == 120

    for cls, kwargs in (
        (RoundStart, {'elements': [{'id': 'E1'}] * 121}),
        (PageAnswers, {'answers': [ans] * 121}),
        (Looks, {'by': 'claude', 'things': [{'id': 'E1'}] * 121}),
        (RoundLooks, {'sets': [{'id': 'E1'}] * 121}),
        (RoundRewrite, {'rows': [{'id': 'E1'}] * 121}),
        (RoundThings, {'rows': [{'id': 'E1'}] * 121}),
    ):
        with pytest.raises(ValidationError):
            cls(request_id=RID, **kwargs)
