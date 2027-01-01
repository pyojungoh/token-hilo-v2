"""[사용자 요청 2026-12-28] 연습 모드 — 서버 연습 데스크."""
import json

import pytest
import time as _time
NOW_MS = int(_time.time() * 1000) + 60000   # [2026-12-30] 실전 기록 시각은 '연결 시각 이후'여야 집계됨 → 항상 미래 시각으로

from services import practice


@pytest.fixture(autouse=True)
def _tmp(tmp_path, monkeypatch):
    monkeypatch.setattr(practice, 'STATE_FILE', str(tmp_path / 'practice.json'))
    monkeypatch.setattr(practice, 'ROWS_FILE', str(tmp_path / 'practice_rows.jsonl'))
    practice._reset_for_test()
    yield
    practice._reset_for_test()


def _round(gid, pick, actual):
    practice.on_round({'gid': gid, 'pick': pick, 'actual': actual, 't': 1.0})


def test_default_desk_100c_home_plan():
    s = practice.summary()
    assert len(s) == 1 and s[0]['name'] == '연습' and s[0]['balance'] == 100 and s[0]['plan'][0] == 0.5


def test_win_and_lose_moves_balance_and_step():
    _round(1, 'RED', 'RED')          # 0.5 성공 → +0.485
    _round(2, 'RED', 'BLACK')        # 0.5 실패 → 1단계
    _round(3, 'RED', 'JOKER')        # 조커 = 실패 (1C) → 2단계
    s = practice.summary()[0]
    assert s['step'] == 2 and s['lose_run'] == 2
    assert abs(s['balance'] - (100 + 0.485 - 0.5 - 1)) < 0.01
    assert s['bets'] == 3 and s['wins'] == 1


def test_skips_rest_blocks_and_duplicates():
    _round(1, None, 'RED')           # 쉼: 건너뜀
    _round(2, 'RED', 'RED')
    _round(2, 'RED', 'RED')          # 같은 블록 두 번: 한 번만
    _round(1, 'RED', 'RED')          # 지난 블록: 무시
    assert practice.summary()[0]['bets'] == 1


def test_full_plan_fail_counts_down_and_restarts():
    practice.create('넉넉', 1000, 'home')
    for g in range(1, 10):           # 9단계 전부 실패
        _round(g, 'RED', 'BLACK')
    s = {x['name']: x for x in practice.summary()}['넉넉']
    assert s['downs'] == 1 and s['step'] == 0 and s['max_lose'] == 9
    assert abs(s['balance'] - 1000) < 0.01 and s['refills'] == 1 and abs(s['total_pl'] + 113.25) < 0.01
    # 기본 데스크(100C)는 8단계까지 75.5C 잃고 9단계 37.75C 가 잔고(24.5C)보다 커서 '잔고 부족' 다운 → 100C 충전
    d = {x['name']: x for x in practice.summary()}['연습']
    assert d['downs'] == 1 and abs(d['balance'] - 100) < 0.01 and d['max_lose'] == 8 and d['refills'] == 1
    assert abs(d['total_pl'] - (-100)) < 0.01
    # 충전 뒤 같은 블록은 다시 안 세고, 다음 블록부터 0.5C 로 이어감 (매 판 다운으로 세던 버그 방지)
    _round(10, 'RED', 'BLACK')
    d = {x['name']: x for x in practice.summary()}['연습']
    assert d['downs'] == 1 and abs(d['balance'] - 99.5) < 0.01


def test_balance_short_counts_down():
    practice.create('작은', 5, 'home')
    for g in range(1, 6):            # 0.5·1·1.75 실패(3.25) → 다음 3.5 > 잔고 1.75 → 다운
        _round(g, 'RED', 'BLACK')
    d = {x['name']: x for x in practice.summary()}['작은']
    assert d['downs'] >= 1 and d['step'] in (0, 1, 2)


def test_create_reset_remove():
    assert practice.create('비교', 50, 'office')['ok']
    assert not practice.create('비교', 50, 'office')['ok']
    _round(1, 'RED', 'BLACK')
    assert practice.reset('비교')['ok']
    d = {x['name']: x for x in practice.summary()}['비교']
    assert d['balance'] == 50 and d['bets'] == 0 and d['plan'][-1] == 50
    assert practice.remove('비교')['ok']
    assert [x['name'] for x in practice.summary()] == ['연습']


def test_run_off_skips_rounds():
    _round(1, 'RED', 'RED')
    assert practice.run('연습', False)['ok']
    _round(2, 'RED', 'BLACK')
    s = practice.summary()[0]
    assert s['bets'] == 1 and not s['on']
    practice.run('연습', True)
    _round(3, 'RED', 'BLACK')
    assert practice.summary()[0]['bets'] == 2


