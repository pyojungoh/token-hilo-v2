"""[2027-01-02 18:25~18:50 사용자(표마왕) "그래프 버튼을 메인에 만들고 지금 내 규칙을 넣어서 진행을 해봐야겠는데 … 만들어"]
그래프 규칙(services/graph_rule.py) · 실전 적용 계산(services/graph_live.py) · 연습기 엔진 연결 · 서버 옵션."""
import random

import pytest

from services import graph_live as L
from services import graph_rule as G
from services import practice_engine as PE
from services import practice_engine2 as E2
from services.prediction import rules

R, B = 'RED', 'BLACK'


def _run(seq, opt=None, man=None):
    """seq: [(조합, 회색 선, 전체)] (% 단위) → 블록마다 결과. 띠 쉼(band)은 따로 검사하므로 여기선 기본으로 끈다."""
    st = G.State(dict({'band': 0}, **(opt or {})), man); out = []
    for i, (cw, c1, aw) in enumerate(seq):
        d = st.step(100 + i, cw / 100, c1 / 100, None if aw is None else aw / 100); out.append(d)
        if d['bet']:
            st.bet()
    return out


def test_side_of_gray_line_and_zero():
    o = _run([(60, 50, 40), (61, 50, 40), (50, 50, 40), (40, 50, 30)], {'hold': 1, 'enter': 0, 'near_enter': 0, 'split': 0, 'tangle': 0})
    assert [(d['recv'], d['bet']) for d in o] == [(False, True), (False, True), (False, False), (True, True)]
    assert o[2]['kind'] == 'zero'                                    # 차이 0% 는 안 검


def test_cross_waits_until_gap_holds_two_blocks():
    """"2~3프로 때 보고 들어간 것 같아" — 선을 넘으면 방향만 바꾸고, 2%p 이상이 두 블록 이어지면 들어간다. 한 블록 뾰족은 거른다."""
    base = [(40, 50, 20)] * 3                                         # 역방향으로 가던 중(전체 선은 멀리 아래 — 붙어 있지 않음)
    o = _run(base + [(51, 50, 20), (56, 50, 20), (49, 50, 20), (53, 50, 20), (54, 50, 20), (55, 50, 20)], {'split': 0, 'tangle': 0})
    t = o[3:]
    assert [d['recv'] for d in t] == [False, False, True, False, False, False]      # 방향은 넘는 즉시 바뀐다
    assert [d['bet'] for d in t] == [False, False, False, False, True, True]         # 1%p(미달) · 6%p 한 번 · 도로 넘어감 · 3%p 한 번 · 두 번째 → 들어감
    assert t[0]['kind'] == 'wait' and '2%p 이상 2블록' in t[0]['why']


def test_near_pink_needs_bigger_gap():
    """"보라색과 겹쳐서 저기가 제일 애매했었어" — 조합과 전체 선이 붙어 있으면 5%p."""
    base = [(40, 50, 39)] * 3
    o = _run(base + [(53, 50, 52), (54, 50, 53), (56, 50, 55), (57, 50, 56)], {'split': 0, 'tangle': 0})
    assert [d['bet'] for d in o[3:]] == [False, False, False, True]   # 3·4%p 는 미달, 6·7%p 두 블록째에 들어감
    assert '전체 선과 붙어 있어' in o[3]['why']


def test_split_enters_before_gray_cross_and_falls_back():
    """"분리가 되면서 민트 선이 더 위에 오자마자 정방향으로, 회색 선보다 밑에 있어도 들어갔어"."""
    seq = [(40, 50, 39), (41, 50, 40), (42, 50, 41),                 # 역방향, 조합과 전체가 붙어 있음
           (48, 50, 44),                                              # 조합이 전체 위로 4%p 분리(회색 선은 아직 아래 · 3%p 안) → 정방향으로 들어감
           (48, 50, 44),
           (43, 50, 43)]                                              # 분리가 풀림 → 회색 선 쪽(역방향)으로 돌아감
    o = _run(seq, {'tangle': 0})
    assert [(d['recv'], d['bet']) for d in o] == [(True, True), (True, True), (True, True), (False, True), (False, True), (True, True)]
    assert o[3]['kind'] == 'split' and '분리' in o[3]['why'] and '분리가 풀려' in o[5]['why']
    off = _run(seq, {'tangle': 0, 'split': 0})
    assert all(d['recv'] for d in off)                                # 분리 신호를 끄면 회색 선 아래에서는 계속 역방향


def test_split_while_waiting_enters_at_once():
    base = [(40, 50, 39)] * 3
    o = _run(base + [(51, 50, 50), (54, 50, 50)], {'tangle': 0})      # 선을 넘고(붙어 있어 대기) → 같은 쪽으로 4%p 분리 → 바로 들어감
    assert [d['bet'] for d in o[3:]] == [False, True]


