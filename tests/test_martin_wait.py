"""[사용자 규칙] 마틴 중엔 자동 교체 미룸"""
import sys
import types

from services.prediction import auto_swap


def _desk(monkeypatch, **st):
    rd = types.ModuleType('services.remote_desk')
    rd.public = lambda: dict(st)
    monkeypatch.setitem(sys.modules, 'services.remote_desk', rd)
    import services
    monkeypatch.setattr(services, 'remote_desk', rd, raising=False)


def test_busy_when_martin_step(monkeypatch):
    _desk(monkeypatch, running=True, martinStep=2, nowBet='없음')
    assert auto_swap.martin_busy() == (True, 2)


def test_busy_when_bet_pending(monkeypatch):
    _desk(monkeypatch, running=True, martinStep=0, nowBet='5,000원 빨강')
    assert auto_swap.martin_busy()[0] is True


def test_free_at_step0(monkeypatch):
    _desk(monkeypatch, running=True, martinStep=0, nowBet='없음')
    assert auto_swap.martin_busy()[0] is False


def test_paused_mid_martin_still_busy(monkeypatch):
    _desk(monkeypatch, running=False, paused=True, martinStep=3, nowBet='없음')
    assert auto_swap.martin_busy()[0] is True
