"""[2027-01-02 사용자 "방향잡기를 보다가 방향 잡히면 다시 들어가고"] 표마왕 규칙 꺾임 대기(tw_run) — 기본은 꺼져 있고, 켜면 쭉 가다 2연속 실패에서 쉬고 반등에서 복귀."""
import random
from services import pyo_rule as R, practice_engine2 as E2, practice_engine as PE
from services.prediction import rules as RL


def _pr(n=400, seed=3):
    rnd = random.Random(seed); out = []; cw = 0.5
    for i in range(n):
        a = rnd.choice(R.C); nm = rnd.choice(R.C); rc = 'BLACK' if nm == 'RED' else 'RED'
        cw = min(0.9, max(0.1, cw + rnd.uniform(-0.06, 0.06)))
        out.append({'gid': 1000 + i, 't': 1798800000 + i * 21, 'mode': 'normal', 'since': 900, 'actual': a, 'normal': nm, 'recv': rc,
                    'combo_w': round(cw, 3), 'combo_100r': 0.5, 'jk': 0, 'chop': False})
    return out


def test_default_off_and_registered():
    assert R.DEFAULTS['tw_run'] == 0
    assert [v for k, v in vars(RL).items() if isinstance(v, dict) and 'pyo_turn_rest' in v][0]['pyo_turn_rest'][0] is False
    assert PE.PRESETS['pyo2']['cfg']['pyo'] == {'tw_run': 2}
    assert E2.base_cfg({'pyo_turn_rest': True}, False)['pyo_base'].get('tw_run') == 2
    assert 'tw_run' not in E2.base_cfg({}, False)['pyo_base']


def test_off_changes_nothing():
    PR = _pr(); cfg = E2.base_cfg({}, False)
    assert E2.picks(PR, dict(cfg, pyo={})) == E2.picks(PR, dict(cfg, pyo={'tw_run': 0}))


def test_trigger_needs_stable_direction_and_two_losses():
    PR = _pr(60)
    s = R.State(PR, {'tw_run': 2})
    s.cur = [False]; s.sdirs = [False] * 10
    s._turn_step(30, 1); assert not s.tw_on                    # 1번 실패로는 안 쉼
    s._turn_step(30, 2); assert s.tw_on and 30 in s.tw_at      # 쭉 가다 2번 연달아 실패 → 쉼
    assert s.peek(30, 2)[0].startswith('꺾임 대기') and s.peek(30, 2)[1] is None
    t = R.State(PR, {'tw_run': 2}); t.cur = [False]; t.sdirs = [False] * 9 + [True]
    t._turn_step(30, 2); assert not t.tw_on and t.tw_used      # 방향이 막 바뀐 자리면 안 쉼(이번 연패에서는 다시 안 봄)
    t.sdirs = [False] * 10; t._turn_step(31, 3); assert not t.tw_on
    t._turn_step(32, 0); t._turn_step(33, 2); assert t.tw_on   # 성공으로 끊긴 뒤 다시 2연속 실패면 봄


def _rebound(up=True, lvl=0.60):
    """정방향 패가 많다가 최근 4개가 승 + 조합이 오르는 모양(up=False 면 거울)."""
    PR = []
    res = [False] * 11 + [True] * 4 if up else [True] * 11 + [False] * 4
    cws = [0.30] * 6 + [0.32, 0.34, 0.36, 0.40, 0.44, 0.48, 0.52, 0.56, lvl, lvl + 0.04] if up else [0.70] * 6 + [0.68, 0.66, 0.64, 0.60, 0.56, 0.52, 0.48, 0.44, 1 - lvl, 1 - lvl - 0.04]
    for k in range(16):
        w = res[k] if k < 15 else True
        PR.append({'gid': k, 'since': 1, 'actual': 'RED', 'normal': 'RED' if w else 'BLACK', 'recv': 'BLACK' if w else 'RED', 'combo_w': cws[k], 'jk': 0})
    return PR


