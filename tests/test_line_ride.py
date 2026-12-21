from services.prediction import line_ride, rules


def test_ride_after_failed_break():
    line_ride.reset()
    # BB 줄에서 직전 픽 RED(꺾기) → 졌음 → BBB(3장), 이번 픽 RED → BLACK 으로 바꿈
    p, riding, n, c = line_ride.step('RBBB', 'RED', 'RED', 3)
    assert (p, riding, n, c) == ('BLACK', True, 3, 'BLACK')
    # 줄 계속: 직전 픽 BLACK(탐)이어도 계속 탐
    assert line_ride.step('RBBBB', 'BLACK', 'RED', 3)[:2] == ('BLACK', True)
    # 쉼은 그대로 쉼
    assert line_ride.step('RBBBB', 'BLACK', None, 3)[0] is None
    # 줄 끝남 → 원래 픽
    assert line_ride.step('RBBBBR', 'BLACK', 'BLACK', 3)[:2] == ('BLACK', False)
    assert line_ride.step('RBBBBRB', 'BLACK', 'RED', 3)[:2] == ('RED', False)


def test_no_ride_without_failed_break_or_short_line():
    line_ride.reset()
    assert line_ride.step('RBBB', 'BLACK', 'RED', 3)[:2] == ('RED', False)   # 직전엔 따라갔음
    assert line_ride.step('RBB', 'RED', 'RED', 3)[:2] == ('RED', False)      # 2장은 아직
    line_ride.reset()


def test_rule_defaults():
    assert rules.SPEC['c_line_ride'][0] is True
    assert rules.NUM_SPEC['line_ride_k'][0] == 3


def test_ride_series_per_analyzer():
    R, B = 1, -1
    acts = [R, B, B, B, B, R]
    # 판 2·3 에서 RED(꺾기) → 졌음. 판 4 시점 줄 BLACK 3장 → 판 4·5 는 BLACK 으로 탐
    cols = [R, R, R, R, R, R]
    out = line_ride.ride_series(cols, acts, 3)
    assert out == [R, R, R, R, B, B]
    # 꺾기 시도가 없던 분석기는 그대로
    assert line_ride.ride_series([0, 0, 0, 0, R, R], acts, 3)[4] == R
    # 다음 판(지금): 줄이 R 1장 → 원래 픽
    assert line_ride.ride_now(cols, acts, B, 3) == B
    assert line_ride.ride_now([R, R, R], [R, B, B], R, 2) == B   # 2장 기준
