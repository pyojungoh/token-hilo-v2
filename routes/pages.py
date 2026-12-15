from flask import Blueprint, render_template

bp = Blueprint('pages', __name__)


@bp.get('/')
def index():
    return render_template('index.html')


@bp.get('/m')
def mobile():
    """모바일 간단 보기: 상단바·시간 막대·카드/정꺽 그래프·예측기 4종만."""
    return render_template('mobile.html')