def test_rebound_reentry_and_ambiguous_zone():
    PR = _rebound(True); s = R.State(PR, {'tw_run': 2})
    assert s._estab(15) is False                                # 정방향 잡힘
    s.cur = [False]; s.tw_on = True; s.tw_i0 = 5
    s._turn_step(15, 2); assert not s.tw_on and 15 not in s.tw_at
    s2 = R.State(PR, {'tw_run': 2}); s2.cur = [True]; s2.tw_on = True; s2.tw_i0 = 5
    s2._turn_step(15, 2); assert s2.tw_on and 15 in s2.tw_at    # 잡힌 방향이 지금 방향과 다르면 계속 쉼
    PRm = _rebound(False); m = R.State(PRm, {'tw_run': 2}); assert m._estab(15) is True
    PRz = _rebound(True)
    for k, c in enumerate([0.30] * 9 + [0.34, 0.38, 0.42, 0.46, 0.48, 0.50, 0.52]):
        PRz[k]['combo_w'] = c
    z = R.State(PRz, {'tw_run': 2})
    assert z._estab(15) is False
    z.cur = [False]; z.tw_on = True; z.tw_i0 = 5
    z._turn_step(15, 2); assert z.tw_on                          # 반등이어도 조합 48~53% 면 더 기다림


def test_cap_and_swap_note():
    PR = _pr(120); s = R.State(PR, {'tw_run': 2, 'tw_cap': 5, 'tw_l15': 99})
    s.cur = [False]; s.tw_on = True; s.tw_i0 = 50
    s._turn_step(54, 2); assert s.tw_on
    s._turn_step(55, 2); assert not s.tw_on                      # 5블록 지나 그냥 복귀
    u = R.State(PR, {'tw_run': 2, 'tw_l15': 99}); u.cur = [False]; u.tw_on = True; u.tw_i0 = 50
    u._turn_step(90, 2); assert u.tw_on and any(e == '교체 자리' for _i, _g, e, _w in u.trace)


def test_turn_swap_only_when_long_and_not_repeated(monkeypatch):
    from services import pyo_live as L
    from services.prediction import daily_combo as DC
    calls = []
    monkeypatch.setattr(DC, 'request_repick', lambda kind, now=None, reco=None: calls.append((kind, reco)) or {})
    L._tw['gid'] = 0
    assert L.turn_swap(5000, 39, 4000, 40) is False                 # 아직 40블록째 전
    assert L.turn_swap(5000, 40, 4990, 40) is False                 # 분석기를 바꾼 지 40블록이 안 됨(손으로 바꾼 것 포함)
    assert L.turn_swap(5000, 40, 4000, 40) is True and calls[0][0] == 'normal' and '꺾임 대기' in calls[0][1]['why']
    assert L.turn_swap(5001, 41, 4000, 40) is False                 # 같은 대기에서 곧바로 또 바꾸지 않음
    assert L.turn_swap(5039, 79, 4000, 40) is False and L.turn_swap(5040, 80, 5001, 40) is False   # 40블록 간격 · 새 분석기로 바뀐 지 40블록 전이면 안 바꿈
    assert L.turn_swap(5041, 81, 5001, 40) is True                  # 교체하고도 40블록 동안 안 잡히면 한 번 더
    L._tw['gid'] = 0


def test_back_is_used_after_swap():
    """교체 뒤에는 새 분석기의 '다시 계산한 과거'(조합 % · 정방향 종합 O/X)로 방향을 읽는다."""
    PR = _rebound(True)
    for k in range(15):                       # 기록에 남은 예전 분석기 모양은 반등이 아님
        PR[k]['normal'] = 'RED'; PR[k]['combo_w'] = 0.70
    PR[15]['since'] = 15; PR[15]['combo_w'] = 0.64
    assert R.State(PR, {'tw_run': 2})._estab(15) is None
    cws = [0.30] * 6 + [0.32, 0.34, 0.36, 0.40, 0.44, 0.48, 0.52, 0.56, 0.60]
    back = {'since': 15, 'cw': {k: cws[k] for k in range(15)}, 'nm': {k: ('X' if k < 11 else 'O') for k in range(15)}}
    s = R.State(PR, {'tw_run': 2, 'back': back})
    assert s._estab(15) is False              # 새 분석기의 과거로는 정방향 반등
    assert R.State(PR, {'tw_run': 2, 'back': dict(back, since=99)})._estab(15) is None   # 다른 묶음의 과거는 안 씀