def test_profile_desk_computes_own_pick(monkeypatch):
    """[3단계] 프로필 데스크(역방향 고정)는 서버 신호와 상관없이 자기 설정으로 건다."""
    from services import practice_engine as engine
    monkeypatch.setattr(practice, '_server_cfg', lambda: engine.base_cfg({'r_arrow': True, 'arrow_pct': 8}, False))
    from services import practice_engine2 as engine2   # [2026-12-31] '한 가지만 다르게' 데스크는 계산기 2로 옮김
    monkeypatch.setattr(practice, '_server_cfg2', lambda: engine2.base_cfg({'r_arrow': True, 'arrow_pct': 8}, False))
    practice._rows_loaded = True
    practice._rows.clear()
    assert practice.create('역고정', 100, 'home', '', 'recv_only')['ok']
    for g in range(1, 8):
        # 서버 신호 RED(쉼일 수도) · 정방향 RED · 역방향 BLACK · 실제 BLACK → 역고정 데스크만 성공
        practice.on_round({'gid': g, 'pick': 'RED' if g % 2 else None, 'normal': 'RED', 'recv': 'BLACK', 'actual': 'BLACK',
                           'mode': 'normal', 'since': 1, 'combo_w': 0.5, 'combo_100r': 0.5, 't': 1.0 + g})
    d = {x['name']: x for x in practice.summary()}
    assert d['역고정']['wins'] >= 1 and d['역고정']['bets'] >= 1
    assert d['역고정']['preset_label'] == '역방향 고정'
    assert d['연습']['wins'] == 0 and d['연습']['bets'] == 4   # 서버 그대로: 신호 난 4번만, 전부 실패


def test_hilo_rules():
    # [2026-12-29] 하이로우 연습: 3·4·5 → HI, J·Q·K → LO, 나머지·조커 쉼 · 동수·조커 패 · A 가 가장 높음
    from services import practice as P
    assert P.hilo_pick({'number': 3}) == 'HI' and P.hilo_pick({'number': 13}) == 'LO'
    assert P.hilo_pick({'number': 7}) is None and P.hilo_pick({'number': 2}) is None and P.hilo_pick({'number': 5, 'joker': True}) is None
    assert P.hilo_result('HI', {'number': 5}, {'number': 1}) == (True, 1.5)        # A 는 5보다 높음
    assert P.hilo_result('HI', {'number': 5}, {'number': 5}) == (False, 1.5)       # 동수 패
    assert P.hilo_result('LO', {'number': 12}, {'number': 11}) == (True, 1.33)
    assert P.hilo_result('LO', {'number': 11}, {'number': 1}) == (False, 1.5)      # A 는 J 보다 높음
    assert P.hilo_result('HI', {'number': 3}, {'number': 9, 'joker': True}) == (False, 1.2)
    d = P._new('t', 100, 'office', preset='hilo_boost')
    P._apply(d, 1, 'HI', '9', 0, win=True, rate=1.5, flat=1.0); assert abs(d['balance'] - 100.5) < 1e-9 and d['step'] == 0
    for g in range(2, 12):
        P._apply(d, g, 'HI', '2', 0, win=False, rate=1.5, flat=1.0)
    assert d['step'] == 0 and d['downs'] == 0 and abs(d['balance'] - 90.5) < 1e-9   # 정액은 단계·다운 없음


def test_reset_all_and_run_all():
    # [2026-12-29 사용자] 전체 리셋 · 전체 멈춤/재개
    from services import practice as P
    P.create('a', 100, 'office', preset='server'); P.create('b', 100, 'office', preset='sz_rest')
    n0 = len(P._load())
    d = P._load()['a']; d['balance'] = 80; d['step'] = 3; d['day_pl'] = -20; P._save()
    r = P.run_all(False); assert r['ok'] and all(not x['on'] for x in P._load().values())
    r = P.reset_all(); assert r['ok'] and r['n'] == n0
    a = P._load()['a']; assert a['balance'] == 100 and a['step'] == 0 and a['day_pl'] == 0 and a['on'] is False
    P.run_all(True); assert all(x['on'] for x in P._load().values())


