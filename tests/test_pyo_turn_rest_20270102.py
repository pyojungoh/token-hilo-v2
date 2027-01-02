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
