from datetime import datetime

from services.prediction import auto_swap, rules


def test_timed_due():
    now = datetime(2026, 12, 21, 8, 0, 0)
    assert auto_swap.timed_due('2026-12-21 07:29:59', now, 30) is True
    assert auto_swap.timed_due('2026-12-21 07:31', now, 30) is False
    assert auto_swap.timed_due('2026-12-21 07:30:00', now, 30) is True
    assert auto_swap.timed_due(None, now, 30) is True


def test_timed_rule_defaults():
    assert rules.SPEC['c_timed_swap'][0] is False
    assert rules.NUM_SPEC['timed_swap_min'][0] == 30


def test_check_timed_off_by_default(monkeypatch):
    monkeypatch.setattr(rules, 'on', lambda k: False)
    assert auto_swap.check_timed({}, 1) is None