def test_rebound_to_other_side_switches_direction():
    """역방향으로 쉬는 중 정방향 반등이 보이면 정방향으로 바꿔서 들어간다(조합 48~53% 면 아직 아님)."""
    PR = _rebound(True); s = R.State(PR, {'tw_run': 2})
    for k in range(15):
        s.cur.append(True)
    s.tw_on = True; s.tw_i0 = 5
    d, ov = s.side(15, True, 50, 2)
    assert d is False and ov is True and s.cur[-1] is False
    s._turn_step(15, 2); assert not s.tw_on
    PRz = _rebound(True)
    for k, c in enumerate([0.30] * 9 + [0.34, 0.38, 0.42, 0.46, 0.48, 0.50, 0.52]):
        PRz[k]['combo_w'] = c
    z = R.State(PRz, {'tw_run': 2, 'use_dir': True})
    for k in range(15):
        z.cur.append(True)
    z.tw_on = True; z.tw_i0 = 5
    d, _ = z.side(15, True, 50, 2)
    z._turn_step(15, 2); assert z.tw_on


def test_joker_skip():
    PR = _pr(80)
    PR[40]['jk'] = 1
    s = R.State(PR, {'jk_skip': True})
    assert s.peek(40, 0)[0] == '조커 뒤 건너뜀' and s.peek(40, 0)[1] is None and s.peek(41, 0)[0] != '조커 뒤 건너뜀'
    assert R.State(PR, {})  .peek(40, 0)[0] != '조커 뒤 건너뜀'
    cfg = E2.base_cfg({'pyo_jk_skip': True}, False)
    assert cfg['pyo_base'].get('jk_skip') is True and E2.picks(PR, dict(cfg, pyo={}))[40] is None


def test_manual_hold_counts_bets_not_blocks():
    """[2027-01-02 14:31 사용자 "나도"] 손으로 바꾼 방향은 실제로 건 횟수로 유지 — 쉬는 블록은 안 닳는다."""
    PR = _pr(120)
    g = PR[50]['gid']
    s = R.State(PR, {'man': {g: True}, 'man_hold': 3})
    for i in range(50):
        s.side(i, False, i + 1, 0)
    assert s.side(50, False, 51, 0) == (True, True) and s.hold_left_now == 3
    for i in range(51, 60):                      # 9블록 동안 한 번도 안 걸림(쉼) → 그대로 유지
        assert s.side(i, False, i + 1, 0)[0] is True and s.hold_left_now == 3
    s.bet(False); s.bet(False)
    assert s.side(60, False, 61, 0)[0] is True and s.hold_left_now == 1
    s.bet(True)
    s.side(61, False, 62, 0); assert s.hold_left_now == 0      # 3번 건 뒤에는 규칙·화살표가 다시 판단
    t = R.State(PR, {'man': {g: True}, 'man_hold': 3, 'man_cap': 10})
    for i in range(51):
        t.side(i, False, i + 1, 0)
    for i in range(51, 61):
        t.side(i, False, i + 1, 0)
    assert t.hold_left_now == 0                  # 한 번도 못 걸어도 한도 블록이 지나면 풀림