def test_hilo_rate_filter_and_per_rate(tmp_path):
    # [2026-12-29 사용자] 1.5만 · 배당별 개별 마틴
    from services import practice as P
    from services.game_state import state
    cards = {100: {'number': 5}, 101: {'number': 2, 'label': '2'}, 102: {'number': 3, 'label': '3'}, 103: {'number': 2, 'label': '2'},
             104: {'number': 11, 'label': 'J'}, 105: {'number': 1, 'label': 'A'}, 106: {'number': 5, 'label': '5'}, 107: {'number': 9, 'label': '9'}}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('r15', 100, 'office', preset='hilo_r15'); P.create('pr', 100, 'office', preset='hilo_perrate')
    for g in range(101, 108):
        P.on_round({'gid': g, 'pick': None, 'actual': 'RED', 't': 1.0})
    r15 = P._load()['r15']; pr = P._load()['pr']
    # 1.5만: 5→HI(2 ✗, 0.5) · 3→HI 는 1.2라 안 함 · J→LO(A ✗) · 5→HI(9 ✓) — 1.2·1.33 판은 기록 없음
    assert [x['rate'] for x in r15['rows']] == [1.5, 1.5, 1.5]
    # [2027-01-01 사용자 "금액을 조정 — 내 14번처럼"] 본전만 회수로 바뀜: 0.5/0.5 = 1 · 1.5/0.5 = 3 (전엔 2 · 6)
    assert r15['rows'][1]['amount'] == 1.0 and r15['rows'][2]['amount'] == 3.0
    # 배당별: 5→HI 1.5 ✗(0.5) · 3→HI 1.2 ✗(0.5, 따로) · J→LO 1.5 ✗ → 1.5 마틴은 1.0 · 5→HI 1.5 ✓ 3.0
    amts = [(x['rate'], x['amount']) for x in pr['rows']]
    assert amts == [(1.5, 0.5), (1.2, 0.5), (1.5, 1.0), (1.5, 3.0)]
    assert pr['by_rate']['1.2']['seq_loss'] == 0.5 and pr['by_rate']['1.5']['seq_loss'] == 0


def test_live_signal_matches_on_round(tmp_path):
    # [2026-12-29 사용자] 실전 연결: live_signal 이 말한 금액·신호 그대로 다음 판에 데스크가 건다
    from services import practice as P
    from services.game_state import state
    cards = {100: {'number': 5, 'label': '5', 'suit': '♦'}, 101: {'number': 2, 'label': '2', 'suit': '♠'}, 102: {'number': 11, 'label': 'J', 'suit': '♣'},
             103: {'number': 13, 'label': 'K', 'suit': '♦'}, 104: {'number': 5, 'label': '5', 'suit': '♥'}, 105: {'number': 9, 'label': '9', 'suit': '♠'}}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('r15', 100, 'office', preset='hilo_r15cap4')
    assert P.live_signal(101)['desk'] is None
    assert P.set_live('연습')['ok'] is False          # 색 데스크는 안 됨
    assert P.set_live('r15') == {'ok': True, 'live': 'r15'}
    sig = P.live_signal(101)
    assert (sig['pick'], sig['rate'], sig['amount'], sig['amount_won']) == ('HI', 1.5, 0.5, 5000)
    # [2026-12-29 "46,000원" 수정 뒤] 실전 금액은 '실제로 건 판'의 연패로 센다 → 봇이 건 기록(live_log)을 같이 넣어야 회수 금액이 올라감
    P.on_round({'gid': 101, 'pick': None, 'actual': 'RED', 't': 1.0})   # 5→HI, 2 나옴 ✗ 0.5
    P.live_log({'gameID': 101, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'delta': -5000, 'result': '2', 'at': NOW_MS})
    sig = P.live_signal(102)                                               # 직전 2 → 정배 없음
    assert sig['pick'] is None and '정배' in sig['why']
    P.on_round({'gid': 102, 'pick': None, 'actual': 'RED', 't': 1.0})
    sig = P.live_signal(103)                                               # 직전 J → LO 1.5 · (0.5+0.5)/0.5 = 2.0
    assert (sig['pick'], sig['amount'], sig['amount_won']) == ('LO', 2.0, 20000)
    P.on_round({'gid': 103, 'pick': None, 'actual': 'RED', 't': 1.0})   # K 나옴 ✗
    P.live_log({'gameID': 103, 'pick': 'LO', 'amount': 20000, 'rate': 1.5, 'delta': -20000, 'result': 'K', 'at': NOW_MS + 1000})
    sig = P.live_signal(104)                                               # 직전 K → LO 1.2 → 1.5만이라 안 함
    assert sig['pick'] is None and '1.2' in sig['why']
    P.on_round({'gid': 104, 'pick': None, 'actual': 'RED', 't': 1.0})
    sig = P.live_signal(105)                                               # 직전 5 → HI 1.5 · (2.5+0.5)/0.5 = 6.0
    assert (sig['pick'], sig['amount'], sig['amount_won']) == ('HI', 6.0, 60000)
    # 봇이 안 걸었던(꺼져 있던) 동안의 데스크 손실은 실전 금액에 안 들어감
    P.live_log({'gameID': 105, 'pick': 'HI', 'amount': 60000, 'rate': 1.5, 'delta': 30000, 'result': '9', 'at': NOW_MS + 2000})
    assert P.live_signal(105)['seq_loss'] == 0
    P.on_round({'gid': 105, 'pick': None, 'actual': 'RED', 't': 1.0})
    rows = P._load()['r15']['rows']
    assert [(r['pick'], r['amount']) for r in rows] == [('HI', 0.5), ('LO', 2.0), ('HI', 6.0)]
    assert sig['last']['gid'] == 103
    P.live_log({'gameID': 105, 'pick': 'HI', 'amount': 60000, 'at': 1798500000000})
    P.live_log({'gameID': 105, 'result': '9♠', 'delta': 30000, 'at': 1798500000000})
    ls = P.live_summary(); assert ls['desk'] == 'r15' and ls['rows'][-1]['delta'] == 30000 and ls['rows'][-1]['amount'] == 60000
    assert P.set_live('')['live'] is None and P.live_signal(106)['desk'] is None


