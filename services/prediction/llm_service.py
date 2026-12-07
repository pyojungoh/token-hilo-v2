"""Cursor AI 지휘: 자리마다 분석기 하나를 앉힌다. 횟수 제한은 없다.
최근 승률이 낮고 지난 배치가 오래됐거나, 3연패가 시작된 판에 다시 묻는다.
- 호출은 백그라운드 스레드에서 하고, 한 번에 하나만. 예측·판정은 기다리지 않는다.
- 색은 서버가 그 분석기들의 표로 정한다. AI 가 색을 직접 고르지 않는다.
- 지난 질문이 맞았는지는 다음 질문에 넣는다. 모델 가중치는 바뀌지 않고, 이 기록이 쌓인다.
- 답이 LLM_TIMEOUT 보다 늦거나 그 사이 카드가 나왔으면 버린다. 그 회차는 최근 승률로 고른 분석기를 유지한다."""
import json
import os
import threading
import time
from collections import deque
from datetime import date

from config import (
    BALANCE_VERIFY_WINDOW, LLM_ENABLED, LLM_LOG_FILE, LLM_LOG_KEEP,
    LLM_LOG_SEND, LLM_TIMEOUT, LLM_USAGE_FILE, SUPERVISOR_ASK,
)
from services.analysis.balance import balance as balance_of
from services.prediction import llm_client
from services.prediction.llm_prompt import build_prompt, parse_seats
from services.storage import llm_log