def test_gray_line_desk():
    """[2027-01-02 14:52 사용자] 회색 선 방식: 조합 % 가 100블록 평균보다 3%p 넘게 위면 정방향, 아래면 역방향, 그 사이는 안 검."""
    PR = _pr(200)
    for i, r in enumerate(PR):
        r['combo_100r'] = 0.50
        r['combo_w'] = 0.60 if i % 3 == 0 else 0.40 if i % 3 == 1 else 0.52
    cfg = dict(E2.base_cfg({}, False), **PE.PRESETS['gray3']['cfg'])
    aux = {}; pk = E2.picks(PR, cfg, aux=aux)
    for i in range(30, 200):
        if PR[i]['combo_w'] == 0.52:
            assert pk[i] is None                                 # 두 선이 붙어 있으면 안 검
        elif pk[i]:
            assert pk[i] == (PR[i]['normal'] if PR[i]['combo_w'] == 0.60 else PR[i]['recv'])
    assert any(pk[30:]) and E2.picks(PR, E2.base_cfg({}, False)) != pk     # gl 이 없으면 예전 그대로(다른 결과)
    # [2027-01-02 15:57 사용자] 회색선2: 폭만 2%p — 2.5%p 떨어진 블록은 회색선3 은 안 걸고 회색선2 는 건다
    for i, r in enumerate(PR):
        r['combo_w'] = 0.525 if i % 2 else 0.515
    p3 = E2.picks(PR, dict(E2.base_cfg({}, False), **PE.PRESETS['gray3']['cfg'])); p2 = E2.picks(PR, dict(E2.base_cfg({}, False), **PE.PRESETS['gray2']['cfg']))
    assert not any(p3[30:]) and any(p2[30:]) and all(p2[i] is None for i in range(30, 200) if i % 2 == 0)


def test_desk_rows_carry_combo_values():
    """[2027-01-02 16:20 사용자 "조합 차이가 정확히 몇 프로였는지, 해당 픽이 걸릴 때가 몇이었는지도 OX 누르면 나오게"]
    색 데스크의 건 판·쉰 판 기록에 그 블록의 조합 %·회색 선·전체 %가 같이 적힌다. HL(배당 있는 판)에는 안 적는다."""
    from services import practice as P
    assert P._mix_of({'combo_w': 0.6154, 'combo_100r': 0.577, 'ana_w': None}) == {'cw': 0.615, 'c1': 0.577}
    P._mix_now.clear(); P._mix_now.update({'cw': 0.615, 'c1': 0.577, 'aw': 0.409})
    try:
        d = {'name': 't', 'plan': [0.5, 1, 2], 'step': 0, 'balance': 100.0, 'start': 100.0, 'wins': 0, 'day_wins': 0, 'lose_run': 0, 'max_lose': 0,
             'day_max_lose': 0, 'l4': 0, 'l6': 0, 'day_pl': 0.0, 'pl': 0.0, 'downs': 0, 'day_downs': 0, 'bets': 0, 'day_bets': 0}
        row = P._apply(d, 1, 'RED', 'RED', 1.0)
        assert row['cw'] == 0.615 and row['c1'] == 0.577 and row['aw'] == 0.409
        hl = P._apply(d, 2, 'HI', 'K♠', 2.0, win=True, rate=1.5, flat=1)
        assert 'cw' not in hl
    finally:
        P._mix_now.clear()


def test_gray_line_edge_and_rest_direction():
    """[2027-01-02 16:44 사용자 "rb20 21 OX 결과값이 이상해"] 차이가 딱 3.0%p 면 쉰다(셈 오차로 걸지 않는다) · 쉰 칸의 방향은 선 위아래대로."""
    PR = _pr(120)
    for i, r in enumerate(PR):
        r['combo_100r'] = 0.458
        r['combo_w'] = 0.428 if i % 2 else 0.44          # 0.428 - 0.458 = -3.0%p (셈으로는 -3.0000000000000027) · 0.44 → -1.8%p
    cfg = dict(E2.base_cfg({}, False), **PE.PRESETS['gray3']['cfg'])
    aux = {}; pk = E2.picks(PR, cfg, aux=aux)
    assert not any(pk[30:])                               # 둘 다 ±3%p 안 → 안 검
    det = aux.get('det') or {}
    seen = [det[i] for i in range(30, 120) if det.get(i) if isinstance(det, dict)] if isinstance(det, dict) else [d for d in det[30:] if d]
    assert seen and all(d[0] for d in seen)               # 회색 선 아래에서 쉰 칸은 역방향으로 찍힌다
    assert all(d[1] == PR[i]['recv'] for i, d in (enumerate(det) if not isinstance(det, dict) else det.items()) if d and i >= 30 and PR[i].get('recv') in ('RED', 'BLACK'))
