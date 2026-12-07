"""원본 Socket.IO v2 서버 연결 (Engine.IO 3 프로토콜을 websocket-client로 직접 처리).
python-socketio 5.x 클라이언트는 Engine.IO 3 서버에 붙지 못해 별도 구현한다."""
import json
import threading
import time
from urllib.parse import urlencode, urlparse

import websocket

from config import UPSTREAM_RECONNECT_MAX_SEC


def build_ws_url(base_url, service):
    u = urlparse(base_url)
    scheme = 'wss' if u.scheme in ('https', 'wss') else 'ws'
    query = urlencode({'EIO': '3', 'transport': 'websocket', 'service': service})
    return f'{scheme}://{u.netloc}/socket.io/?{query}'


class UpstreamSocket:
    """on_event(name, data), on_health(ok, error) 콜백으로 결과를 넘긴다."""

    def __init__(self, base_url, service, on_event, on_health):
        self._url = build_ws_url(base_url, service)
        self._on_event = on_event
        self._on_health = on_health

    def start(self):
        threading.Thread(target=self._run, name='upstream-socket', daemon=True).start()

    def _run(self):
        backoff = 0.5
        while True:
            try:
                self._session()
                backoff = 0.5
            except Exception as e:
                self._on_health(ok=False, error=str(e)[:120])
            time.sleep(backoff)
            backoff = min(UPSTREAM_RECONNECT_MAX_SEC, backoff * 2)

    def _session(self):
        ws = websocket.create_connection(self._url, timeout=10, header=['User-Agent: Mozilla/5.0'])
        ws.settimeout(1.0)
        ping_interval = 25.0
        last_ping = time.time()
        try:
            while True:
                if time.time() - last_ping >= ping_interval:
                    ws.send('2')
                    last_ping = time.time()
                try:
                    msg = ws.recv()
                except websocket.WebSocketTimeoutException:
                    continue
                if not msg:
                    raise ConnectionError('연결 종료')
                ping_interval = self._handle(ws, msg, ping_interval)
        finally:
            try:
                ws.close()
            except Exception:
                pass

    def _handle(self, ws, msg, ping_interval):
        kind, body = msg[0], msg[1:]
        if kind == '0':
            info = json.loads(body or '{}')
            return max(5.0, (info.get('pingInterval') or 25000) / 1000.0)
        if kind == '2':
            ws.send('3' + body)
        elif kind == '1':
            raise ConnectionError('서버가 연결을 닫음')
        elif kind == '4':
            self._handle_socketio(body)
        return ping_interval

    def _handle_socketio(self, body):
        if body.startswith('0'):
            self._on_health(ok=True, error=None)
        elif body.startswith('1'):
            raise ConnectionError('Socket.IO 연결 해제')
        elif body.startswith('2'):
            start = body.find('[')
            if start < 0:
                return
            packet = json.loads(body[start:])
            if packet:
                self._on_event(packet[0], packet[1] if len(packet) > 1 else None)
        elif body.startswith('4'):
            self._on_health(ok=False, error='Socket.IO 오류: ' + body[1:120])
