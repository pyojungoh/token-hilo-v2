"""상태 변경 → 접속한 모든 브라우저에 Socket.IO로 전송."""
import time

from core.realtime import socketio


def attach(state):
    def on_change(event, payload):
        if isinstance(payload, dict):
            payload = dict(payload, server_time=time.time())
        socketio.emit(event, payload)

    state.subscribe(on_change)
