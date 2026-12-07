"""게임 화면 이벤트(카드 오픈, 배팅 시작, 배팅 마감) 시각 = 결과 기록 시각 - 선행 시간(lead).
- 카드 오픈: 기본은 새 카드가 실제로 들어온 시각(round_clock의 arrival_lag 중앙값) → lead = -arrival_lag.
- 배팅 시작: 기본은 카드 오픈 BET_START_AFTER_CARD_OPEN_SEC초 후.
- 배팅 마감: 기본은 카드 오픈 BET_CLOSE_BEFORE_CARD_OPEN_SEC초 전.
사용자가 게임 화면에서 그 순간 버튼을 누르면 그 표본 중앙값이 기본값을 대신한다.
한 주기의 어느 순간이든 가장 가까운 결과 시각에 붙인다."""
import statistics
import threading
from collections import deque

from config import BET_CLOSE_BEFORE_CARD_OPEN_SEC, BET_START_AFTER_CARD_OPEN_SEC, EVENT_CALIBRATION_SAMPLES

EVENTS = ('card_open', 'bet_start', 'bet_close')


def _default_lead(event, timing):
    card_open = -(timing or {}).get('arrival_lag', 0.0)
    if event == 'card_open':
        return card_open, 'auto'
    if event == 'bet_start':
        return card_open - BET_START_AFTER_CARD_OPEN_SEC, 'default'
    return card_open + BET_CLOSE_BEFORE_CARD_OPEN_SEC, 'default'


class EventCalibration:
    def __init__(self):
        self._lock = threading.Lock()
        self._samples = {name: deque(maxlen=EVENT_CALIBRATION_SAMPLES) for name in EVENTS}

    def add_click(self, event, click_at, timing):
        """click_at: 서버 시계 기준 클릭 시각. 가장 가까운 결과 기록 시각과의 차이를 표본으로 쓴다."""
        if event not in self._samples or not timing or not timing.get('period'):
            return None
        period = timing['period']
        k = round((click_at - timing['last_result_at']) / period)
        sample = timing['last_result_at'] + k * period - click_at
        half = period / 2
        if not -half < sample <= half:
            return None
        with self._lock:
            self._samples[event].append(sample)
        return sample

    def reset(self, event=None):
        with self._lock:
            for name, q in self._samples.items():
                if event in (None, name):
                    q.clear()

    def info(self, timing=None):
        out = {}
        with self._lock:
            for name, q in self._samples.items():
                n = len(q)
                if n:
                    lead, source = statistics.median(q), 'manual'
                else:
                    lead, source = _default_lead(name, timing)
                out[name] = {
                    'lead': round(lead, 3),
                    'source': source,
                    'samples': n,
                    'spread': round(max(q) - min(q), 3) if n >= 2 else None,
                }
        return out


def with_events(timing, calibration):
    """timing에 이벤트별 직전/다음 시각을 덧붙인다."""
    if not timing:
        return timing
    out = dict(timing)
    events = calibration.info(timing)
    for name, info in events.items():
        out[f'last_{name}_at'] = timing['last_result_at'] - info['lead']
        out[f'next_{name}_at'] = timing['next_result_at'] - info['lead']
    out['events'] = events
    return out


calibration = EventCalibration()
