"""[2026-12-24] 픽이 바뀌면 봇(가벼운 판)에 다시 보냄."""
import pytest

pytest.importorskip("flask_socketio")
from services.prediction import service as sv  # noqa: E402


def _lite(g, pick, why=''):
    return {'next': {'gameID': g}, 'ox_panels': {'current': {'daily_mix': pick}, 'pick_recv': False, 'pick_why': why}}


def test_send_only_when_changed(monkeypatch):
    sent = []
    monkeypatch.setattr(sv.socketio, 'emit', lambda name, data, to=None: sent.append((name, to, data['ox_panels']['current']['daily_mix'])))
    monkeypatch.setattr(sv, '_lite_sent', {'sig': None})
    sv._send_lite(_lite(1, None, '마틴 쉼'), force=True)
    sv._send_lite(_lite(1, None, '마틴 쉼'))          # 같음 → 안 보냄
    sv._send_lite(_lite(1, 'RED'))                    # 픽 바뀜 → 보냄
    sv._send_lite(_lite(1, 'RED'))                    # 같음
    sv._send_lite(_lite(2, 'RED'), force=True)        # 새 블록 → 늘 보냄
    assert sent == [('prediction', 'lite', None), ('prediction', 'lite', 'RED'), ('prediction', 'lite', 'RED')]
