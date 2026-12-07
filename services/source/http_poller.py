"""result.json 조회. 응답마다 카드와 함께 원본 기록 시각(ETag)·수신 시각·왕복 시간을 넘긴다.
조회 간격은 next_delay()가 정한다. trigger()로 즉시 한 번 더 조회할 수 있다."""
import threading
import time

import requests

from config import (
    POLL_SLOW_SEC,
    RESULT_FETCH_TIMEOUT_SEC,
    RESULT_JSON_PATH,
    SOURCE_BASE_URL,
)
from services.source.etag_time import parse_etag_time
from services.source.parser import parse_result_json

_HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Cache-Control': 'no-cache',
    'Referer': f'{SOURCE_BASE_URL}/',
}


class ResultPoller:
    """on_response(cards, meta), on_health(ok, error). meta = {file_time, recv_time, rtt, etag}."""

    def __init__(self, on_response, on_health, next_delay=None):
        self._on_response = on_response
        self._on_health = on_health
        self._next_delay = next_delay or (lambda: POLL_SLOW_SEC)
        self._wake = threading.Event()
        self._session = requests.Session()
        self._url = SOURCE_BASE_URL + RESULT_JSON_PATH
        self._last_etag = None

    def start(self):
        threading.Thread(target=self._run, name='result-poller', daemon=True).start()

    def trigger(self):
        self._wake.set()

    def _fetch_once(self):
        t0 = time.time()
        resp = self._session.get(
            self._url,
            params={'t': int(t0 * 1000)},
            headers=_HEADERS,
            timeout=RESULT_FETCH_TIMEOUT_SEC,
        )
        t1 = time.time()
        resp.raise_for_status()
        etag = resp.headers.get('ETag')
        if etag and etag == self._last_etag:
            return
        self._last_etag = etag
        cards = parse_result_json(resp.json())
        if not cards:
            raise ValueError('빈 응답')
        meta = {
            'file_time': parse_etag_time(etag, resp.headers.get('Last-Modified')),
            'recv_time': t1,
            'rtt': t1 - t0,
            'etag': etag,
        }
        self._on_response(cards, meta)

    def _run(self):
        fails = 0
        while True:
            try:
                self._fetch_once()
                fails = 0
                self._on_health(ok=True, error=None)
            except Exception as e:
                fails += 1
                self._on_health(ok=False, error=str(e)[:120])
            delay = self._next_delay() if fails == 0 else min(5.0, POLL_SLOW_SEC * (2 ** min(fails, 4)))
            self._wake.wait(delay)
            self._wake.clear()
