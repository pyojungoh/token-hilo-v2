"""[2027-01-01 23:44 사용자 "그래프나 종합 OX 들도 갖고 온 분석기의 과거 내역으로 바뀌어야 방향 잡기가 좋을 텐데, 내가 하던 게 이어지는 것 같아"]
교체 전 블록의 조합 % 는 '지금 분석기였다면 보였을 값'으로 바꿔 그린다(작은 그래프) · 큰 그래프에는 겹쳐 그릴 자료를 따로 준다."""
from collections import deque


def _setup(pl, monkeypatch):
    rows = [{'gid': 100 + i, 'combo_w': 0.30, 'combo_100r': 0.40, 'recv_on': True, 'since': 90 if i < 3 else (103 if i < 6 else 106)} for i in range(9)]
    monkeypatch.setattr(pl, '_recent', deque(rows, maxlen=120))
    monkeypatch.setattr(pl, '_cur', {'gid': 109, 'snap': {'gid': 109, 'combo_w': 0.62, 'combo_100r': 0.55, 'recv_on': False, 'since': 106}})
    monkeypatch.setattr(pl, '_hist_seed', {'done': True, 'rows': []})
    return rows


def test_graph_before_swap_uses_new_set_past(monkeypatch):
    from services.prediction import pattern_log as pl
    _setup(pl, monkeypatch)
    pl.set_back(0, [])
    h0 = pl.combo_hist(40)
    assert [p[5] for p in h0] == [0] * 10 and [p[4] for p in h0] == [0, 0, 0, 1, 0, 0, 1, 0, 0, 0]      # 넘겨받은 게 없으면 예전 그대로(기록 값 · 교체 표시 둘)
    # 지금 분석기(106 에서 교체)의 과거: 100~105 블록 중 103 은 보여 줄 값이 없었음
    pl.set_back(106, [[100, 0.70, 0.60], [101, 0.72, 0.60], [102, 0.75, None], [104, 0.66, 0.61], [105, 0.64, 0.61], [106, 0.99, 0.99]])
    h = pl.combo_hist(40)
    assert [p[0] for p in h] == [100, 101, 102, 104, 105, 106, 107, 108, 109]                           # 값이 없던 103 은 빠짐
    assert [p[1] for p in h[:5]] == [0.70, 0.72, 0.75, 0.66, 0.64] and [p[5] for p in h] == [1, 1, 1, 1, 1, 0, 0, 0, 0]
    assert h[2][2] == 0.40                                                                               # 100블록 평균이 없으면 기록 값을 둠
    assert [p[4] for p in h] == [0, 0, 0, 0, 0, 1, 0, 0, 0]                                              # 교체 표시는 지금 분석기로 바뀐 자리 하나만
    assert h[5][1] == 0.30 and h[-1][1] == 0.62                                                          # 교체 뒤는 그때 찍힌 값 그대로(넘겨받은 106 은 안 씀)
    assert h[0][3] == 1                                                                                  # 방향 띠(그때 실제 방향)는 그대로


def test_back_of_another_set_is_ignored(monkeypatch):
    from services.prediction import pattern_log as pl
    _setup(pl, monkeypatch)
    pl.set_back(103, [[100, 0.70, 0.60], [101, 0.72, 0.60]])       # 이미 지나간 묶음의 것(막 교체돼 아직 새로 계산 전)
    assert [p[5] for p in pl.combo_hist(40)] == [0] * 10      # 넘겨받은 것이 더 예전 묶음이면 안 씀
    pl.set_back(0, [])


def test_long_graph_gives_overlay(monkeypatch):
    from services.prediction import pattern_log as pl
    rows = [{'gid': 100 + i, 't': 1000 + i, 'combo_w': 0.30, 'combo_100r': 0.40, 'recv_on': False, 'since': 90 if i < 60 else 160, 'pick': 'RED', 'actual': 'RED'} for i in range(80)]
    monkeypatch.setattr(pl, 'rounds', lambda since=0, limit=5000, until=0: rows[-limit:])
    monkeypatch.setattr(pl, 'tail', lambda n: rows[-int(n):])   # 2027-01-02: 큰 그래프는 파일 끝에서 필요한 줄만 읽는다
    monkeypatch.setattr(pl, '_cur', {'gid': 179, 'snap': None})
    pl.set_back(160, [[g, 0.7, 0.6] for g in range(90, 160)])
    d = pl.combo_long(50)
    g0 = d['points'][0][0]
    assert d['back'] and d['back'][0][0] == g0 and d['back'][-1][0] == 159 and all(g0 <= b[0] < 160 for b in d['back'])   # 창 안 · 교체 전 블록만
    assert all(len(p) == 8 for p in d['points'])   # 2027-01-02 여덟째 칸 = 전체 %
                                                             # 기록 점은 그대로
    pl.set_back(0, [])
    assert pl.combo_long(50)['back'] == []


def test_right_after_swap_shows_new_past_at_once(monkeypatch):
    """[2027-01-02 01:05 사용자 "분석기 교체를 해도 그래프가 바뀌질 않지"] 교체한 직후(블록 기록·진행 중 블록엔 아직 예전 묶음)에도
    summary 가 넘긴 새 묶음의 과거를 바로 쓴다 — 전엔 교체 뒤 첫 블록이 끝날 때까지 예전 선이 그대로 보였다."""
    from services.prediction import pattern_log as pl
    _setup(pl, monkeypatch)                                   # 기록 100~108 (마지막 묶음 106) · 진행 중 109 (아직 106 으로 찍혀 있음)
    pl.set_back(109, [[g, 0.70 + (g - 100) * 0.01, 0.6] for g in range(100, 109)])    # 109 부터 새 묶음
    h = pl.combo_hist(40)
    assert [p[0] for p in h] == list(range(100, 110))
    assert [p[5] for p in h] == [1] * 9 + [0] and [p[4] for p in h] == [0] * 9 + [1]      # 기록된 블록은 전부 새 묶음의 과거, 교체 표시는 진행 중 블록에
    assert h[0][1] == 0.70 and h[8][1] == 0.78 and h[9][1] == 0.62
    pl.set_back(0, [])


def test_no_swap_mark_when_swap_is_outside_window(monkeypatch):
    """[2027-01-02 01:34 점검] 교체가 그래프 창보다 왼쪽(밖)이면 맨 앞 점에 교체 표시를 붙이지 않는다."""
    from services.prediction import pattern_log as pl
    _setup(pl, monkeypatch)                                   # 창 안 블록 100~109 는 90·103·106 묶음
    pl.set_back(95, [[g, 0.7, 0.6] for g in range(80, 95)])   # 지금 묶음은 95 에서 시작(창 밖) — 다시 계산한 과거도 전부 창 밖
    monkeypatch.setattr(pl, '_recent', __import__('collections').deque([{'gid': 100 + i, 'combo_w': 0.3, 'combo_100r': 0.4, 'recv_on': True, 'since': 95} for i in range(9)], maxlen=120))
    monkeypatch.setattr(pl, '_cur', {'gid': 109, 'snap': {'gid': 109, 'combo_w': 0.62, 'combo_100r': 0.55, 'recv_on': False, 'since': 95}})
    h = pl.combo_hist(40)
    assert [p[4] for p in h] == [0] * 10 and [p[5] for p in h] == [0] * 10
    pl.set_back(0, [])
