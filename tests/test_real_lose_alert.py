"""[사용자 요청 2026-12-23] 역방향 4연패 알림은 실제로 걸어서 진 것만 센다."""
import sys, types
from services.prediction import mood_alerts as ma


def _rows(rows, monkeypatch):
    fake = types.SimpleNamespace(recent=lambda n=60: rows)
    import services
    monkeypatch.setattr(services, 'bet_log', fake, raising=False)
    monkeypatch.setitem(sys.modules, 'services.bet_log', fake)


def test_counts_real_losses_newest_first(monkeypatch):
    L = {'color': 'RED', 'result': 'BLACK'}
    W = {'color': 'RED', 'result': 'RED'}
    _rows([{'color': 'RED', 'result': None}, L, {'color': 'RED', 'result': 'JOKER'}, L, L, L, W, L], monkeypatch)
    assert ma._real_lose_streak() == 4


def test_zero_after_win(monkeypatch):
    _rows([{'color': 'BLACK', 'result': 'BLACK'}, {'color': 'RED', 'result': 'BLACK'}], monkeypatch)
    assert ma._real_lose_streak() == 0
