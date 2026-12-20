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


def test_flip_hold_keeps_state_until_middle(tmp_path, monkeypatch):
    from services.prediction import receiver
    monkeypatch.setattr(receiver, 'FILE', str(tmp_path / 'r.json'))
    for k in ('flip_hist', 'reset_gid', 'on', 'gid', 'stage', 'at', 'flip_hold', 'pickoff'):
        monkeypatch.setitem(receiver._st, k, receiver._st.get(k) if k not in ('flip_hist',) else [])
    monkeypatch.setitem(receiver._st, 'pickoff', False)
    receiver.set_on(False, 1)
    receiver.set_flip_hold(True)
    assert receiver.flip_step(2, 0.30, 0.45, 0.52) is None      # 30%여도 교체 직후엔 OFF 유지
    assert receiver.get()['on'] is False and receiver.flip_hold() is True
    assert receiver.flip_step(3, 0.48, 0.45, 0.52) is None      # 중간으로 들어옴 → 유지 풀림
    assert receiver.flip_hold() is False
    assert receiver.flip_step(4, 0.44, 0.45, 0.52)[0] == 'on'   # 이제부터 % 대로
    receiver.pop_events()