def test_hilo_even_recovery(tmp_path):
    # [2026-12-29 사용자] 본전만 회수: 1.5 에서 지면 다음은 0.5/0.5 = 1.0 (지금 방식이면 2.0)
    from services import practice as P
    from services.game_state import state
    cards = {100: {'number': 5, 'label': '5'}, 101: {'number': 2, 'label': '2'}, 102: {'number': 11, 'label': 'J'}, 103: {'number': 1, 'label': 'A'}, 104: {'number': 5, 'label': '5'}, 105: {'number': 9, 'label': '9'}}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('e', 100, 'office', preset='hilo_no12cap4')
    for g in range(101, 106):
        P.on_round({'gid': g, 'pick': None, 'actual': 'RED', 't': 1.0})
    rows = P._load()['e']['rows']
    assert [(r['pick'], r['amount'], r['win']) for r in rows] == [('HI', 0.5, False), ('LO', 1.0, False), ('HI', 3.0, True)]
    assert abs(P._load()['e']['balance'] - 100.0) < 0.01   # 본전: −0.5 −1.0 +1.5 = 0


def test_live_goal_stops_bot(tmp_path, monkeypatch):
    # [2026-12-29 사용자] 목표 수익에 닿으면 봇 멈춤(pause) · 리셋하면 경과·집계 0부터
    from services import practice as P
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('r', 100, 'office', preset='hilo_r15cap4'); P.set_live('r')
    calls = []
    import services.remote_desk as RD
    monkeypatch.setattr(RD, 'command', lambda d: calls.append(d) or {'running': False, 'paused': True})
    import core.realtime as RT
    monkeypatch.setattr(RT.socketio, 'emit', lambda *a, **k: None)
    assert P.live_goal(target=1, limit=0)['target'] == 1.0
    P.live_log({'gameID': 1, 'pick': 'HI', 'amount': 5000, 'at': NOW_MS})
    P.live_log({'gameID': 1, 'result': '9', 'delta': 2500, 'at': NOW_MS})
    assert calls == []                              # 아직 0.25C
    P.live_log({'gameID': 2, 'pick': 'HI', 'amount': 20000, 'delta': 10000, 'result': '9', 'at': NOW_MS + 1000})
    s = P.live_summary(); assert '목표' in s['stopped'] and s['paused'] is True and calls == []   # HL만 정지, 봇(색)은 안 건드림
    assert P.live_signal(5)['why'].startswith('HL 정지')
    P.live_reset()
    s = P.live_summary(); assert s['total']['bets'] == 0 and s['stopped'] == '' and s['since'] > 0
    # HL 버튼: 재개 → 회수 끝나면 정지(회수 없으면 바로 정지) → 재개
    assert P.live_ctl('resume')['paused'] is False and calls == []
    assert P.live_ctl('winStop_on')['paused'] is True and calls == []   # 회수 대기 0 → 바로 정지 (HL만)
    assert P.live_ctl('resume')['paused'] is False and P.live_ctl('pause')['paused'] is True
    assert P.live_signal(9)['active'] is False and P.live_ctl('resume')['paused'] is False and P.live_signal(9)['active'] is True
    P.mirror_winstop(True); assert P.live_summary()['stop_after_win'] is False   # STOP ON WIN 은 색 것


def test_hilo_even_win_clears_loss(tmp_path):
    # [2026-12-29 버그] 본전만 회수에서 이긴 뒤 회수 대기가 0.5C 남아 1.5C 를 계속 걸던 문제
    from services import practice as P
    from services.game_state import state
    cards = {100: {'number': 11, 'label': 'J'}, 101: {'number': 1, 'label': 'A'}, 102: {'number': 4, 'label': '4'}, 103: {'number': 9, 'label': '9'}, 104: {'number': 5, 'label': '5'}, 105: {'number': 9, 'label': '9'}}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('e', 100, 'office', preset='hilo_no12cap4')
    for g in range(101, 106):
        P.on_round({'gid': g, 'pick': None, 'actual': 'RED', 't': 1.0})
    d = P._load()['e']
    assert [(r['pick'], r['amount'], r['win']) for r in d['rows']] == [('LO', 0.5, False), ('HI', 1.52, True), ('HI', 0.5, True)]
    assert d['seq_loss'] == 0 and d['cur_seq'] is None
    assert P.clear_seq('e')['ok']


