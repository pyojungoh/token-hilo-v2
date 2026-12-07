"""원본 수집기 조립: result.json 조회(항상) + 결과 시계 + 원본 소켓(주소가 있을 때).
소켓 'result' 이벤트가 오면 조회를 즉시 한 번 더 돌려 카드 반영을 앞당긴다."""
import threading

from config import UPSTREAM_SOCKET_SERVICE, UPSTREAM_SOCKET_URL
from services.source.http_poller import ResultPoller
from services.source.parser import normalize_status, summarize_totals
from services.source.upstream_socket import UpstreamSocket
from services.timing.event_offsets import calibration, with_events
from services.timing.poll_schedule import make_next_delay
from services.timing.round_clock import RoundClock

_started = False
_start_lock = threading.Lock()
_logged_events = set()


def _log_first(name, data):
    if name in _logged_events:
        return
    _logged_events.add(name)
    print(f'[upstream] 첫 {name} 이벤트: {str(data)[:300]}')


def start(state):
    global _started
    with _start_lock:
        if _started:
            return
        _started = True

    clock = RoundClock()

    def on_response(cards, meta):
        top = max(c['gameID'] for c in cards)
        if clock.observe(meta['file_time'], top, meta['recv_time'], meta['rtt']):
            state.set_timing(with_events(clock.estimate(), calibration))
        state.merge_results(cards)

    poller = ResultPoller(
        on_response=on_response,
        on_health=lambda ok, error: state.set_source('poller', ok=ok, error=error),
        next_delay=make_next_delay(state.get_timing),
    )
    poller.start()

    if not UPSTREAM_SOCKET_URL:
        print('[collector] UPSTREAM_SOCKET_URL 없음 → result.json 조회만 사용')
        return

    def on_event(name, data):
        _log_first(name, data)
        if name == 'status':
            st = normalize_status(data)
            if st:
                state.set_status(st)
        elif name == 'total':
            state.set_totals(summarize_totals(data))
        elif name == 'result':
            poller.trigger()

    state.set_source('socket', enabled=True)
    UpstreamSocket(
        UPSTREAM_SOCKET_URL,
        UPSTREAM_SOCKET_SERVICE,
        on_event=on_event,
        on_health=lambda ok, error: state.set_source('socket', ok=ok, error=error),
    ).start()
    print(f'[collector] 원본 소켓 연결 시작: {UPSTREAM_SOCKET_URL}')
