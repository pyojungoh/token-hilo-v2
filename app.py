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

    # [2027-01-01 사용자 "없잖아" — 푸시했는데 휴대폰엔 예전 practice.js 가 남아 새 화면이 안 보였다]
    #   1) url_for('static', …) 주소 끝에 파일 수정 시각을 붙여, 파일이 바뀌면 주소가 달라지게 한다.
    #   2) 정적 파일은 쓸 때마다 서버에 "바뀌었나" 확인하게 한다(no-cache = 안 바뀌었으면 304 로 짧게 끝남). import 로 불러오는 모듈 파일에도 적용된다.
    import os as _os

    @app.url_defaults
    def _static_version(endpoint, values):
        if endpoint == 'static' and 'filename' in values and 'v' not in values:
            try:
                values['v'] = int(_os.path.getmtime(_os.path.join(app.static_folder, values['filename'])))
            except OSError:
                pass

    @app.after_request
    def _static_revalidate(resp):
        from flask import request as _rq
        if _rq.path.startswith('/static/'):
            resp.headers['Cache-Control'] = 'no-cache'
        return resp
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
