"""[2027-01-01 19:41 사용자(표마왕) "이제 데스크를 만들고, 지켜봐 보자"] 표마왕 규칙(services/pyo_rule.py) — 방향·퐁당·조커."""
from services import pyo_rule as P
from services import practice_engine2 as E2
from services import practice_engine as E1

R, B = 'RED', 'BLACK'


def _row(gid, actual, recv_hit=None, cw=0.5, since=1, jk=0):
    """정방향 신호 = 결과와 같게/다르게 만들어 '역방향이 맞았나'를 정한다. recv_hit None 이면 신호 없음."""
    other = B if actual == R else R
    if recv_hit is None:
        nm = rc = None
    else:
        rc = actual if recv_hit else other
        nm = other if recv_hit else actual
    return {'gid': gid, 'actual': actual, 'normal': nm, 'recv': rc, 'combo_w': cw, 'combo_100r': 0.5, 'since': since, 'mode': 'normal', 'jk': jk, 't': 1.0}


def _state(rows, **opt):
    return P.State(rows, dict(opt))


def test_switch_needs_better_side_combo_and_losing():
    # 같은 채굴기 20블록: 역방향이 15블록 중 11번 맞음(최근 5블록도 4번) · 조합 42% → 정방향으로 지는 중이면 역방향으로
    hits = [False] * 5 + [True, False, True, True, False, True, True, True, False, True, True, True, True, False, True]
    rows = [_row(100 + i, R if i % 3 else B, h, cw=0.42) for i, h in enumerate(hits)] + [_row(200, R, True, cw=0.42)]
    st = _state(rows, use_pong=False, use_jk=False)
    i = len(rows) - 1
    assert st.side(i, False, 50, run=2) == (True, True)          # 2연패 중 → 역방향으로, 규칙이 덮어씀
    assert st.trace and st.trace[-1][2] == '역방향으로'
    st2 = _state(rows, use_pong=False, use_jk=False)
    assert st2.side(i, False, 50, run=0) == (False, False)       # 지고 있지 않으면 안 바꿈(가상 성적도 최근 판은 정방향이 맞음)
    rows3 = [dict(r, combo_w=0.58) for r in rows]
    st3 = _state(rows3, use_pong=False, use_jk=False)
    assert st3.side(i, False, 50, run=2) == (False, False)       # 조합 % 가 50% 위면 역방향으로 안 감


def test_jump_fast_lane_and_hold_and_revert():
    # 조합 % 가 3블록 사이 35 → 52%: 성적을 기다리지 않고 정방향으로
    rows = [_row(100 + i, R, i % 2 == 0, cw=0.35) for i in range(12)]
    rows += [_row(112, R, True, cw=0.41), _row(113, R, True, cw=0.47), _row(114, B, False, cw=0.52)]
    st = _state(rows, use_pong=False, use_jk=False)
    out = [st.side(i, True, 30 + i, run=0) for i in range(len(rows))]
    assert out[14] == (False, True) and '급등' in st.trace[-1][3]
    rows += [_row(115, R, True, cw=0.50), _row(116, B, True, cw=0.46), _row(117, R, True, cw=0.44), _row(118, B, True, cw=0.40)]
    # [19:53 사용자 "꼭 2연패를 보고 바꿀 순 없어"] 기본값은 바꾼 뒤 2번 틀려도 되돌리지 않는다
    st = _state(rows, use_pong=False, use_jk=False)
    out = [st.side(i, True, 30 + i, run=2) for i in range(18)]
    assert out[14][0] is False and out[15][0] is False and out[17] == (False, True)
    # ["갑자기 연패가 나오면 … 어느 쪽으로 쏠리기 시작했는지, 조합은 몇 % 인지"] 바꾼 쪽이 3블록 연달아 틀리고 실제 2연패+ · 조합 40% → 역방향으로
    assert st.side(18, True, 48, run=2) == (True, False) and '쏠리기 시작' in st.trace[-1][3]
    # 실제로 지고 있지 않으면(run 0) 쏠림만으로는 안 바꾼다
    st = _state(rows, use_pong=False, use_jk=False)
    out = [st.side(i, True, 30 + i, run=0) for i in range(19)]
    assert out[18] == (False, True)
    # 예전 방식(바꾼 뒤 2번 연달아 틀리면 되돌림)은 rev_n 을 주면 그대로 쓸 수 있다
    st = _state(rows[:18], use_pong=False, use_jk=False, rev_n=2)
    out = [st.side(i, True, 30 + i, run=0) for i in range(18)]
    assert out[17] == (True, False) and '되돌림' in st.trace[-1][3]


