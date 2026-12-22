"""[사용자 요청 2026-12-22] /console 채굴기 콘솔 화면이 뜨는지."""
import os

import pytest

flask = pytest.importorskip('flask')
from routes import pages  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_console_page_renders():
    app = flask.Flask(__name__, template_folder=os.path.join(ROOT, 'templates'), static_folder=os.path.join(ROOT, 'static'))
    app.register_blueprint(pages.bp)
    res = app.test_client().get('/console')
    assert res.status_code == 200
    body = res.get_data(as_text=True)
    assert 'js/console.js' in body and 'css/console.css' in body
    assert 'href="/m"' in body   # 상세 설정은 기존 모바일 화면으로


def test_console_files_exist():
    for rel in ('static/js/console.js', 'static/css/console.css'):
        assert os.path.exists(os.path.join(ROOT, rel)), rel