def test_hilo_low_skip(tmp_path):
    # [2026-12-29 사용자] 앞 15장에 낮은 카드(2~5)가 3장 이하면 쉼
    from services import practice as P
    from services.game_state import state
    cards = {g: {'number': 8, 'label': '8'} for g in range(80, 100)}   # 앞 15장 전부 중간 카드 → 낮은 카드 0
    cards[100] = {'number': 5, 'label': '5'}; cards[101] = {'number': 9, 'label': '9'}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('lo', 100, 'office', preset='hilo_no12cap4_low'); P.create('base', 100, 'office', preset='hilo_no12cap4')
    P.set_live('lo')
    sig = P.live_signal(101); assert sig['pick'] is None and '낮은 카드 0장' in sig['why']
    P.on_round({'gid': 101, 'pick': None, 'actual': 'RED', 't': 1.0})
    assert P._load()['lo']['rows'] == [] and len(P._load()['base']['rows']) == 1
    for g in range(85, 90): cards[g] = {'number': 3, 'label': '3'}                 # 낮은 카드 5장 → 걸음
    cards[102] = {'number': 4, 'label': '4'}; cards[103] = {'number': 9, 'label': '9'}
    assert P.live_signal(103)['pick'] == 'HI'
    P.on_round({'gid': 102, 'pick': None, 'actual': 'RED', 't': 1.0}); P.on_round({'gid': 103, 'pick': None, 'actual': 'RED', 't': 1.0})
    assert len(P._load()['lo']['rows']) == 1


def test_live_cap_override(tmp_path):
    # [2026-12-29 사용자] 실전 연결에서 연패 단계 한도 고르기 + 단계별 몇 C 표
    from services import practice as P
    from services.game_state import state
    cards = {100: {'number': 4, 'label': '4'}, 101: {'number': 2, 'label': '2'}, 102: {'number': 4, 'label': '4'}, 103: {'number': 2, 'label': '2'}, 104: {'number': 4, 'label': '4'}, 105: {'number': 9, 'label': '9'}}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('c', 100, 'office', preset='hilo_no12cap4'); P.set_live('c')
    t = P.live_summary(); assert t['cap'] == 4 and t['cap_table'][4]['rate'] == 1.33 and t['cap_table'][1]['total'] == 0.5
    assert P.set_live_cap(2)['cap'] == 2
    P.on_round({'gid': 101, 'pick': None, 'actual': 'RED', 't': 1.0})   # 4→HI, 2 ✗ 0.5
    P.on_round({'gid': 103, 'pick': None, 'actual': 'RED', 't': 1.0})   # 4→HI, 2 ✗ 1.52 (2연패)
    sig = P.live_signal(105)                                              # 직전 4 → 2연패 한도 → 포기하고 0.5C
    assert sig['pick'] == 'HI' and sig['amount'] == 0.5
    P.on_round({'gid': 105, 'pick': None, 'actual': 'RED', 't': 1.0})
    d = P._load()['c']; assert d['rows'][-1]['amount'] == 0.5 and d['downs'] == 1


def test_hilo_recover_only_15(tmp_path):
    # [2026-12-29 사용자] 한 번 지면 1.33은 건너뛰고 1.5에서만 회수
    from services import practice as P
    from services.game_state import state
    cards = {100: {'number': 4, 'label': '4'}, 101: {'number': 2, 'label': '2'}, 102: {'number': 12, 'label': 'Q'}, 103: {'number': 9, 'label': '9'}, 104: {'number': 5, 'label': '5'}, 105: {'number': 9, 'label': '9'}}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('r', 100, 'office', preset='hilo_r15rec5'); P.set_live('r')
    P.on_round({'gid': 101, 'pick': None, 'actual': 'RED', 't': 1.0})   # 4→HI 1.33, 2 ✗ 0.5
    P.live_log({'gameID': 101, 'pick': 'HI', 'amount': 5000, 'rate': 1.33, 'delta': -5000, 'result': '2', 'at': NOW_MS})
    sig = P.live_signal(103); assert sig['pick'] is None and '회수 중' in sig['why']   # 직전 Q(1.33) → 건너뜀
    P.on_round({'gid': 103, 'pick': None, 'actual': 'RED', 't': 1.0})
    sig = P.live_signal(105); assert (sig['pick'], sig['rate'], sig['amount']) == ('HI', 1.5, 1.0)   # 직전 5(1.5) → 0.5/0.5 = 1.0
    P.on_round({'gid': 105, 'pick': None, 'actual': 'RED', 't': 1.0})
    rows = P._load()['r']['rows']; assert [(x['rate'], x['amount'], x['win']) for x in rows] == [(1.33, 0.5, False), (1.5, 1.0, True)]
    t = P.live_summary()['cap_table']; assert t[5]['rate'] == 1.5 and t[5]['amts'] == [0.5, 1.0, 3.0, 9.0, 27.0]


