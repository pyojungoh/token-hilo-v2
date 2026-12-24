"""[사용자 요청 2026-12-24] 6연속 실패부터 결과·보유·다음 금액, 마지막 단계 실패면 부스트 실패."""
from services.prediction.mood_alerts import boost_text

PLAN = [5000, 10000, 17500, 35000, 60000, 100000, 150000, 377500, 377500]
DESK = {'martinCustom': True, 'martinPlan': PLAN, 'tableMoney': 853200}


def row(step, win, amt, delta=None):
    return {'color': 'RED', 'result': 'RED' if win else 'BLACK', 'step': step, 'amount': amt, 'delta': delta}


def test_quiet_before_6():
    assert boost_text(row(4, False, 35000), DESK) is None
    assert boost_text(row(5, False, 60000), DESK) is None
    assert boost_text(row(0, True, 60000, 58200), DESK, row(4, False, 35000)) is None


def test_from_6():
    t = boost_text(row(6, False, 100000), DESK, row(5, False, 60000))
    assert '6연속 실패' in t and '10.00C → 실패' in t and '보유 85.32C' in t and '다음 15.00C (7단계)' in t


def test_win_after_6():
    t = boost_text(row(0, True, 150000, 145500), DESK, row(6, False, 100000))
    assert '✅ 성공' in t and '6연속 실패 끝' in t and '+14.55C' in t


def test_boost_fail():
    t = boost_text(row(9, False, 377500), DESK, row(8, False, 377500))
    assert '💥 부스트 실패' in t and '9단계 모두 실패' in t
    t2 = boost_text(row(0, False, 377500), DESK, row(8, False, 377500))   # 봇이 끝나고 0으로 돌린 경우
    assert t2 and '부스트 실패' in t2
