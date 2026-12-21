from services.prediction import flip_auto, rules


def _res(cur, best):
    return {'ok': True, 'rounds': 999, 'current': cur, 'best': best}


C = {'on': 45, 'off': 52, 'l5': 1.9, 'l4': 3.4, 'max': 8}


def test_changes_only_when_clearly_better():
    d = flip_auto.decide(_res(C, {'on': 40, 'off': 58, 'l5': 0.7, 'l4': 2.4, 'max': 7}), 10_000, 0, 60)
    assert d[:2] == (40, 58) and '45/52 → 40/58' in d[2]
    # 조금만 나음 → 그대로
    assert flip_auto.decide(_res(C, {'on': 40, 'off': 58, 'l5': 1.7, 'l4': 2.4, 'max': 7}), 10_000, 0, 60) is None
    # 최장 연패가 늘면 → 그대로
    assert flip_auto.decide(_res(C, {'on': 40, 'off': 58, 'l5': 0.5, 'l4': 2.4, 'max': 9}), 10_000, 0, 60) is None
    # 같은 값 → 그대로
    assert flip_auto.decide(_res(C, dict(C)), 10_000, 0, 60) is None


def test_hold_after_change():
    best = {'on': 40, 'off': 58, 'l5': 0.7, 'l4': 2.4, 'max': 7}
    assert flip_auto.decide(_res(C, best), 1000 + 59 * 60, 1000, 60) is None
    assert flip_auto.decide(_res(C, best), 1000 + 60 * 60, 1000, 60) is not None
    assert flip_auto.decide({'ok': False}, 10_000, 0, 60) is None


def test_rule_defaults():
    assert rules.SPEC['r_flip_auto'][0] is False
    assert rules.NUM_SPEC['flip_auto_hold'][0] == 60
