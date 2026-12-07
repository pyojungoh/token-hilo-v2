"""다음 결과 예상 시각 주변에서만 빠르게 조회하도록 간격을 정한다."""
import time

from config import POLL_FAST_AFTER_SEC, POLL_FAST_BEFORE_SEC, POLL_FAST_SEC, POLL_SLOW_SEC


def make_next_delay(get_timing):
    def next_delay():
        t = get_timing()
        if not t or t.get('samples', 0) < 3:
            return POLL_FAST_SEC
        now = time.time()
        due = t['next_result_at']
        while now > due + POLL_FAST_AFTER_SEC:   # 결과를 놓쳐도 다음 주기로 넘어간다
            due += t['period']
        if due - POLL_FAST_BEFORE_SEC <= now:
            return POLL_FAST_SEC
        return min(POLL_SLOW_SEC, max(POLL_FAST_SEC, due - POLL_FAST_BEFORE_SEC - now))
    return next_delay
