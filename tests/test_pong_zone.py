"""[사용자 요청 2026-12-23] 긴 교차 구간: 주의 표시는 항상, 옵션 켜면 정한 블록 쉼."""
from services.prediction import pong_zone as pz


def test_short_only():
    assert pz.short_only('RBRRBRBBRBRB', 12)
    assert not pz.short_only('RBRRRBRBBRBR', 12)      # 3장 줄 있음
    assert not pz.short_only('RBRB', 12)


def test_watch_when_off():
    pz.reset()
    s = pz.step(100, 'BBBB' + 'RBRRBRBBRBRB', False, 12, 15)
    assert s == {'rest': False, 'left': 0, 'n': 12}
    assert pz.step(101, 'RRRR', False, 12, 15) is None


def test_rest_when_on_counts_down():
    pz.reset()
    assert pz.step(100, 'RBRRBRBBRBRB', True, 12, 15)['left'] == 15
    s = pz.step(105, 'RRRRR', True, 12, 15)            # 추세가 나와도 정한 만큼은 쉼
    assert s['rest'] and s['left'] == 10
    assert pz.step(115, 'RRRRR', True, 12, 15) is None
