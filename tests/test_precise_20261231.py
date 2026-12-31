"""[2026-12-31 사용자 "2~5번 정밀하게"] 건 뒤 신호 바뀜 · 교체 타이밍 · 재시작 상태 · 초기화하면 부스트 풀림"""
import sys
import types

from services.prediction import auto_swap, daily_live, pattern_log as pl
from tests.test_martin_rest import _load
from tests.test_pattern_log import _ox, _setup


def test_record_uses_actual_bet_color_when_pick_changed_after_bet(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)          # 홀수 블록은 봇이 RED 를 건 것으로
    pl.note(101, _ox([100], 'R', []), {'daily_mix': 'BLACK', 'daily_recv_on': False})   # 건 뒤 서버 신호가 BLACK 으로 바뀜
    pl.note(102, _ox([100, 101], 'RB', []), {'daily_mix': None})
    row = pl.rounds()[-1]
    assert row['gid'] == 101 and row['bet'] == 'RED'
    assert row['pick'] == 'RED' and row['pick_late'] == 'BLACK'


def test_record_keeps_pick_when_no_bet(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch)
    pl.note(102, _ox([101], 'R', []), {'daily_mix': 'BLACK'})
    pl.note(103, _ox([101, 102], 'RB', []), {'daily_mix': None})
    row = pl.rounds()[-1]
    assert row['pick'] == 'BLACK' and 'pick_late' not in row


def test_finished_round_is_in_recent_before_slow_work(tmp_path, monkeypatch):
    """지난 블록은 note() 가 넘어가는 순간 최근 목록에 있어야 한다 (연습 데스크 계산을 기다리지 않음) · 두 번 들어가면 안 됨."""
    _setup(tmp_path, monkeypatch)
    seen = {}
    pr = types.ModuleType('services.practice')
    pr.on_round = lambda snap: seen.setdefault('gids', [r['gid'] for r in pl._recent])
    monkeypatch.setitem(sys.modules, 'services.practice', pr)
    import services
    monkeypatch.setattr(services, 'practice', pr, raising=False)
    pl.note(101, _ox([100], 'R', []), {'daily_mix': 'RED'})
    pl.note(102, _ox([100, 101], 'RB', []), {'daily_mix': None})
    assert seen['gids'] == [101]
    assert [r['gid'] for r in pl._recent] == [101]


def test_pin_sets_frozen_pick_to_bet_color():
    daily_live._live[777001] = {'daily_mix': 'BLACK'}
    try:
        daily_live.pin(777001, 'RED')
        assert daily_live._live[777001]['daily_mix'] == 'RED'
        daily_live.pin(777002, 'RED')          # 없는 블록은 만들지 않음
        assert 777002 not in daily_live._live
    finally:
        daily_live._live.pop(777001, None)
        daily_live._audit.pop(777001, None)


def test_swap_waits_when_block_already_bet(monkeypatch):
    bl = types.ModuleType('services.bet_log')
    bl.placed = lambda g: 'RED' if g == 500 else None
    monkeypatch.setitem(sys.modules, 'services.bet_log', bl)
    import services
    monkeypatch.setattr(services, 'bet_log', bl, raising=False)
    assert auto_swap._already_bet(500) is True
    assert auto_swap._already_bet(501) is False
    assert auto_swap._already_bet(None) is False


def test_rest_ends_at_once_when_boost_is_reset(monkeypatch):
    """부스트 대기 중에 초기화(단계 0)하면 남은 블록을 기다리지 않고 바로 풀린다."""
    desk = {'martinStep': 0}
    ev = []
    ns = _load(monkeypatch, desk, ev)
    step = ns['martin_rest_step']
    from services.prediction import rules as _r
    monkeypatch.setattr(_r, 'num', lambda k: {'martin_rest_k': 3, 'martin_rest_n': 8, 'martin_rest_win': 1}[k])
    monkeypatch.setattr(_r, 'on', lambda k: True)
    desk['martinStep'] = 3
    assert step(101)['left'] == 8
    assert step(102)['left'] == 7
    desk['martinStep'] = 0                 # 사용자가 초기화
    ns['_mrest']['zero_since'] = 1         # 0이 2초 넘게 이어짐
    assert step(103) is None
    assert ns['_mrest']['until'] == 0 and ns['_mrest']['armed'] is True
    desk['martinStep'] = 1
    assert step(104) is None               # 새 부스트 1연패: 대기 아님


def test_reset_clears_boost_step():
    from services import remote_desk as desk
    desk.report({'martinStep': 7})
    told = desk.command({'action': 'reset', 'saveBook': False})
    assert told['martinStep'] == 0


def test_keep_is_silent_in_tests(tmp_path):
    from services.prediction import keep
    keep.save('zzz_test', {'a': 1})
    assert keep.load('zzz_test', 'none') == 'none'


