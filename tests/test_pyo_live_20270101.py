"""[2027-01-01 21:15 사용자(표마왕) "내가 만든 규칙을 적용시켜 · 화살표 ON 일 때 내 규칙 · 내가 수동으로 똑같이 방향 바꿀 수도 있어야 해"]
표마왕 규칙을 실전 신호에 적용하는 계산(services/pyo_live.py) — 다음 블록 판단이 연습기(지나고 나서 계산)와 같고, 손으로 누른 방향이 먼저인지."""
import random

import pytest

from services import practice_engine2 as E2
from services import pyo_live as L
from services import pyo_rule as P
from services.prediction import receiver, rules

R, B = 'RED', 'BLACK'


def _rows(n=420, seed=11):
    rnd = random.Random(seed); rows = []; cw = 0.5; hist = []
    for i in range(n):
        a = rnd.choice([R, B]); o = B if a == R else R
        h = rnd.random() < (0.62 if (i // 45) % 2 else 0.38)          # 45블록마다 역방향/정방향이 번갈아 잘 맞는 물결
        hist.append(not h); cw = sum(hist[-20:]) / len(hist[-20:])
        rows.append({'gid': 5000 + i, 'actual': a, 'normal': o if h else a, 'recv': a if h else o, 'combo_w': round(cw, 3), 'combo_100r': 0.5,
                     'since': 1 + i // 130, 'mode': 'normal', 't': 1798800000.0 + i * 21, 'pick': None, 'why': '', 'chop': False})
    return rows


def _cfg():
    return E2.base_cfg({'r_arrow': True, 'arrow_pct': 15, 'c_long_line': True, 'long_line_k': 7}, False)


@pytest.fixture()
def world(monkeypatch):
    from services import practice
    from services.prediction import pattern_log
    rows = _rows()
    st = {'rows': rows[:300], 'cur': None}
    monkeypatch.setattr(practice, 'rows_snapshot', lambda: list(st['rows']))
    monkeypatch.setattr(pattern_log, '_cur', {'gid': None, 'snap': None})
    monkeypatch.setattr(L, '_cache', {'key': None, 'val': None})
    return rows, st


def _ox_cur(rows, e):
    """블록 e 를 정하는 순간의 화면 자료: 조합 %·채굴기 묶음은 그 블록 것, 결과는 e-1 까지."""
    r = rows[e]
    ox = {'daily_mode': 'normal', 'daily_since': r['since'], 'mood': {'combo_w': r['combo_w'], 'combo_100r': r['combo_100r']},
          'gids': [x['gid'] for x in rows[:e]], 'acts': ''.join('R' if x['actual'] == R else 'B' for x in rows[:e]), 'jokers': []}
    return ox, {'daily_mix_normal': r['normal'], 'daily_mix_recv': r['recv']}


def test_next_block_decision_equals_desk_after_the_fact(world):
    rows, st = world
    cfg = _cfg()
    aux = {}; E2.picks(E2.prep(rows), dict(cfg, pyo={}), aux=aux)           # 지나고 나서 전체를 계산한 값(연습기 방식)
    full = [d[0] for d in aux['det']]
    flips = sum(1 for a, b in zip(full, full[1:]) if a != b)
    assert flips >= 5                                                        # 방향이 실제로 여러 번 바뀌는 자료여야 의미가 있다
    same = n = 0
    for e in range(200, 400):
        st['rows'] = rows[:e]
        ox, cur = _ox_cur(rows, e)
        d = L.decide(ox, cur, rows[e]['gid'], cfg=cfg)
        assert d is not None and d['gid'] == rows[e]['gid']
        n += 1; same += d['recv'] == full[e]
    assert same == n                                                         # 다음 블록을 정하는 순간의 방향 = 지나고 나서 계산한 그 블록의 방향


def test_manual_press_wins_and_is_held_then_rule_reads_from_there(world):
    rows, st = world
    cfg = _cfg(); e = 260
    st['rows'] = rows[:e]
    ox, cur = _ox_cur(rows, e)
    auto = L.decide(ox, cur, rows[e]['gid'], cfg=cfg)
    want = not auto['recv']                                                  # 규칙이 가려는 반대쪽을 손으로 누름
    d = L.decide(ox, cur, rows[e]['gid'], man={rows[e]['gid']: want}, man_hold=5, cfg=cfg)
    assert d['recv'] is want and d['man'] is True and d['why'] == '손으로 바꿈' and d['hold_left'] == 5
    for k in range(1, 5):                                                    # 5블록 동안은 규칙·화살표가 못 건드림
        st['rows'] = rows[:e + k]
        ox, cur = _ox_cur(rows, e + k)
        dk = L.decide(ox, cur, rows[e + k]['gid'], man={rows[e]['gid']: want}, man_hold=5, cfg=cfg)
        assert dk['recv'] is want and dk['man'] is False and dk['hold_left'] == 5 - k
    # 규칙 자체: 손으로 바꾼 자리부터 새로 세고, 채굴기가 바뀌면 손으로 바꾼 것도 처음부터
    PR = E2.prep(rows)
    py = P.State(PR, {'man': {PR[50]['gid']: True}, 'man_hold': 4, 'use_pong': False, 'use_jk': False})
    base = False
    out = [py.side(i, base, (i % 130), 0) for i in range(50, 56)]
    assert out[0] == (True, True) and py.h0 == 50 and py.trace[-1][2] == '손으로 역방향'
    assert [o[0] for o in out[:4]] == [True] * 4                             # 4블록은 그대로
    py2 = P.State(PR, {'man': {PR[128]['gid']: True}, 'man_hold': 30, 'use_pong': False, 'use_jk': False})
    assert py2.side(128, False, 128, 0)[0] is True and py2.side(129, False, 129, 0)[0] is True
    py2.side(130, False, 0, 0)                                               # 채굴기 교체(나이 0) → 손으로 바꾼 유지도 풀림
    assert py2.hold_until == -1


def test_waits_when_previous_result_is_missing_and_counts_joker(world):
    from services.prediction import pattern_log
    rows, st = world
    cfg = _cfg(); e = 250
    st['rows'] = rows[:e - 1]                                                # 바로 앞 블록(e-1)이 아직 파일에 안 붙음
    snap = {k: v for k, v in rows[e - 1].items() if k != 'actual'}
    pattern_log._cur.update(gid=rows[e - 1]['gid'], snap=snap)
    ox, cur = _ox_cur(rows, e)
    d1 = L.decide(ox, cur, rows[e]['gid'], cfg=cfg)                          # 결과는 화면 자료(gids·acts)에 있으니 그걸로 채워 계산
    st['rows'] = rows[:e]; pattern_log._cur.update(gid=None, snap=None); L._cache.update(key=None, val=None)
    d2 = L.decide(ox, cur, rows[e]['gid'], cfg=cfg)
    assert d1 is not None and {k: d1[k] for k in ('recv', 'rest', 'jk')} == {k: d2[k] for k in ('recv', 'rest', 'jk')}
    st['rows'] = rows[:e - 1]; pattern_log._cur.update(gid=rows[e - 1]['gid'], snap=snap); L._cache.update(key=None, val=None)
    ox2 = dict(ox, gids=ox['gids'][:-1], acts=ox['acts'][:-1])               # 앞 블록 결과가 아직 안 들어옴 → 판단 안 함
    assert L.decide(ox2, cur, rows[e]['gid'], cfg=cfg) is None
    ox3 = dict(ox2, jokers=[rows[e - 1]['gid']])                             # 앞 블록이 조커였음 → 조커로 세고 계산
    assert L.decide(ox3, cur, rows[e]['gid'], cfg=cfg) is not None
    assert L.decide(dict(ox, daily_mode='lose'), cur, rows[e]['gid'], cfg=cfg) is None     # 정상 분석기일 때만


def test_receiver_manual_log_and_rule_step(tmp_path, monkeypatch):
    monkeypatch.setattr(receiver, 'FILE', str(tmp_path / 'receiver.json'))
    monkeypatch.setattr(receiver, '_st', dict(receiver._st, on=False, pickoff=False, man_log=[], arrow_since=None, arrow_wait='on', flip_hist=[]))
    receiver.note_manual(100, True); receiver.note_manual(105, False); receiver.note_manual(100, False); receiver.note_manual(None, True)
    assert receiver.man_map() == {105: False, 100: False} and 'man_log' not in receiver.get()
    ev = receiver.pyo_step(200, True, '조합 급락(60→44%)', since='S1')
    assert ev[0] == 'on' and '표마왕 규칙' in ev[1] and '역방향' in ev[1] and receiver.get()['on'] is True
    assert receiver.get()['arrow_since'] == 'S1' and receiver.get()['arrow_wait'] is None
    assert receiver.pyo_step(201, True, '그대로', since='S1') is None          # 같은 방향이면 아무 일도 없음
    ev = receiver.pyo_step(202, False, '정방향 우세', since='S1')
    assert ev[0] == 'off' and receiver.get()['on'] is False and receiver.get()['reset_gid'] == 202
    receiver._st['pickoff'] = True
    assert receiver.pyo_step(203, True, 'x') is None and receiver.get()['on'] is False     # 픽 OFF 중엔 안 건드림


def test_rule_switch_is_off_by_default():
    assert rules.SPEC['r_pyo'][0] is False and rules.SPEC['r_pyo'][1] == 'recv'      # 스위치는 기본 꺼짐 — 켜야만 실전 방향을 잡는다
    assert 'pyo_man_hold' in rules.NUM_SPEC and rules.NUM_SPEC['pyo_man_hold'][0] == 3


def test_manual_press_on_joker_block_moves_to_next_color_block(world):
    """[2027-01-02 14:24 사용자] 손으로 누른 블록이 조커 블록이면(계산 줄에 없음) 무시되지 않고 바로 다음 색 블록에 누른 것으로 본다."""
    rows, st = world
    cfg = _cfg(); e = 260
    st['rows'] = rows[:e]
    ox, cur = _ox_cur(rows, e)
    auto = L.decide(ox, cur, rows[e]['gid'], cfg=cfg)
    want = not auto['recv']
    ghost = rows[e]['gid'] - 0.5                                             # 줄에 없는 블록 번호(조커 자리 흉내)
    gid_j = int(rows[e - 1]['gid']) + 0                                      # 실제로는 정수 번호 — 직전 색 블록과 다음 색 블록 사이
    # rows 의 gid 는 연속이라 사이 번호가 없으니, 다음 블록 번호보다 작은 '없는 번호'를 만들려고 다음 블록 번호를 1 늘려 쓴다
    nxt = rows[e]['gid'] + 1
    d = L.decide(ox, cur, nxt, man={rows[e]['gid']: want}, man_hold=5, cfg=cfg)   # rows[e]['gid'] 는 기록에 없는(조커) 블록, nxt 가 다음 색 블록
    assert d is not None and d['recv'] is want and d['man'] is True
