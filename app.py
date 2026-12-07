"""Flask 앱 생성: 확장 초기화, 라우트·소켓 등록, 수집기 시작만 한다."""
from flask import Flask

import routes
from config import PORT
from core.realtime import socketio
from services import broadcaster, collector
from services.game_state import state
from services.prediction import service as prediction_service
from services.storage import round_log
from sockets import handlers


def create_app():
    app = Flask(__name__)
    socketio.init_app(app, cors_allowed_origins='*', async_mode='threading')
    routes.register(app)
    handlers.register(socketio, state)
    round_log.restore(state)
    round_log.attach(state)
    broadcaster.attach(state)
    prediction_service.attach(state)
    collector.start(state)
    return app


app = create_app()

if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=PORT, allow_unsafe_werkzeug=True)
