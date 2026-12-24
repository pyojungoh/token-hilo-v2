"""[사용자 요청 2026-12-24] 채굴 기록 ↔ 실제 보유 어긋남."""
from services.prediction.mood_alerts import money_gap

DESK = {'sessionStartedAt': 1000, 'sessionStart': 600000, 'tableMoney': 650000, 'sessionCashout': 0, 'sessionDeposit': 0}


def test_gap():
    rows = [{'at': 1500, 'color': 'RED', 'result': 'RED', 'delta': 50000}]
    assert money_gap(DESK, rows) == (0, 50000, 50000)
    rows.append({'at': 1600, 'color': 'BLACK', 'result': 'RED', 'delta': -100000})   # 게임엔 안 들어간 배팅
    assert money_gap(DESK, rows)[0] == 100000


def test_pending_and_old():
    rows = [{'at': 500, 'color': 'RED', 'result': 'BLACK', 'delta': -5000},        # 이번 판 전
            {'at': 1500, 'color': 'RED', 'result': '', 'delta': None}]             # 결과 전
    assert money_gap(DESK, rows) is None
    assert money_gap({**DESK, 'tableMoney': None}, []) is None
    assert money_gap(DESK, rows[:1]) == (50000, 0, 50000)