def test_tangle_rests_but_keeps_direction():
    """"3선이 꼬여 있잖아. 이럴 때가 제일 애매해. 안 들어가" — 조합 54 · 회색 53 · 전체 52."""
    o = _run([(60, 50, 40)] * 3 + [(54, 53, 52), (58, 54, 49)])
    assert (o[3]['recv'], o[3]['bet'], o[3]['kind']) == (False, False, 'tangle')
    assert (o[4]['recv'], o[4]['bet']) == (False, True)               # 다시 벌어지면 가던 방향으로 들어감
    assert _run([(60, 50, 40)] * 3 + [(54, 53, 52)], {'tangle': 0})[3]['bet']     # 꼬임 쉼을 끄면 그 블록도 건다


def test_manual_press_is_held_for_three_bets():
    seq = [(60, 50, 40)] * 8
    o = _run(seq, {'tangle': 0, 'split': 0}, man={103: True})          # 정방향 자리인데 103번에 손으로 역방향
    assert [d['recv'] for d in o] == [False, False, False, True, True, True, False, False]
    assert o[3]['kind'] == 'man' and o[6]['kind'] == 'wait'            # 세 번 건 뒤엔 규칙이 다시 읽는다(회색 선 위 → 정방향, 확인부터)


def test_missing_pink_line_still_works():
    o = _run([(60, 50, None), (40, 50, None), (39, 50, None), (38, 50, None)])
    assert [d['bet'] for d in o] == [True, False, True, True]          # 전체 선이 없으면 분리·꼬임 없이 회색 선 확인만