def test_history_restarts_at_rule_switch():
    # 바꾼 블록부터 새로 센다: 그 전 25블록이 정방향 우세였어도, 역방향으로 바꾼 뒤엔 그 기록이 다시 정방향으로 끌어내리지 않는다 (19:19 → 19:22 자리)
    rows = [_row(100 + i, R, False, cw=0.58) for i in range(25)]                      # 정방향이 25번 내리 맞음
    rows += [_row(125, R, True, cw=0.55), _row(126, B, True, cw=0.50), _row(127, R, True, cw=0.45)]   # 갑자기 역방향 3번
    rows += [_row(128, B, False, cw=0.50), _row(129, R, True, cw=0.47), _row(130, B, False, cw=0.51), _row(131, R, True, cw=0.48), _row(132, B, False, cw=0.52)]
    st = _state(rows, use_pong=False, use_jk=False)
    out = [st.side(i, False, 40 + i, run=(3 if i >= 28 else 0)) for i in range(len(rows))]
    assert out[28] == (True, True) and '쏠리기 시작' in st.trace[-1][3]               # 128 블록에서 역방향으로
    assert all(o == (True, True) for o in out[28:])                                   # 그 뒤 엎치락뒤치락해도 옛 기록 때문에 되돌아가지 않음
    assert len(st._hist(32, 25)) == 4                                                 # 바꾼 자리(128)부터만 셈


def test_after_swap_uses_combo_only():
    # 채굴기 교체 직후(같은 채굴기 기록 8블록 미만): 조합 37% 면 역방향으로 시작 (18:48 에 37% 인데 정방향으로 시작했던 자리)
    rows = [_row(100 + i, R, True, cw=0.5, since=1) for i in range(20)] + [_row(130, R, None, cw=0.37, since=2), _row(131, B, False, cw=0.37, since=2)]
    st = _state(rows, use_pong=False, use_jk=False)
    for i in range(20):
        st.side(i, False, 40 + i, run=0)
    assert st.side(20, False, 0, run=0) == (True, True) and '교체 직후' in st.trace[-1][3]


def test_pong_rest_only_in_long_pong_zone_or_when_losing():
    # 긴 퐁당(5퐁당)이 최근 세 번 나온 뒤, 지금 3퐁당 진행 중
    alt = ([R, B, R, B, R, B] + [B, B, R, R]) * 3 + [R, B, R, B] + [R]   # 맨 끝이 이번 블록
    rows = [_row(100 + i, c, True) for i, c in enumerate(alt)]
    st = _state(rows, use_dir=False, use_jk=False)
    i = len(rows) - 1
    assert st._alt(i) == 3 and st._long_pong(i)
    assert st.after(i, R, run=0) is None                          # 긴 퐁당 구간 + 퐁당 진행 중 → 쉼
    # 짧은 퐁당 위주(2~3퐁당 뒤 끊김): 긴 퐁당 구간 아님 → 연패 중일 때만 쉼
    seq = [R, R, B, R, B, B, R, B, R, R] * 6 + [B, R, B] + [R]    # 끝에 3퐁당 진행 중(맨 끝이 이번 블록)
    rows = [_row(100 + i, c, True) for i, c in enumerate(seq)]
    st = _state(rows, use_dir=False, use_jk=False)
    i = len(rows) - 1
    assert st._alt(i) == 3 and not st._long_pong(i)
    assert st.after(i, R, run=0) == R and st.after(i, R, run=2) is None


def test_joker_follows_recent_tendency():
    # 조커 5번 모두 다음 카드가 전 회차와 같은 색 → 이번 조커 뒤에도 전 회차 색
    rows = []
    g = 100
    for k in range(5):
        rows += [_row(g, R, True), _row(g + 1, B, True), _row(g + 2, B, True, jk=1), _row(g + 3, R, True)]; g += 4
    rows += [_row(g, R, True), _row(g + 1, R, None, jk=1)]
    st = _state(rows, use_dir=False, use_pong=False)
    assert st.after(len(rows) - 1, None, run=0) == R              # 신호가 없던 블록이어도 같은 색으로
    # 5번 모두 다른 색이었으면 다른 색
    rows = []; g = 100
    for k in range(5):
        rows += [_row(g, R, True), _row(g + 1, B, True), _row(g + 2, R, True, jk=1), _row(g + 3, R, True)]; g += 4
    rows += [_row(g, B, True), _row(g + 1, R, None, jk=1)]
    st = _state(rows, use_dir=False, use_pong=False)
    assert st.after(len(rows) - 1, B, run=0) == R
    # 3번만 같았으면 안 건드림
    rows = []; g = 100
    for k in range(5):
        rows += [_row(g, R, True), _row(g + 1, B, True), _row(g + 2, B if k < 3 else R, True, jk=1), _row(g + 3, R, True)]; g += 4
    rows += [_row(g, B, True), _row(g + 1, R, None, jk=1)]
    st = _state(rows, use_dir=False, use_pong=False)
    assert st.after(len(rows) - 1, 'BLACK', run=0) == 'BLACK'


