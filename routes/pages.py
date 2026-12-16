import re

from flask import Blueprint, abort, render_template

from services import bet_log

bp = Blueprint('pages', __name__)


@bp.get('/')
def index():
    return render_template('index.html')


@bp.get('/book')
def book():
    """월별 손익. 날짜를 누르면 그날 기록으로 간다."""
    return render_template('book.html', months=bet_log.months())


@bp.get('/book/<date>')
def book_day(date):
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
        abort(404)
    return render_template('book_day.html', date=date, rows=bet_log.day(date), total=bet_log.day_sum(date))


@bp.get('/m')
def mobile():
    """모바일 간단 보기: 상단바·시간 막대·카드/정꺽 그래프·예측기 4종만."""
    return render_template('mobile.html')
