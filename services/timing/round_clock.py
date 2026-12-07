"""카드 결과 발표 시각 추정.
원본은 result.json을 약 1초마다 다시 쓰므로, 새 회차는 '직전 기록 시각 < 발표 시각 <= 첫 포함 기록 시각' 구간으로만 관측된다.
여러 회차 구간을 '발표시각 = 기준 + 주기 × 회차'에 맞춰 주기와 기준을 좁힌다. 시각은 원본 시계 → 서버 시계로 변환해 내보낸다."""
from collections import deque

from config import DEFAULT_ROUND_SEC, ROUND_CLOCK_WINDOW

PERIOD_SCAN_STEPS = 150          # 최소제곱 주기 ± 150단계
PERIOD_SCAN_STEP_SEC = 0.0002    # → ±0.03초 범위를 0.0002초 간격으로


def _least_squares(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    if sxx == 0:
        return None, None
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx
    return slope, my - slope * mx


class RoundClock:
    def __init__(self, window=ROUND_CLOCK_WINDOW):
        self._last_write = None                 # (원본 기록 시각, 최신 회차)
        self._brackets = deque(maxlen=window)   # (회차, 하한, 상한) 원본 시계
        self._offsets = deque(maxlen=300)       # 서버시계 - 원본시계 후보
        self._arrivals = deque(maxlen=window)   # (회차, 새 카드를 처음 받은 서버 시각)

    def observe(self, file_time, top_round, recv_time, rtt):
        """result.json 응답 1건 반영. 새 회차가 구간으로 잡히면 True."""
        if file_time is None or top_round is None:
            return False
        self._offsets.append(recv_time - rtt / 2 - file_time)
        prev = self._last_write
        if prev and file_time < prev[0]:
            return False
        self._last_write = (file_time, top_round)
        if not prev or top_round <= prev[1]:
            return False
        self._arrivals.append((top_round, recv_time))
        if top_round == prev[1] + 1 and file_time - prev[0] < 3:
            self._brackets.append((top_round, prev[0], file_time))
            return True
        return False

    def _offset(self):
        return min(self._offsets) if self._offsets else 0.0

    @staticmethod
    def _window(b, xs, period):
        """주기 고정 시 모든 구간(lo < 기준 + 주기·x <= hi)을 만족하는 기준시각 범위."""
        low = max(lo - period * x for x, (_, lo, _) in zip(xs, b))
        high = min(hi - period * x for x, (_, _, hi) in zip(xs, b))
        return low, high

    def _fit(self):
        """(주기, 기준회차, 기준시각, 오차반폭) — 원본 시계 기준."""
        b = list(self._brackets)
        base = b[-1][0]
        if len(b) < 3:
            g, lo, hi = b[-1]
            return DEFAULT_ROUND_SEC, base, (lo + hi) / 2, (hi - lo) / 2
        xs = [g - base for g, _, _ in b]
        mids = [(lo + hi) / 2 for _, lo, hi in b]
        ls_period, _ = _least_squares(xs, mids)
        if not ls_period or ls_period <= 0:
            g, lo, hi = b[-1]
            return DEFAULT_ROUND_SEC, base, (lo + hi) / 2, (hi - lo) / 2
        # 최소제곱 주기 주변을 훑어 모든 구간과 가장 넓게(또는 가장 적게 어긋나게) 맞는 주기를 고른다
        best = None
        for i in range(-PERIOD_SCAN_STEPS, PERIOD_SCAN_STEPS + 1):
            period = ls_period + i * PERIOD_SCAN_STEP_SEC
            low, high = self._window(b, xs, period)
            if best is None or high - low > best[1] - best[0]:
                best = (low, high, period)
        low, high, period = best
        return period, base, (low + high) / 2, abs(high - low) / 2

    def estimate(self):
        if not self._brackets:
            return None
        period, base_round, base_time, precision = self._fit()
        off = self._offset()
        last_round = self._last_write[1]
        last_at = base_time + period * (last_round - base_round) + off
        # 새 카드가 실제로 들어온 시각 - 추정 결과 시각 (카드 오픈 = 카드 수신 시각 기준)
        lags = sorted(recv - (base_time + period * (g - base_round) + off) for g, recv in self._arrivals)
        arrival_lag = lags[len(lags) // 2] if lags else 0.0
        return {
            'period': round(period, 4),
            'last_round': last_round,
            'last_result_at': last_at,
            'next_result_at': last_at + period,
            'precision': round(precision, 3),
            'samples': len(self._brackets),
            'clock_offset': round(off, 3),
            'arrival_lag': round(arrival_lag, 3),
        }
