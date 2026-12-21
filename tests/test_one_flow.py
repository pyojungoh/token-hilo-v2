"""[사용자 규칙] 화살표 기준이면 정상 분석기는 한 흐름(같은 색을 많이 내는 것끼리)으로 고름"""
from services.prediction import daily_combo as dc


def _item(rank, cols, tier=0):
    return ((tier, 0, -0.5, 4, 1.0, -300 - rank), (rank,), 300, 1, 4, 150, tuple(cols))


def test_one_flow_prefers_agreeing():
    n = 100
    base = [1 if i % 2 else -1 for i in range(n)]
    same = list(base)
    opp = [-x for x in base]
    pool = [_item(0, base), _item(1, opp), _item(2, opp), _item(3, same), _item(4, same), _item(5, same), _item(6, same)]
    got = dc.one_flow_pick(pool, k=5, cands=15)
    ranks = [p[1][0] for p in got]
    assert ranks == [0, 3, 4, 5, 6]


def test_one_flow_keeps_tier0_when_enough():
    n = 100
    base = [1] * n
    pool = [_item(i, base, tier=0) for i in range(5)] + [_item(9, base, tier=1)]
    got = dc.one_flow_pick(pool, k=5)
    assert all(p[0][0] == 0 for p in got)


def test_small_pool_unchanged():
    pool = [_item(i, [1] * 100) for i in range(3)]
    assert dc.one_flow_pick(pool, k=5) == pool


def test_weak_agreeing_combo_skipped():
    n = 100
    base = [1 if i % 2 else -1 for i in range(n)]
    good = [_item(i, base) for i in range(5)]
    weak = ((0, 0, -0.5, 4, 1.0, -300), (9,), 300, 1, 4, 120, tuple(base))   # 40% 짜리
    pool = good[:1] + [weak] + good[1:] + [_item(7, [-x for x in base])]
    got = dc.one_flow_pick(pool, k=5)
    assert all(p[1][0] != 9 for p in got)

