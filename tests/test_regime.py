"""실행: python tests/test_regime.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.analysis.regime import sense  # noqa: E402
import pytest  # noqa: E402
from services.analysis import regime as _rg  # noqa: E402


@pytest.fixture(autouse=True)
def _rule_thresholds(monkeypatch):
    """규칙·색전환 문턱을 예전 값으로 고정해 로직만 검증한다(기본 설정과 분리)."""
    monkeypatch.setattr(_rg, 'REGIME_RULE_PAST', 2)
    monkeypatch.setattr(_rg, 'REGIME_USE_N', 2)


def _flow(spec):
    """[(색, 길이)] 를 오래된 순으로 이어 붙인다. 마지막 구간이 진행 중."""
    flow, gid = [], 1
    for color, n in spec:
        for _ in range(n):
            flow.append((gid, color))
            gid += 1
    return flow


def test_3222_is_shape_mode_and_a_rule_after_it_repeats():
    once = _flow([('RED', 3), ('BLACK', 2), ('RED', 2), ('BLACK', 2), ('RED', 1)])
    first = sense(once)
    assert first['name'] == '그림' and first['text'] == '3-2-2-2' and first['color'] is None
    twice = _flow([
        ('RED', 3), ('BLACK', 2), ('RED', 2), ('BLACK', 2),
        ('RED', 4),
        ('BLACK', 3), ('RED', 2), ('BLACK', 2), ('RED', 2),
        ('BLACK', 1),
    ])
    second = sense(twice)
    assert second['name'] == '그림' and second['past'] == 1
    thrice = _flow([
        ('RED', 3), ('BLACK', 2), ('RED', 2), ('BLACK', 2), ('RED', 4),
        ('BLACK', 3), ('RED', 2), ('BLACK', 2), ('RED', 2), ('BLACK', 5),
        ('RED', 3), ('BLACK', 2), ('RED', 2), ('BLACK', 2), ('RED', 1),
    ])
    third = sense(thrice)
    assert third['name'] == '규칙' and third['past'] >= 2 and third['color'] == 'RED'


def test_long_runs_are_a_streak_and_noise_is_ordinary():
    streak = sense(_flow([('RED', 4), ('BLACK', 5), ('RED', 3), ('BLACK', 4)]))
    assert streak['name'] == '연속줄' and streak['lead'] == 'color' and streak['color'] is None
    noise = sense(_flow([('RED', 1), ('BLACK', 1), ('RED', 1), ('BLACK', 1), ('RED', 1), ('BLACK', 2)]))
    assert noise['name'] == '보통'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
