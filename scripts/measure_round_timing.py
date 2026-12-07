"""원본 result.json 기록 시각(ETag)으로 카드 결과 간격 측정. 서버와 같은 RoundClock 사용.
실행: python scripts/measure_round_timing.py [초=600] [조회간격=0.1]"""
import json
import os
import statistics
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import RESULT_JSON_PATH, SOURCE_BASE_URL  # noqa: E402
from services.source.etag_time import parse_etag_time  # noqa: E402
from services.timing.round_clock import RoundClock  # noqa: E402

DURATION = float(sys.argv[1]) if len(sys.argv) > 1 else 600
INTERVAL = float(sys.argv[2]) if len(sys.argv) > 2 else 0.1
URL = SOURCE_BASE_URL + RESULT_JSON_PATH

session = requests.Session()
clock = RoundClock(window=1000)
last_etag = None
write_gaps = []
prev_ft = None
end = time.time() + DURATION
while time.time() < end:
    t0 = time.time()
    try:
        r = session.get(URL, params={'t': int(t0 * 1000)}, headers={'User-Agent': 'Mozilla/5.0'}, timeout=2)
        t1 = time.time()
        etag = r.headers.get('ETag')
        if etag != last_etag:
            last_etag = etag
            ft = parse_etag_time(etag, r.headers.get('Last-Modified'))
            if prev_ft and ft:
                write_gaps.append(ft - prev_ft)
            prev_ft = ft
            top = max(int(x['gameID']) for x in r.json())
            if clock.observe(ft, top, t1, t1 - t0):
                e = clock.estimate()
                lo, hi = clock._brackets[-1][1:]
                print(f'{time.strftime("%H:%M:%S")} 회차 {top} 발표구간 폭 {hi - lo:.3f}s | '
                      f'주기 {e["period"]:.4f}s 오차 ±{e["precision"]:.3f}s 표본 {e["samples"]}')
    except Exception as ex:
        print('오류', ex)
    time.sleep(max(0, INTERVAL - (time.time() - t0)))

b = list(clock._brackets)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'last_brackets.json'), 'w') as f:
    json.dump(b, f)
print(f'\n파일 재기록 간격: 평균 {statistics.mean(write_gaps):.3f}s (최소 {min(write_gaps):.3f}, 최대 {max(write_gaps):.3f})')
e = clock.estimate()
if e:
    print(f'최종 결과 주기 {e["period"]:.4f}s, 기준시각 오차 ±{e["precision"]:.3f}s, 표본 {e["samples"]}회차')
    base, period = b[-1][0], e['period']
    t_last = clock._fit()[2]
    resid = [((lo + hi) / 2) - (t_last + period * (g - base)) for g, lo, hi in b]
    print(f'구간 중앙값 대비 잔차: 최대 {max(abs(x) for x in resid):.3f}s')
