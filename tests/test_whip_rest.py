"""[사용자 요청 2026-12-24] 엇박자 쉼: 최근 n블록 안에 방향이 k번 이상 바뀌면 쉼."""
from services.prediction import whip_rest as wr


def feed(seq, start=100):
    wr.reset()
    for i, s in enumerate(seq):
        wr.record(start + i, s)
    return start + len(seq) - 1


def test_two_flips_within_window():
    g = feed([False] * 10 + [True] * 5 + [False] * 3)
    assert wr.flips(g, 20) == 2
    assert wr.check(g, 20, 2) == {'flips': 2, 'n': 20, 'k': 2}


def test_old_flips_drop_out():
    g = feed([False, True, False] + [False] * 25)
    assert wr.flips(g, 20) == 0
    assert wr.check(g, 20, 2) is None


def test_same_block_overwrites_and_flip_on_current_block_counts():
    wr.reset()
    wr.record(1, False); wr.record(2, False); wr.record(2, True)
    assert wr.flips(2, 20) == 1
    wr.record(3, False)
    assert wr.check(3, 20, 2)['flips'] == 2


def test_ignores_older_gid():
    wr.reset()
    wr.record(10, False); wr.record(9, True)
    assert wr.flips(10, 20) == 0