def test_live_signal_carries_since_and_winstop(tmp_path):
    """[2026-12-29] 확장이 HL 수익을 0부터 다시 세고(since) 버튼 상태(stop_after_win)를 보여주도록 신호에 실린다."""
    from services import practice as P
    from services.game_state import state
    state.card = lambda g: {'number': 5, 'label': '5'}
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('r', 100, 'office', preset='hilo_no12cap4'); P.set_live('r')
    sig = P.live_signal(101)
    assert sig['since'] > 0 and sig['stop_after_win'] is False
    P.live_ctl('winStop_on')   # 회수 중이 아니면 바로 정지
    sig = P.live_signal(101); assert sig['active'] is False and sig['stop_after_win'] is False
    P.live_ctl('resume'); P.on_round({'gid': 101, 'pick': None, 'actual': 'RED', 't': 1.0})
    P.live_log({'gameID': 101, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'delta': -5000, 'result': '2', 'at': NOW_MS})
    P.live_ctl('winStop_on')   # 실제 연패 중 → 회수 끝나면 정지 유지
    assert P.live_signal(102)['stop_after_win'] is True


def test_real_seq_pending_resolved_and_giveup_counts(tmp_path):
    """[2026-12-29 정밀 점검] ① 봇이 결과를 아직 안 보낸 판도 데스크 결과로 세어 다음 금액이 작게 안 나옴
    ② 한도에 닿아 0.5C 새 출발한 판이 지면 그 손실부터 새 연패로 셈 (그 앞 연패는 안 봄)."""
    from services import practice as P
    from services.game_state import state
    # 5 → HI 1.5 → 2 ✗ / 5 → HI → 2 ✗ / 5 → HI → 2 ✗ / 5 → HI → 9 ✓
    cards = {100: {'number': 5, 'label': '5'}, 101: {'number': 2, 'label': '2'}, 102: {'number': 5, 'label': '5'}, 103: {'number': 2, 'label': '2'},
             104: {'number': 5, 'label': '5'}, 105: {'number': 2, 'label': '2'}, 106: {'number': 5, 'label': '5'}, 107: {'number': 9, 'label': '9'}}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('r', 100, 'office', preset='hilo_no12cap4'); P.set_live('r'); P.set_live_cap(2)
    assert P.live_signal(101)['amount'] == 0.5
    P.live_log({'gameID': 101, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'at': NOW_MS})          # 걸었다 (결과 아직)
    P.on_round({'gid': 101, 'pick': None, 'actual': 'RED', 't': 1.0})                                       # 2 → 실패
    sig = P.live_signal(103); assert (sig['amount'], sig['seq_n']) == (1.0, 1)                              # 미정산인데도 데스크 결과로 0.5 잃은 걸 셈 → 본전 1.0
    P.live_log({'gameID': 101, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'delta': -5000, 'result': '2', 'at': NOW_MS})
    P.live_log({'gameID': 103, 'pick': 'HI', 'amount': 10000, 'rate': 1.5, 'at': NOW_MS + 1000})
    P.on_round({'gid': 103, 'pick': None, 'actual': 'RED', 't': 1.0})                                       # 또 실패 → 2연패 = 한도
    sig = P.live_signal(105); assert sig['amount'] == 0.5 and sig.get('giveup') is True
    P.live_log({'gameID': 103, 'pick': 'HI', 'amount': 10000, 'rate': 1.5, 'delta': -10000, 'result': '2', 'at': NOW_MS + 1000})
    P.live_log({'gameID': 105, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'at': NOW_MS + 2000})            # 새 출발 0.5C (포기 표시)
    assert [r for r in P._live['rows'] if r['gid'] == 105][0].get('giveup') is True
    P.on_round({'gid': 105, 'pick': None, 'actual': 'RED', 't': 1.0})                                       # 새 출발 판도 실패
    P.live_log({'gameID': 105, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'delta': -5000, 'result': '2', 'at': NOW_MS + 2000})
    sig = P.live_signal(107); assert (sig['amount'], sig['seq_n'], sig['seq_loss']) == (1.0, 1, 0.5)        # 그 앞 2연패는 안 보고 0.5 부터
    P.live_log({'gameID': 107, 'pick': 'HI', 'amount': 10000, 'rate': 1.5, 'delta': 5000, 'result': '9', 'at': NOW_MS + 3000})
    P.on_round({'gid': 107, 'pick': None, 'actual': 'RED', 't': 1.0})
    assert P._real_seq() == (0.0, 0)


