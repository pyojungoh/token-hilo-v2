"""예측 서비스 연결: 회차가 바뀔 때마다 판정·다음 예측을 하고 브라우저에 'prediction' 이벤트로 보낸다.
오케스트라는 한 판에 명령 하나만 낸다. 자리재배치면 지휘에게 자리를 묻고, 연구면 약한 자리 이유를 붙여 연구 세션을 연다."""
import time

from config import PREDICT_HISTORY_MAX, PREDICT_HISTORY_SEND
from core.realtime import socketio
from services.orchestra.jobs import from_context
from services.prediction.llm_report import report
from services.prediction.llm_service import LlmService
from services.prediction.tracker import PredictionTracker
from services.research.service import ResearchService
from services.review.service import ReviewService

tracker = PredictionTracker()
llm = LlmService(tracker)
research = ResearchService(rates_text=tracker.rates_text)
review = ReviewService(judge=research.judge)
_state = None


def _llm_report():
    recent, everything = llm.log(), llm.entries()
    return report(recent, everything, tracker.actuals({e['gameID'] for e in recent + everything}))


def _job(n_cards):
    return from_context(tracker.command_context(), research.pending_retired(), research.ready(n_cards),
                        research.status().get('busy'), research.brief())


def payload():
    n_cards = len(_state.cards_ascending()) if _state else 0
    return dict(tracker.payload(), llm_status=llm.status(), llm_log=_llm_report(), research=research.report(),
                review=review.report(), job=_job(n_cards), server_time=time.time())


def history(before=None, limit=None, live_only=False):
    limit = min(max(1, limit or PREDICT_HISTORY_SEND), PREDICT_HISTORY_MAX)
    return tracker.history(before, limit, live_only)


def _emit():
    socketio.emit('prediction', payload())


def research_now():
    """화면 버튼: 간격과 상관없이 지금 연구 세션 시작. → 시작 여부와 상태."""
    started = research.maybe_run(_state.cards_ascending(), on_update=_emit, force=True) if _state else False
    _emit()
    return {'started': started, 'status': research.status()}


def _run(state):
    cards = state.cards_ascending()
    try:
        tracker.sync(cards)
        research.refresh_live(cards)
    except Exception as e:
        print(f'[prediction] 예측 처리 오류: {e}')
        return
    _emit()
    job = _job(len(cards))
    if job['name'] == '자리재배치':
        llm.maybe_request(cards, on_update=_emit)
    else:
        brief = job['why'] if job['name'] == '연구' else ''
        research.maybe_run(cards, on_update=_emit, brief=brief)
    review.refresh(tracker.review_records(), cards, on_update=_emit)


def attach(state):
    global _state
    _state = state
    tracker.load()
    llm.seed(tracker.llm_answers())
    started = time.time()
    tracker.sync(state.cards_ascending())
    review.refresh(tracker.review_records(), state.cards_ascending(), on_update=_emit)
    print(f'[prediction] 준비 완료 ({time.time() - started:.1f}초)')
    status = llm.status()
    print(f"[prediction] Cursor AI: {'켜짐' if status['enabled'] else '꺼짐 (' + status['reason'] + ')'}")

    def on_change(event, _payload):
        if event == 'cards_changed':
            _run(state)

    state.subscribe(on_change)
