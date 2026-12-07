"""실행: python -m pytest tests  (또는 python tests/test_research_plain.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.research.plain import latest, result_text, rule_text  # noqa: E402


def test_rule_text_has_no_codes():
    t = rule_text({'when': {'state': ['line_2'], 'match_last': 'JK', 'cur_run': [2, None]}, 'predict': 'flip'})
    assert t == '같은 색이 2개째 이어질 때 · 최근 정/꺽이 옛날부터 꺽, 정 · 같은 색이 2개 이상 이어짐 이면 다음 카드는 색이 바뀜'
    g = rule_text({'when': {'groups': [[2, 2], None, [3, None]]}, 'predict': 'same'})
    assert g.startswith('직전 묶음 2줄 · 그 전전 묶음 3줄 이상')


def _h(train, test, adopted=False, verdict='x'):
    return {'rule': {'when': {'state': ['pong']}, 'predict': 'same'}, 'adopted': adopted,
            'result': {'train': train, 'test': test, 'p': 0.05, 'verdict': verdict}}


def test_result_text():
    assert '26번뿐' in result_text(_h({'n': 26, 'rate': 0.6}, {'n': 20, 'rate': 0.6}))
    assert '우연이었던' in result_text(_h({'n': 40, 'rate': 0.6}, {'n': 25, 'rate': 0.5}))
    assert result_text(_h({'n': 40, 'rate': 0.6}, {'n': 25, 'rate': 0.62}, adopted=True)).startswith('통과')


def test_latest_uses_last_ok_session():
    s = [{'status': 'ok', 'at': 1, 'plain': '쉬운 말', 'hypotheses': [_h({'n': 1, 'rate': 1}, {'n': 0, 'rate': None})]},
         {'status': 'error', 'at': 2}]
    out = latest(s, [])
    assert out['plain'] == '쉬운 말' and out['tried'] == 1 and out['adopted'] == 0 and out['active'] == []


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