def test_midnight_does_not_repick_when_auto_swap_on(monkeypatch):
    """자정에 날짜만 바뀌었으면(자동 교체 켜짐) 채굴기 묶음을 그대로 둔다. 자동 교체가 꺼져 있으면 예전처럼 새로 고른다."""
    from datetime import datetime
    from services.prediction import daily_combo as dc
    monkeypatch.setattr(dc, 'PICK_FILE', None)
    calls = []
    monkeypatch.setattr(dc, 'select_set', lambda *a, **k: (calls.append(1) or [{'key': f'k{len(calls)}'}], 'r', [], None, None))
    monkeypatch.setattr(dc, '_replace_slots', lambda *a, **k: None)
    old = dict(dc._cache)
    try:
        dc._cache.update(day=None, sig=None, picked=None)
        monkeypatch.setattr(dc, '_auto_swap_on', lambda: True)
        a = dc.pick_today(['s1'], [], [], now=datetime(2026, 12, 31, 23, 59), since=10)
        b = dc.pick_today(['s1'], [], [], now=datetime(2027, 1, 1, 0, 0), since=20)
        assert len(calls) == 1 and b is a and dc._cache['day'] == '2027-01-01'
        monkeypatch.setattr(dc, '_auto_swap_on', lambda: False)
        dc.pick_today(['s1'], [], [], now=datetime(2027, 1, 2, 0, 0), since=30)
        assert len(calls) == 2
    finally:
        dc._cache.clear(); dc._cache.update(old)


def test_joker_recent_window(monkeypatch):
    """조커 뒤 3장 쉼: 조커가 100번이면 101(원래 신호 없음)~104번까지 쉬고 105번부터 다시."""
    from services import practice as pr
    import services.game_state as gs
    cards = {100: {'joker': True}}
    monkeypatch.setattr(gs.state, 'card', lambda g: cards.get(g, {'number': 5, 'joker': False}))
    assert [g for g in range(99, 107) if pr._joker_recent(g, 3)] == [101, 102, 103, 104]


def test_desk_14_2_exists_and_sorts_after_14_1():
    from services import practice_engine as eng
    pz = eng.PRESETS['hilo_cap4_even_jk3']
    base = eng.PRESETS['hilo_cap4_even']
    assert pz['fixed_no'] == '14-2' and pz['jk_rest'] == 3
    assert all(pz[k] == base[k] for k in ('martin', 'cap', 'even', 'hilo'))


def test_rb_stop_on_win_sends_alert_once(monkeypatch):
    from services import remote_desk as desk, stop_alert
    sent = []
    monkeypatch.setattr(stop_alert, 'rb_stopped', lambda p=None: sent.append(p))
    desk.report({'betState': 'RED 성공 +4850원', 'sessionProfit': 4850})
    assert sent == []
    desk.report({'betState': '맞춰서 멈춤', 'sessionProfit': 24250})
    desk.report({'betState': '맞춰서 멈춤', 'sessionProfit': 24250})   # 같은 상태 반복 보고엔 또 안 보냄
    assert sent == [24250]


def test_stop_alert_text_and_dedup(monkeypatch):
    from services import stop_alert, remote_desk
    monkeypatch.setattr(remote_desk, 'public', lambda: {})        # 텔레그램 설정 없으면 조용히 넘어감
    stop_alert._last.clear()
    assert stop_alert.rb_stopped(10000) is False
    assert stop_alert.rb_stopped(10000) is False
    assert stop_alert._c(-15000) == '-1.5C'


def test_rb_stop_alert_does_not_deadlock_with_real_notify(monkeypatch):
    """실제 stop_alert(데스크 public() 호출)로 보고해도 서버가 멈추지 않아야 한다 (2026-12-31 17:06 교착)."""
    import threading
    from services import remote_desk as desk, stop_alert
    stop_alert._last.clear()
    desk.report({'betState': '진행'})
    done = []
    th = threading.Thread(target=lambda: done.append(desk.report({'betState': '맞춰서 멈춤', 'sessionProfit': 100})), daemon=True)
    th.start(); th.join(5)
    assert done, '보고가 5초 안에 안 끝남 (잠금 교착)'
    assert desk.public() is not None


def test_desk_14_3_is_14_with_joker_rest():
    from services import practice_engine as eng
    pz, base = eng.PRESETS['hilo_cap4_jk3'], eng.PRESETS['hilo_cap4']
    assert pz['fixed_no'] == '14-3' and pz['jk_rest'] == 3 and not pz.get('even')
    assert all(pz[k] == base[k] for k in ('martin', 'cap', 'hilo'))
    assert len('HL한도조커쉼0.5먹기(14-3)') <= 20