def test_hl_pl_since_resolves_pending(tmp_path):
    """hl_pl_since: 시각 이후 실제 HL 손익 합 — 미정산 판은 데스크 결과로."""
    from services import practice as P
    from services.game_state import state
    cards = {100: {'number': 5, 'label': '5'}, 101: {'number': 2, 'label': '2'}, 102: {'number': 5, 'label': '5'}, 103: {'number': 9, 'label': '9'}}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('r', 100, 'office', preset='hilo_no12cap4'); P.set_live('r')
    P.live_log({'gameID': 101, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'delta': -5000, 'result': '2', 'at': 1000})
    P.on_round({'gid': 101, 'pick': None, 'actual': 'RED', 't': 1.0})
    P.live_log({'gameID': 103, 'pick': 'HI', 'amount': 10000, 'rate': 1.5, 'at': 2000})   # 결과 아직
    P.on_round({'gid': 103, 'pick': None, 'actual': 'RED', 't': 1.0})                      # 9 → 성공 +5000
    assert P.hl_pl_since(1) == 0 and P.hl_pl_since(1500) == 5000 and P.hl_pl_since(0) == 0
    sig = P.live_signal(104); assert sig['pl_since'] == 0 or isinstance(sig['pl_since'], int)


def test_live_book_saves_session(tmp_path):
    """[2026-12-30] HL 수익 저장: 세션을 장부에 적고 집계만 0부터 · 리셋/재연결 때도 자동으로 적힘."""
    from services import practice as P
    from services.game_state import state
    state.card = lambda g: {'number': 5, 'label': '5'}
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('r', 100, 'office', preset='hilo_no12cap4'); P.create('q', 100, 'office', preset='hilo_r15rec5'); P.set_live('r')
    assert P.live_book()['saved'] is None                      # 건 판 없으면 안 적음
    t0 = int(P._live['since']) * 1000
    P.live_log({'gameID': 1, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'delta': 2500, 'result': '9', 'at': t0 + 100})
    P.live_log({'gameID': 2, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'delta': -5000, 'result': '2', 'at': t0 + 200})
    import time as _tm; _tm.sleep(1.1)                           # 저장 뒤 since 가 뒤로 가도록
    out = P.live_book('테스트'); b = out['saved']
    assert (b['pl'], b['bets'], b['wins'], b['desk'], b['note']) == (-2500, 2, 1, 'r', '테스트')
    assert P.live_summary()['total']['bets'] == 0                # 집계는 새로
    P.live_log({'gameID': 3, 'pick': 'HI', 'amount': 5000, 'rate': 1.5, 'delta': 2500, 'result': '9', 'at': int(P._live['since']) * 1000 + 5000})
    P.set_live('q')                                              # 재연결 → 자동 저장
    assert [x['pl'] for x in P.live_summary()['books']] == [-2500, 2500]


def test_hilo_desk_counts_joker_as_loss(tmp_path):
    """[2026-12-30 사용자 "조커도 실패가 맞아"] 색 기록에 안 실리는 조커 블록(actual 없음)도 HL 데스크는 실패로 센다. 색 데스크는 안 셈."""
    from services import practice as P
    from services.game_state import state
    cards = {100: {'number': 5, 'label': '5'}, 101: {'number': None, 'label': 'JOKER', 'joker': True}, 102: {'number': 9, 'label': '9'}}
    state.card = lambda g: cards.get(g)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('h', 100, 'office', preset='hilo_r15'); P.create('c', 100, 'office')
    P.on_round({'gid': 101, 'pick': 'RED', 'actual': None, 't': 1.0})      # 조커 블록: 색 쪽 actual 없음
    h = P._load()['h']; c = P._load()['c']
    assert h['bets'] == 1 and h['seq_loss'] > 0 and h['rows'][-1]['win'] is False and h['rows'][-1]['actual'] == 'JOKER'
    assert c['bets'] == 0                                                      # 색 데스크는 조커 블록 안 셈