def _rows(n=420, seed=7):
    rnd = random.Random(seed); rows = []; hist = []; ah = []
    for i in range(n):
        a = rnd.choice([R, B]); o = B if a == R else R
        h = rnd.random() < (0.64 if (i // 40) % 2 else 0.36)
        hist.append(not h); ah.append(rnd.random() < 0.5)
        cw = sum(hist[-20:]) / len(hist[-20:]); c1 = sum(hist[-100:]) / len(hist[-100:]); aw = sum(ah[-20:]) / len(ah[-20:])
        rows.append({'gid': 7000 + i, 'actual': a, 'normal': o if h else a, 'recv': a if h else o, 'combo_w': round(cw, 3), 'combo_100r': round(c1, 3), 'ana_w': round(aw, 3),
                     'since': 1, 'mode': 'normal', 't': 1798800000.0 + i * 21, 'pick': None, 'why': '', 'chop': False})
    return rows


@pytest.fixture()
def world(monkeypatch):
    from services import practice
    from services.prediction import pattern_log
    rows = _rows()
    st = {'rows': rows[:300]}
    monkeypatch.setattr(practice, 'rows_snapshot', lambda: list(st['rows']))
    monkeypatch.setattr(pattern_log, '_cur', {'gid': None, 'snap': None})
    monkeypatch.setattr(pattern_log, '_back', {'since': 0, 'map': {}})
    monkeypatch.setattr(L, '_cache', {'key': None, 'val': None})
    return rows, st


def _ox(rows, e, jokers=()):
    r = rows[e]
    return {'daily_mode': 'normal', 'daily_since': r['since'], 'mood': {'combo_w': r['combo_w'], 'combo_100r': r['combo_100r'], 'ana_w': r['ana_w']},
            'gids': [x['gid'] for x in rows[:e]], 'acts': ''.join('R' if x['actual'] == R else 'B' for x in rows[:e]), 'jokers': list(jokers)}


def test_live_decision_equals_replay_after_the_fact(world):
    """다음 블록을 정하는 순간의 판단 = 지나고 나서 전체 기록을 한 번에 훑은 판단(연습기 방식)."""
    rows, st = world
    _s, full = G.replay(rows, dict(G.DEFAULTS))
    assert sum(1 for a, b in zip(full, full[1:]) if a['recv'] != b['recv']) >= 5 and any(not d['bet'] for d in full)
    for e in range(200, 400):
        st['rows'] = rows[:e]
        d = L.decide(_ox(rows, e), {}, rows[e]['gid'], opt=dict(G.DEFAULTS))
        assert d is not None and (d['recv'], d['bet']) == (full[e]['recv'], full[e]['bet']), e


def test_live_joker_skip_manual_and_modes(world):
    rows, st = world
    _s, full = G.replay(rows, dict(G.DEFAULTS))
    e = next(i for i in range(250, 400) if full[i]['bet'])
    st['rows'] = rows[:e - 1] + [dict(rows[e - 1], gid=rows[e - 1]['gid'])]      # 앞 블록까지
    d = L.decide(_ox(rows, e), {}, rows[e]['gid'], opt=dict(G.DEFAULTS)); assert d['bet'] and d['rest'] is None
    # 바로 앞에 조커 블록이 끼면(색 없는 줄) 그 다음 블록은 건너뜀
    jk = {'gid': rows[e]['gid'] - 0.5}
    st['rows'] = rows[:e] + [dict(rows[e - 1], gid=rows[e]['gid'] + 0, actual=None)]
    nxt = rows[e]['gid'] + 1
    ox = _ox(rows, e); ox['gids'] = ox['gids'] + []; L._cache['key'] = None
    d2 = L.decide(dict(ox, jokers=[rows[e]['gid']]), {}, nxt, opt=dict(G.DEFAULTS))
    assert d2 is not None and d2['bet'] is False and d2['kind'] == 'jk' and '조커 뒤' in d2['rest']
    assert jk
    # 손으로 누른 방향이 먼저
    st['rows'] = rows[:e]; L._cache['key'] = None
    want = not full[e]['recv']
    d3 = L.decide(_ox(rows, e), {}, rows[e]['gid'], opt=dict(G.DEFAULTS), man={rows[e]['gid']: want})
    assert d3['recv'] == want and d3['bet'] and d3['man'] and d3['hold_left'] == 3
    # 연패·퐁당 분석기일 땐 판단하지 않는다(예전 방식 그대로)
    assert L.decide(dict(_ox(rows, e), daily_mode='lose'), {}, rows[e]['gid'], opt=dict(G.DEFAULTS)) is None


def test_engine_desk_uses_same_rule_and_skips_other_rests():
    rows = _rows()
    PR = E2.prep(rows)
    cfg = dict(E2.base_cfg({'r_arrow': True, 'arrow_pct': 15, 'c_pong_zone': True, 'pong_zone_n': 8, 'c_time_rest_noon': True}, False), **PE.PRESETS['graph1']['cfg'])
    assert cfg['zw'] == 0 and cfg['tr'] == [] and cfg['gr'] == {'tangle': 0}
    aux = {}; pk = E2.picks(PR, cfg, use_martin=False, aux=aux)
    _s, full = G.replay(PR, dict(G.DEFAULTS, tangle=0))
    for i in range(40, len(PR)):
        if pk[i]:
            assert full[i]['bet'] and pk[i] == (PR[i]['recv'] if full[i]['recv'] else PR[i]['normal'])
        elif full[i]['bet'] is False:
            assert aux['det'][i][2].startswith('그래프 규칙') and bool(aux['det'][i][0]) == bool(full[i]['recv'])
    assert sum(1 for p in pk[40:] if p) > 150
    # 서버 숫자(그래프 옵션)를 따라간다 — 분리 스위치를 끄면 gr_base 의 split 이 0
    assert E2.base_cfg({'graph_split': False, 'graph_enter_pct': 4}, False)['gr_base'] == dict(enter=4.0, hold=2, near=3.0, near_enter=5.0, split=0, tangle=3.0, band=5.0)


def test_server_options():
    assert rules.SPEC['r_graph'][0] is False and rules.SPEC['graph_split'][0] is True and rules.SPEC['graph_tangle'][0] is True   # 기본은 꺼짐(사용자가 버튼으로 켬)
    for k, v in (('graph_enter_pct', 2), ('graph_hold_n', 2), ('graph_near_pct', 3), ('graph_near_enter_pct', 5), ('graph_split_pct', 3), ('graph_tangle_pct', 3)):
        assert rules.NUM_SPEC[k][0] == v and len(rules.NUM_SPEC[k]) == 8
    o = L.options(lambda k: rules.NUM_SPEC[k][0])
    assert o == dict(enter=2.0, hold=2, near=3.0, near_enter=5.0, split=3.0, tangle=3.0, band=5.0)
    assert rules.SPEC['graph_band'][0] is True and rules.NUM_SPEC['graph_band_pct'][0] == 5


def test_top_board_shows_joker_loss(monkeypatch):
    """[2027-01-02 19:04 사용자 "조커 실패가 OX 판에 나와줘야지"] 걸었는데 조커가 나온 블록은 상단 OX 에 실패(X) 칸으로 끼운다. 안 건 조커 블록은 칸 없음."""
    from services import bet_log
    from services.prediction import daily_live, service
    gids = [101, 102, 104, 105, 107]                       # 103·106 은 조커 블록(색 기록에 없음)
    ox = {'gids': gids, 'acts': 'RBRBR', 'jokers': [103, 106], 'history': {'daily_mix': {'cells': ['O', 'X', 'O', '', 'O']}}}
    monkeypatch.setattr(bet_log, '_cached', lambda: [{'gameID': 102, 'color': 'RED'}, {'gameID': 103, 'color': 'BLACK'}, {'gameID': 104, 'color': 'RED'}])
    monkeypatch.setattr(daily_live, 'snapshots', lambda g, since=0: {103: {'daily_recv_on': True}} if 103 in g else {})
    monkeypatch.setattr(daily_live, 'recv_shown', lambda g: {})
    monkeypatch.setattr(daily_live, 'recv_gids', lambda g: [])
    tb = service.top_board(ox, 50)
    assert tb['gids'] == [101, 102, 103, 104, 105, 107]    # 건 조커 블록(103)만 끼움 — 안 건 106 은 없음
    assert tb['cells'] == ['O', 'X', 'X', 'O', '', 'O'] and tb['jk'] == [0, 0, 1, 0, 0, 0]
    assert tb['kind'][2] == 'r' and tb['bet'] == [0, 1, 1, 1, 0, 0]


def test_pattern_log_tail_reads_only_the_end(tmp_path, monkeypatch):
    """[2027-01-02 19:06 사용자 "그래프가 실시간으로 바뀌게 … 분석기 속도에 문제가 생길까?"] 큰 그래프 자료는 기록 파일 끝에서 필요한 줄만 읽는다(전체를 읽는 rounds 와 같은 결과)."""
    import json as _json
    from services.prediction import pattern_log as PL
    f = tmp_path / 'pr.jsonl'
    with open(f, 'w', encoding='utf-8') as w:
        for g in range(1, 5001):
            w.write(_json.dumps({'gid': g, 'combo_w': 0.5, 'why': '가' * (g % 40)}, ensure_ascii=False) + '\n')
    monkeypatch.setattr(PL, 'ROUNDS_FILE', str(f))
    for n in (1, 7, 301, 1201):
        assert [r['gid'] for r in PL.tail(n)] == [r['gid'] for r in PL.rounds(0, n)] == list(range(5001 - n, 5001))
    assert len(PL.tail(99999)) == 5000
    monkeypatch.setattr(PL, 'ROUNDS_FILE', str(tmp_path / 'none.jsonl'))
    assert PL.tail(10) == []


def test_band_rest_when_three_lines_sit_near_fifty():
    """[2027-01-02 20:07~20:10 사용자 "50% 선 안에서 이렇게 꼬이는 상황 — 정인지 역인지 알 수가 없는 상황이잖아"] 세 선이 모두 45~55 안이면 안 건다(분리 신호가 떠도)."""
    seq = [(60, 50, 40)] * 3 + [(47, 51, 52), (46, 51, 50), (43, 51, 46), (44, 51, 47), (58, 52, 53)]
    o = _run(seq, {'band': 5})
    assert not o[3]['bet'] and not o[4]['bet'] and o[4]['kind'] == 'band'     # 셋 다 띠 안 → 쉼(막 넘은 첫 블록은 '확인 중'이 먼저 — 어느 쪽이든 안 검)
    assert o[5]['kind'] != 'band' and o[6]['kind'] != 'band'                                          # 조합이 45 아래로 나가면 띠 쉼이 아니다
    assert o[7]['kind'] != 'band'                                                                      # 위로 나가도 마찬가지
    assert '45~55' in o[4]['why']
    off = _run(seq, {'band': 0})
    assert all(d['kind'] != 'band' for d in off)
    assert _run([(52, 50, None)] * 3, {'band': 5})[2]['kind'] == 'band'                               # 전체 선 값이 없으면 두 선으로 본다


def test_split_does_not_flip_when_far_from_gray():
    """[2027-01-02 20:38 사용자 "50% 위에서 놀고 있는데 … 여기서 역방향을 타버리면 안 되지" → "수정해줘"] 20:30~20:33 실제 값"""
    from services import graph_rule as G
    st = G.State()
    seq = [(0.567, 0.492, 0.547), (0.615, 0.492, 0.592), (0.563, 0.482, 0.559), (0.563, 0.482, 0.533),
           (0.512, 0.472, 0.559), (0.556, 0.472, 0.573), (0.599, 0.472, 0.608), (0.638, 0.482, 0.649)]
    out = [st.step(100 + i, *v) for i, v in enumerate(seq)]
    assert all(d['recv'] is False for d in out)          # 회색 선 위 4%p → 분리가 떠도 정방향 그대로


def test_split_near_gray_still_enters_and_returns_when_far():
    from services import graph_rule as G
    st = G.State()
    st.step(1, 0.55, 0.60, 0.55); st.step(2, 0.54, 0.60, 0.55)          # 역방향, 전체 선과 붙어 있음
    d = st.step(3, 0.59, 0.60, 0.55)                                    # 회색 선 1 아래 · 전체 선 위로 4 분리 → 먼저 정방향
    assert d['recv'] is False and d['kind'] == 'split'
    d = st.step(4, 0.55, 0.60, 0.51)                                    # 분리는 그대로인데 회색 선에서 5 로 다시 멀어짐 → 역방향으로 돌아감
    assert d['recv'] is True