class LlmService:
    def __init__(self, tracker, ask=llm_client.ask, available=llm_client.available, usage_file=LLM_USAGE_FILE,
                 run_async=True, log_file=LLM_LOG_FILE):
        self._tracker = tracker
        self._ask = ask
        self._available = available
        self._usage_file = usage_file
        self._log_file = log_file
        self._run_async = run_async
        self._lock = threading.Lock()
        self._busy = False
        self._last_error = None
        self._last_ms = None
        self._auth_failed = False
        self._usage = self._load_usage()
        self._log = deque(llm_log.load(log_file, LLM_LOG_KEEP), maxlen=LLM_LOG_KEEP)
        self._current = None

    def _load_usage(self):
        try:
            with open(self._usage_file, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {'date': None, 'count': 0}

    def _used_today(self):
        return self._usage['count'] if self._usage.get('date') == date.today().isoformat() else 0

    def _count_call(self):
        self._usage = {'date': date.today().isoformat(), 'count': self._used_today() + 1}
        os.makedirs(os.path.dirname(self._usage_file), exist_ok=True)
        with open(self._usage_file, 'w', encoding='utf-8') as f:
            json.dump(self._usage, f)

    def status(self):
        ok, why = self._available()
        if ok and self._auth_failed:
            ok, why = False, 'API 키가 거부됨 — 키를 바꾼 뒤 서버 재시작'
        reason = why if not ok else ('LLM_ENABLED=0' if not LLM_ENABLED else '')
        return {'enabled': bool(ok and LLM_ENABLED), 'reason': reason, 'used_today': self._used_today(),
                'daily_max': None, 'streak': SUPERVISOR_ASK, 'busy': self._busy,
                'note': '3연패면 색·정/꺽·15장·모양·연구 자리를 다시 앉힙니다. 최근 30판에 3연패가 반복되면 그 간격을 줄입니다. 그 사이에는 그 배치가 매 판 연주합니다.',
                'last_error': self._last_error, 'last_ms': self._last_ms}

    def seed(self, answers):
        """활동 기록 파일이 없을 때 예측 기록에 남은 답으로 채운다."""
        if self._log:
            return
        for e in answers:
            self._log.append(e)
            llm_log.append(self._log_file, e)

    def entries(self):
        return list(self._log)

    def log(self, limit=LLM_LOG_SEND):
        """최근 호출 (최신 먼저). 진행 중인 호출이 있으면 맨 앞. 질문 전문은 가장 최근 것만."""
        items = list(self._log)[-limit:]
        if self._current:
            items.append(self._current)
        items.reverse()
        return [dict(e, prompt=e.get('prompt') if i == 0 else None) for i, e in enumerate(items)]

    def _lessons(self):
        """지난 자리 배정이 맞았는지와, 그 배치 이후 참여 적중. 최근 것이 위로 온다."""
        rows = [e for e in self._log if e.get('kind') == 'supervise' and e.get('pick')]
        actuals = {}
        if rows and hasattr(self._tracker, 'actuals'):
            actuals = self._tracker.actuals([e['gameID'] for e in rows])
        judged = []
        for e in rows:
            actual = actuals.get(e['gameID'])
            if actual in ('RED', 'BLACK'):
                judged.append((e, e['pick'] == actual))
        if not judged:
            return ''
        span = getattr(self._tracker, 'played_span', None)
        lines = []
        for i, (e, hit) in enumerate(judged):
            nxt = judged[i + 1][0]['gameID'] if i + 1 < len(judged) else 10 ** 18
            hits, n = span(e['gameID'], nxt, 'orchestra') if span else (0, 0)
            seats = e.get('seats') or {}
            seat_txt = ', '.join(f'{k}={v}' for k, v in seats.items()) or ', '.join(e.get('analyzers') or [])
            mark = '맞음' if hit else '틀림'
            color = {'RED': '빨강', 'BLACK': '검정'}.get(e['pick'], e['pick'])
            wrong = ''
            if not hit:
                finder = getattr(self._tracker, 'blame_names', None)
                names = finder(e['gameID'], e['pick']) if finder else None
                if names:
                    wrong = f' 틀린 자리: {", ".join(names)}.'
                elif names == []:
                    wrong = ' 색은 다른 방식이 바꿨다.'
                else:
                    ids = ', '.join(seats.values()) or seat_txt or '이름 없음'
                    wrong = f' 틀린 자리: {ids}.'
            later = f' 이 배치 이후 참여 {hits}/{n}.' if n else ''
            lines.append(f"- {e['gameID']}회 {seat_txt} → {color} {mark}.{wrong}{later} {e.get('reason') or ''}")
        shown = list(reversed(lines))[:8]
        return (f'지금까지 지휘 {len(judged)}번 중 {sum(1 for _, h in judged if h)}번 맞았다. 위쪽이 최근이다. '
                f'맞았던 자리 배정과 이유를 우선하고, 틀린 자리 id 는 반복하지 마라.\n' + '\n'.join(shown))

    def _start(self, gid, prompt, on_update, kind, allowed):
        self._busy = True
        self._current = {'gameID': gid, 'at': time.time(), 'status': 'asking', 'prompt': prompt, 'kind': kind}
        self._count_call()
        job = lambda: self._call(gid, prompt, on_update, allowed, kind)  # noqa: E731
        if self._run_async:
            threading.Thread(target=job, daemon=True).start()
        else:
            job()

    def maybe_request(self, cards_asc, on_update=None):
        """지휘가 자리를 다시 앉혀야 하는 판이면 묻는다. 물었으면 True."""
        if not self.status()['enabled']:
            return False
        with self._lock:
            if self._busy:
                return False
            req = self._tracker.supervisor_inputs()
            if not req:
                return False
            gid, rec, labels, table = req
            if not self._tracker.mark_supervisor_asked(gid):
                return False
            cards = [c for c in cards_asc if c['gameID'] < gid][-BALANCE_VERIFY_WINDOW:]
            brief = balance_of(cards)
            colors_desc = [c.get('color') for c in reversed(cards)]
            prompt = build_prompt(rec, colors_desc, labels, table, self._lessons(),
                                  (brief or {}).get('why') or '')
            self._start(gid, prompt, on_update, 'supervise', set(labels))
        return True

    def _finish(self, status, **info):
        entry = dict(self._current, status=status, **info)
        self._current = None
        self._log.append(entry)
        try:
            llm_log.append(self._log_file, entry)
        except OSError as e:
            print(f'[llm] 기록 저장 실패: {e}')

    def _call(self, gid, prompt, on_update, allowed, kind):
        started = time.time()
        try:
            text, ms = self._ask(prompt)
            self._last_ms = ms
            answer = (text or '')[:1000]
            if time.time() - started > LLM_TIMEOUT:
                self._last_error = f'{gid}회차: {round(time.time() - started)}초 걸려 버림'
                self._finish('timeout', ms=ms, answer=answer)
                return
            seats, reason = parse_seats(text, allowed)
            names = list(seats.values())
            applied = self._tracker.set_supervisor(
                gid, {'analyzers': names, 'seats': seats, 'reason': reason, 'ms': ms, 'at': time.time()})
            pick = applied['pick'] if applied else None
            saved = {'pick': pick, 'reason': reason, 'ms': ms, 'answer': answer, 'analyzers': names, 'seats': seats}
            if applied is False:
                self._last_error = f'{gid}회차: 답이 오기 전에 결과가 나옴'
                self._finish('late', **saved)
            else:
                self._last_error = None if names else f'{gid}회차: 분석기 이름을 못 읽음'
                self._finish('ok' if names else 'parse_fail', **saved)
        except Exception as e:     # 인증·네트워크 오류 등. 예측은 계속 진행
            self._last_error = f'{type(e).__name__}: {e}'[:200]
            if 'api key' in str(e).lower():
                self._auth_failed = True
            self._finish('error', error=self._last_error, ms=round((time.time() - started) * 1000))
        finally:
            self._busy = False
            if on_update:
                on_update()