def test_hilo_new_concepts_round_by_round(tmp_path):
    """[2027-01-01 사용자 "안 겹치는 컨셉의 HL"] 이긴 뒤 올리기 · 계단 · 정배 2패 본 뒤 들어가기를 한 판씩 돌려 본다."""
    from services import practice as P
    from services.game_state import state
    # 100:5 → 101:9(✓) → 102:5 → 103:9(✓) → 104:5 → 105:2(✗) → 106:J → 107:K(✗) → 108:5 → 109:9(✓) → 110:J → 111:2(✓)
    nums = {100: 5, 101: 9, 102: 5, 103: 9, 104: 5, 105: 2, 106: 11, 107: 13, 108: 5, 109: 9, 110: 11, 111: 2}
    lab = {11: 'J', 13: 'K'}
    state.card = lambda g: ({'number': nums[g], 'label': lab.get(nums[g], str(nums[g]))} if g in nums else None)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('p', 100, 'office', preset='hilo_paroli'); P.create('s', 100, 'office', preset='hilo_stair'); P.create('w', 100, 'office', preset='hilo_wait2')
    for g in range(101, 112):
        P.on_round({'gid': g, 'pick': None, 'actual': 'RED', 't': 1.0})
    rows = lambda n: [(x['gid'], x['amount'], x['win']) for x in P._load()[n]['rows']]
    # 이긴 뒤 올리기(최대 2C): 0.5 → 1 → 2(짐) → 0.5(짐) → 0.5 → 1
    assert rows('p') == [(101, 0.5, True), (103, 1, True), (105, 2, False), (107, 0.5, False), (109, 0.5, True), (111, 1, True)]
    # 계단: 1(✓) → 1(✓) → 1(✗) → 2(✗) → 3(✓) → 2(✓)
    assert rows('s') == [(101, 1, True), (103, 1, True), (105, 1, False), (107, 2, False), (109, 3, True), (111, 2, True)]
    # 2패 본 뒤 들어가기: 105·107 두 번 틀린 걸 본 뒤 109 에서 0.5C 로 시작 → 이겨서 묶음 끝 → 111 은 다시 지켜보기
    assert rows('w') == [(109, 0.5, True)]
    assert P._load()['p']['max_amt'] == 2 and P._load()['w'].get('armed') is False


def test_hl_old_desks_amounts_like_hl14(tmp_path):
    """[2027-01-01 18:15 사용자 "hl-1·2·3·4·6·7·8·9·15 얘네는 금액을 조정하라고 내 14번처럼"] 아홉 개 모두 한 판 최대 27C 안쪽 + 옛 회수 대기는 한 번 지움."""
    from services import practice as P, practice_engine as engine
    keys = ['hilo_boost', 'hilo_winm', 'hilo_r15', 'hilo_perrate', 'hilo_cap4', 'hilo_cap4_even', 'hilo_cap4_even_jk3', 'hilo_cap4_jk3', 'hilo_cap4_jk3_rep']
    want = {'hilo_boost': [0.5, 1, 3, 9, 27], 'hilo_r15': [0.5, 1, 3, 9, 27], 'hilo_cap4': [0.5, 2, 6, 18], 'hilo_cap4_even': [0.5, 1, 3, 9], 'hilo_cap4_jk3_rep': [0.5, 2, 6, 18]}
    for k in keys:
        pz = engine.PRESETS[k]; cap = int(pz['cap'])
        if pz.get('per_rate'):
            # 배당마다 따로: 가장 낮은 배당(1.2)으로 3단계여도 15C
            worst = P.cap_table({}, pz, cap)[cap]; assert worst['rate'] == 1.2 and max(worst['amts']) == 15
        else:
            ct = P.cap_table({}, pz, cap)[cap]
            assert ct['rate'] == 1.5 and max(ct['amts']) <= 27, k
            if k in want: assert ct['amts'] == want[k], k
        assert pz.get('amt_v') == 2 and dict(P.desk_spec({'preset': k, 'name': k}))['단계']
    # 거는 자리·쉼(컨셉)은 그대로
    assert engine.PRESETS['hilo_winm']['after_win'] and engine.PRESETS['hilo_cap4_jk3_rep']['rep_nums'] == [5, 11] and engine.PRESETS['hilo_cap4_even_jk3']['jk_rest'] == 3
    # hl-14(실전 연결)는 안 건드림
    p14 = engine.PRESETS['hilo_r15rec5_rep']; assert p14.get('amt_v') is None and P.cap_table({}, p14, 5)[5]['amts'] == [0.5, 1.0, 3.0, 9.0, 27.0]
    # 옛 금액으로 쌓인 회수 대기는 한 번만 지움 (잔고·기록은 그대로)
    P.STATE_FILE = str(tmp_path / 's.json'); P.ROWS_FILE = str(tmp_path / 'r.jsonl')
    P.create('old', 100, 'office', preset='hilo_cap4')
    d = P._load()['old']; d.update(seq_loss=35.5, seq_n=3, max_amt=180.0, balance=77.0); d.pop('amt_v', None)
    P.ensure_defaults()
    d = P._load()['old']; assert (d['seq_loss'], d['seq_n'], d['max_amt'], d['balance'], d['amt_v']) == (0.0, 0, 0.0, 77.0, 2) and d['max_amt_old'] == 180.0
    d['seq_loss'] = 2.5; P.ensure_defaults(); assert P._load()['old']['seq_loss'] == 2.5   # 두 번째부터는 안 건드림
