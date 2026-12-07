"""실행: python -m pytest tests  (또는 python tests/test_run_impact.py)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.run_impact import color_runs, pattern_type, run_impact  # noqa: E402

R, B, J = 'RED', 'BLACK', None
M = {'정': True, '꺽': False, '?': None}


def _cards(spec):
    """'R정 R꺽 J? B정' → 카드 목록 (J = 조커)."""
    out = []
    for i, tok in enumerate(spec.split(), start=1):
        color = {'R': R, 'B': B, 'J': J}[tok[0]]
        out.append({'gameID': i, 'color': color, 'match': M[tok[1]]})
    return out


def test_pattern_type():
    assert pattern_type('정꺽정꺽') == '퐁당형'
    assert pattern_type('정정꺽꺽') == '2개씩형'
    assert pattern_type('꺽정정꺽꺽') == '2개씩형'
    assert pattern_type('정정정정') == '줄형'
    assert pattern_type('정정정꺽') == '혼합'
    assert pattern_type('정?') == '미확인'


def test_color_runs_skip_joker():
    runs = color_runs(_cards('R정 R꺽 J? R정 B꺽'))
    assert [(r['color'], r['length'], r['pattern']) for r in runs] == [(R, 3, '정꺽정'), (B, 1, '꺽')]


def test_same_length_stats_and_next():
    # 레드2(정정) 블랙1 레드2(정꺽) 블랙1 레드2(정정) 블랙1 | 진행 중 레드2(정정)
    a = run_impact(_cards('R정 R정 B꺽 R정 R꺽 B꺽 R정 R정 B정 R정 R정'))
    assert a['current']['length'] == 2 and a['current']['pattern'] == '정정'
    same = a['same_color']
    assert same['samples'] == 3
    assert same['patterns'][0] == {'key': '정정', 'count': 2, 'ratio': 0.667}
    assert [r['pattern'] for r in same['recent']] == ['정정', '정꺽', '정정']
    # 과거 '레드 2개째 + 정정' 다음 카드: 꺽(블랙), 정(블랙) → 2번 모두 줄 끊김
    nxt = a['next']['prefix']
    assert nxt['samples'] == 2 and nxt['continue_ratio'] == 0
    assert {x['key']: x['count'] for x in nxt['match']} == {'꺽': 1, '정': 1}


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