def test_engine_runs_with_rule_and_without_it_is_unchanged():
    import random
    rnd = random.Random(7)
    rows = []
    cw = 0.5
    for i in range(400):
        a = rnd.choice([R, B]); h = rnd.random() < 0.5
        cw = min(0.9, max(0.1, cw + (0.05 if not h else -0.05)))
        rows.append(dict(_row(1000 + i, a, h, cw=round(cw, 2), since=1 + i // 90), pick=None, why='', chop=False))
    base = E2.base_cfg({'r_arrow': True, 'arrow_pct': 15, 'c_martin_rest': True, 'martin_rest_k': 4, 'martin_rest_win': 0, 'martin_rest_n': 10,
                        'c_short_zone': True, 'short_zone_mode': 4, 'short_zone_lose': 1, 'c_long_line': True, 'long_line_k': 7, 'r_pong_rest': False,
                        'r_arrow_hold': True, 'arrow_hold_n': 3}, False)
    assert base['fwa'] == 3
    a = E2.picks(rows, dict(base)); assert E2._PYO['last'] is None
    b = E2.picks(rows, dict(base, pyo={})); py = E2._PYO['last']
    assert len(a) == len(b) == 400 and py is not None and py.trace
    assert a != b                                                  # 규칙이 실제로 신호를 바꾼다
    assert E2.picks(rows, dict(base)) == a                         # 규칙 없는 계산은 그대로
    off = E2.picks(rows, dict(base, pyo=dict(use_dir=False, use_pong=False, use_jk=False)))
    assert off == a                                                # 규칙을 다 끄면 바탕과 똑같다


def test_desk_presets_and_log(tmp_path, monkeypatch):
    from services import practice
    # [20:22 사용자 "내 규칙대로 한다면 4연패 쉼도 필요가 없긴 한데"] 규칙 데스크는 부스트 대기(4연패 뒤 쉼) 없이 · 짝은 지금 설정 그대로
    # [20:26 사용자 "다른 옵션들도 그닥 필요없지 않은지 해볼래?" → "응 푸시해"] 꺼도 결과가 같은 셋(교체 직후 쉼 · 전환 미루기 · 5개 같으면 쉼)도 뺌
    # [20:55 사용자 "지금 보니까 오히려 방해돼 · 당연히 표마왕규칙에서도 없어야겠지"] 짧은 줄 구간 처리(1등 채굴기 따라가기)도 뺌
    assert E1.PRESETS['pyo1']['cfg'] == {'pyo': {}, 'warm': 0, 'fwa': 0, 'asr': 0, 'srw': 0} and E1.PRESETS['pyo1']['plan'] == 'bot' and E1.PRESETS['auto_base']['cfg'] == {}
    monkeypatch.setattr(practice, 'STATE_FILE', str(tmp_path / 'p.json')); monkeypatch.setattr(practice, 'ROWS_FILE', str(tmp_path / 'r.jsonl'))
    practice._reset_for_test()
    practice.ensure_defaults()
    ds = {x['preset']: x for x in practice.summary()}
    assert ds['pyo1']['plan'] == practice.PLANS['bot'] and ds['auto_base']['plan'] == practice.PLANS['bot']
    assert ds['pyo1']['kind'] == 'rb' and ds['pyo1']['pyo_log'] == [] and ds['auto_base']['pyo_log'] is None
    spec = dict(ds['pyo1']['spec']); assert '표마왕 규칙' in spec['채굴'] and '퐁당' in spec['쉼'] and '교체 직후' not in spec['쉼'] and '짧은 줄 구간 처리 없음' in spec['채굴']
    # 발동 기록: 이번 블록 것만 덧붙는다
    class _Py:
        trace = [(3, 500, '역방향으로', '조합 급락(60→44%)'), (9, 501, '쉼', '연패 중 3퐁당 진행')]; cur = [False, True]; ov = True
    monkeypatch.setitem(E2._PYO, 'last', _Py())
    d = {}
    practice._pyo_keep(d, 501, 1798790000.0)
    assert [e['ev'] for e in d['pyo_log']] == ['쉼'] and d['pyo_now'] == {'recv': True, 'by_rule': True} and len(d['pyo_log'][0]['at']) == 5
    practice._reset_for_test()


def test_combo_hist_for_mobile_graph(tmp_path, monkeypatch):
    """[2027-01-01 20:01 사용자 "시그널 오른쪽에 조합의 그래프"] 최근 조합 % 흐름: 오래된 것 → 지금, 신호 계산용 최근 목록은 안 건드림."""
    from collections import deque
    from services.prediction import pattern_log as pl
    monkeypatch.setattr(pl, '_recent', deque([{'gid': 10 + i, 'combo_w': 0.40 + i * 0.01, 'combo_100r': 0.5, 'recv_on': i % 2 == 0} for i in range(6)], maxlen=120))
    monkeypatch.setattr(pl, '_cur', {'gid': 16, 'snap': {'gid': 16, 'combo_w': 0.61, 'combo_100r': 0.52, 'recv_on': False}})
    monkeypatch.setattr(pl, '_hist_seed', {'done': False, 'rows': []})
    old = [{'gid': i, 'combo_w': 0.3, 'combo_100r': 0.5, 'recv_on': True} for i in range(1, 12)] + [{'gid': 12, 'combo_w': None}]
    monkeypatch.setattr(pl, 'rounds', lambda since=0, limit=5000, until=0: old)
    h = pl.combo_hist(12)
    assert [x[0] for x in h] == [5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16]       # 파일 꼬리(10 미만) + 최근 목록 + 진행 중 블록, 겹치지 않음
    assert h[-1] == [16, 0.61, 0.52, 0, 0, 0, None] and h[5] == [10, 0.4, 0.5, 1, 0, 0, None]   # 2027-01-02 일곱째 칸 = 전체 %(이 기록엔 없음)
    # [21:31 사용자 "채굴기가 바뀌면 그래프에 어디서 교체가 됐는지 표시"] 다섯째 칸: 앞 블록과 since 가 다른 자리만 1
    monkeypatch.setattr(pl, '_recent', deque([{'gid': 20 + i, 'combo_w': 0.5, 'combo_100r': 0.5, 'recv_on': False, 'since': 'A' if i < 4 else 'B'} for i in range(8)], maxlen=120))
    monkeypatch.setattr(pl, '_cur', {'gid': 28, 'snap': {'gid': 28, 'combo_w': 0.5, 'combo_100r': 0.5, 'recv_on': False, 'since': 'C'}})
    monkeypatch.setattr(pl, '_hist_seed', {'done': True, 'rows': []})
    h2 = pl.combo_hist(6)
    assert [x[0] for x in h2] == [23, 24, 25, 26, 27, 28] and [x[4] for x in h2] == [0, 1, 0, 0, 0, 1]   # 24 에서 A→B, 28 에서 B→C
    assert [x[4] for x in pl.combo_hist(40)][0] == 0                               # 맨 앞 점은 앞 블록을 모르니 교체로 안 침
    monkeypatch.setattr(pl, '_recent', deque([{'gid': 10 + i, 'combo_w': 0.40 + i * 0.01, 'combo_100r': 0.5, 'recv_on': i % 2 == 0} for i in range(6)], maxlen=120))
    monkeypatch.setattr(pl, '_cur', {'gid': 16, 'snap': {'gid': 16, 'combo_w': 0.61, 'combo_100r': 0.52, 'recv_on': False}})
    monkeypatch.setattr(pl, '_hist_seed', {'done': True, 'rows': old})
    assert len(pl._recent) == 6                                                    # 신호 계산에 쓰는 목록은 그대로
    monkeypatch.setattr(pl, 'rounds', lambda *a, **k: (_ for _ in ()).throw(AssertionError('파일은 한 번만 읽는다')))
    assert len(pl.combo_hist(12)) == 12
    # 화면 상태(가벼운 쪽)에 실림
    from services.prediction import service
    lite = service._lite({'ox_panels': {'mood': {'combo_w': 0.61}}})
    assert lite['ox_panels']['mood']['combo_hist'][-1][0] == 16 and lite['ox_panels']['mood']['combo_w'] == 0.61


def test_combo_long_for_popup(monkeypatch):
    """[2027-01-01 21:57 사용자 "그래프 누르면 좀 더 많은 기록의 그래프를 팝업으로 — 분석기를 바꿀지 말지 고르게"] 긴 조합 흐름 + 채굴기 묶음별 성적."""
    from services.prediction import pattern_log as pl
    rows = []
    for i in range(70):
        since = 'A' if i < 30 else 'B'
        pick = R if i % 2 == 0 else None
        actual = R if i % 4 == 0 else B
        r = {'gid': 100 + i, 't': 1798800000 + i * 21, 'since': since, 'mode': 'normal', 'combo_w': 0.5 + (i % 5) * 0.01, 'combo_100r': 0.5, 'recv_on': i >= 50, 'pick': pick, 'actual': actual}
        if i == 44:
            r.pop('actual')                       # 조커 블록: 신호가 나갔으면 실패로 센다
        rows.append(r)
    monkeypatch.setattr(pl, 'rounds', lambda since=0, limit=5000, until=0: rows[-int(limit):])
    monkeypatch.setattr(pl, 'tail', lambda n: rows[-int(n):])   # 2027-01-02: 큰 그래프는 파일 끝에서 필요한 줄만 읽는다
    monkeypatch.setattr(pl, '_cur', {'gid': 170, 'snap': {'gid': 170, 't': 1798802000, 'since': 'B', 'mode': 'normal', 'combo_w': 0.61, 'combo_100r': 0.52, 'recv_on': True, 'pick': R}})
    d = pl.combo_long(50)
    pts, segs = d['points'], d['segs']
    assert d['n'] == 50 and len(pts) == 50 and pts[-1][0] == 170 and pts[-1][6] is None          # 맨 끝은 진행 중 블록(결과 없음)
    assert [p[0] for p in pts if p[5]] == [130]                                                    # 교체 자리는 A→B 한 곳
    assert pts[0][0] == 121 and pts[0][5] == 0                                                     # 창 맨 앞은 교체로 안 침
    assert [(s['cut'], s.get('now', False)) for s in segs] == [(True, False), (False, True)]
    a, b = segs
    assert a['blocks'] == 9 and b['blocks'] == 41 and b['from'] == rows[30]['t']
    # B 묶음: 짝수 블록에만 신호(130~168 → 20번), 4의 배수 블록만 성공, 144 는 조커(실패)
    assert b['n'] == 20 and b['w'] == sum(1 for i in range(30, 70, 2) if i % 4 == 0 and i != 44) and b['mx'] >= 1
    assert pts[[p[0] for p in pts].index(144)][6] == 0
    assert pl.combo_long('x')['n'] == 300 and pl.combo_long(5)['n'] == 50 and pl.combo_long(99999)['n'] == 1200


def test_jump_needs_combo_on_that_side():
    """[2027-01-01 22:10 사용자 "방금 다운된 게 아직 높은 구간에서 마음대로 바뀌었어"] 22:00:54 조합 82→66% 급락에 역방향으로 넘어가 7연패(−49.5C).
    빠른 길(조합 급변)은 조합이 실제로 그쪽(50% 건너편)에 와 있을 때만 — 높은 구간에서 떨어졌다고 역방향으로 가지 않는다."""
    def rows_with(cws):
        return [_row(100 + i, R if i % 2 else B, False, cw=c) for i, c in enumerate(cws)]
    hi = rows_with([0.80, 0.82, 0.83, 0.82, 0.74, 0.66])                 # 82 → 66% (3블록에 −16%p) 이지만 아직 66%
    st = _state(hi, use_pong=False, use_jk=False)
    assert st.side(len(hi) - 1, False, 40, run=2) == (False, False)      # 정방향 그대로
    assert P.DEFAULTS['jump_side'] == 'half'
    lo = rows_with([0.62, 0.63, 0.62, 0.60, 0.52, 0.44])                 # 60 → 44%: 50% 아래로 내려옴 → 역방향으로
    st = _state(lo, use_pong=False, use_jk=False)
    assert st.side(len(lo) - 1, False, 40, run=2) == (True, True) and '조합 급락' in st.trace[-1][3]
    up = rows_with([0.30, 0.32, 0.30, 0.31, 0.40, 0.47])                 # 31 → 47%: 아직 50% 아래 → 정방향으로 안 감
    st = _state(up, use_pong=False, use_jk=False)
    assert st.side(len(up) - 1, True, 40, run=2) == (True, False)
    up2 = rows_with([0.30, 0.32, 0.30, 0.36, 0.45, 0.53])                # 36 → 53%: 50% 위로 올라옴 → 정방향으로
    st = _state(up2, use_pong=False, use_jk=False)
    assert st.side(len(up2) - 1, True, 40, run=2) == (False, True) and '조합 급등' in st.trace[-1][3]
    st = _state(hi, use_pong=False, use_jk=False, jump_side='any')       # 예전 방식(위치 안 봄)으로 돌리면 넘어간다
    assert st.side(len(hi) - 1, False, 40, run=2) == (True, True)
