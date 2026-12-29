"""실시간 게임 상태 저장소 (메모리). 바뀐 부분만 구독자에게 (event, payload)로 알린다."""
import threading
import time

from config import COMPARE_OFFSET, DEFAULT_ROUND_SEC, FLOW_SEND_MAX, MEMORY_MAX, SEND_RESULTS
from services.analysis.live import (
    live_balance, live_groups, live_heights, live_rotation, live_patterns, live_post_pong, live_run_impact, live_segments, live_shapes,
    live_pictures,
)
from services.graph import attach_matches, flow


class GameState:
    def __init__(self):
        self._lock = threading.Lock()
        self._cards = {}            # gameID → card
        self._results = []          # 최신순 (index 0 = 최신 회차)
        self._latest_at = None      # 최신 회차를 처음 받은 서버 시각
        self._timing = None         # 결과 시계 추정 (round_clock)
        self._status = None         # 원본 소켓 status
        self._totals = None         # 원본 소켓 total 요약
        self._sources = {
            'poller': {'ok': False, 'error': None, 'at': None},
            'socket': {'enabled': False, 'ok': False, 'error': None, 'at': None},
        }
        self._listeners = []

    def subscribe(self, fn):
        self._listeners.append(fn)

    def _notify(self, event, payload):
        for fn in self._listeners:
            try:
                fn(event, payload)
            except Exception as e:
                print(f'[game_state] 구독자 오류 {event}: {e}')

    def merge_results(self, cards):
        """새 카드를 gameID 기준으로 합친다. 바뀐 회차가 있으면 'cards_changed'(저장용)와 'results'(화면용) 알림."""
        with self._lock:
            prev_latest = self._results[0]['gameID'] if self._results else None
            changed = set()
            for c in cards:
                old = self._cards.get(c['gameID'])
                if old is None or old.get('result') != c['result'] or old.get('joker') != c['joker']:
                    self._cards[c['gameID']] = c
                    changed.add(c['gameID'])
            if not changed:
                return
            self._rebuild()
            # 빠졌던 앞 회차가 채워지면 15회차 뒤 카드의 정/꺽도 새로 정해진다
            affected = changed | {g + COMPARE_OFFSET for g in changed}
            changed_cards = sorted((c for c in self._results if c['gameID'] in affected), key=lambda c: c['gameID'])
            if self._results[0]['gameID'] != prev_latest:
                self._latest_at = time.time()
            payload = self._results_payload()
        self._notify('cards_changed', changed_cards)
        self._notify('results', payload)

    def load_history(self, cards):
        """파일에 보관된 기록으로 시작 상태를 채운다 (알림 없음)."""
        with self._lock:
            for c in cards:
                self._cards[c['gameID']] = c
            if self._cards:
                self._rebuild()

    def cards_ascending(self):
        """메모리에 있는 전체 카드 (회차 오름차순, 정/꺽 포함)."""
        with self._lock:
            return list(reversed(self._results))

    def _rebuild(self):
        ordered = sorted(self._cards.values(), key=lambda x: x['gameID'], reverse=True)[:MEMORY_MAX]
        self._cards = {c['gameID']: c for c in ordered}
        self._results = attach_matches([dict(c) for c in ordered])

    def set_status(self, status):
        with self._lock:
            self._status = dict(status, at=time.time())
            payload = self._status
        self._notify('status', payload)

    def set_timing(self, timing):
        if not timing:
            return
        with self._lock:
            self._timing = dict(timing)
            payload = self._timing
        self._notify('timing', payload)

    def get_timing(self):
        with self._lock:
            return self._timing

    def set_totals(self, totals):
        with self._lock:
            self._totals = {'slots': totals, 'at': time.time()}
            payload = self._totals
        self._notify('totals', payload)

    def set_source(self, name, **fields):
        with self._lock:
            src = self._sources[name]
            before = (src.get('ok'), src.get('error'), src.get('enabled'))
            src.update(fields, at=time.time())
            if before == (src.get('ok'), src.get('error'), src.get('enabled')):
                return
            payload = {k: dict(v) for k, v in self._sources.items()}
        self._notify('sources', payload)

    def _results_payload(self):
        latest = self._results[0]['gameID'] if self._results else None
        return {
            'results': [{k: v for k, v in c.items() if k != 'raw'} for c in self._results[:SEND_RESULTS]],
            'flow': flow(self._results, FLOW_SEND_MAX),
            'segments': live_segments(self._results),
            'heights': live_heights(self._results),
            'run_impact': live_run_impact(self._results),
            'patterns': live_patterns(self._results),
            'post_pong': live_post_pong(self._results),
            'shapes': live_shapes(self._results),
            'pictures': live_pictures(self._results),
            'groups': live_groups(self._results),
            'balance': live_balance(self._results),
            'rotation': live_rotation(self._results),
            'history_count': len(self._results),
            'latest_round': latest,
            'next_round': latest + 1 if latest else None,
            'latest_at': self._latest_at,
            'round_sec': DEFAULT_ROUND_SEC,
        }

    def card(self, gid):
        """회차 번호로 카드 한 장 (없으면 None) — 하이로우 연습용."""
        with self._lock:
            for c in self._results:
                if c.get('gameID') == gid:
                    return c
        return None

    def latest_round(self):
        """가장 최근 회차 번호만 (무거운 결과판은 안 만듦) — 모바일 가벼운 확인용."""
        with self._lock:
            return self._results[0]['gameID'] if self._results else None

    def snapshot(self):
        with self._lock:
            return {
                **self._results_payload(),
                'timing': self._timing,
                'status': self._status,
                'totals': self._totals,
                'sources': {k: dict(v) for k, v in self._sources.items()},
                'server_time': time.time(),
            }


state = GameState()
