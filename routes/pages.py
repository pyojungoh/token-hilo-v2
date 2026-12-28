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


@bp.get('/log')
def bet_log_page():
    """배팅 기록 전체. 시·분·초까지 빠짐없이 보여 준다."""
    rows = bet_log.all_rows()
    return render_template('log.html', rows=rows, count=len(rows))


@bp.get('/practice')
def practice_page():
    """[사용자 요청 2026-12-28] 연습 모드 전용 페이지 (돈 안 걸고 설정별 가상 채굴 비교)."""
    return render_template('practice.html')


@bp.get('/m')
def mobile():
    """모바일 간단 보기: 상단바·시간 막대·카드/정꺽 그래프·예측기 4종만."""
    return render_template('mobile.html')


@bp.get('/console')
def console_page():
    """[사용자 요청 2026-12-22] 채굴기 콘솔 모양 모바일 화면: 간단 조작 + 지금 상황만. 상세 설정은 /m."""
    return render_template('console.html')
