"""연패 복기 서비스: 회차마다 연패 구간(REVIEW_STREAK 이상)을 찾아 모양을 모두 저장하고,
아직 분석 안 된 구간이 있으면 백그라운드에서 AI 에게 원인을 묻는다 (한 번에 하나, 최신 구간 먼저).
AI 가 낸 규칙은 연구와 같은 기준으로 검증 → 통과하면 'AI 연구 규칙' 분석기로 채택."""
import json
import os
import threading
import time
from datetime import date

from config import REVIEW_AI, REVIEW_DAILY_MAX, REVIEW_FILE, REVIEW_SEND, REVIEW_TIMEOUT
from services.prediction import llm_client
from services.review.incidents import build, flow_text, key_stats, nearby_rounds
from services.review.prompt import build_prompt, parse


def _default_ask(prompt):
    return llm_client.ask(prompt, timeout=REVIEW_TIMEOUT)


class ReviewService:
    def __init__(self, judge=lambda raws, cards: [], ask=_default_ask, available=llm_client.available,
                 path=REVIEW_FILE, run_async=True):
        self._judge = judge
        self._ask = ask
        self._available = available
        self._path = path
        self._run_async = run_async
        self._lock = threading.Lock()
        self._busy = None
        self._data = self._load()

    def _load(self):
        try:
            with open(self._path, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {'incidents': {}, 'usage': {'date': None, 'count': 0}}

    def _save(self):
        os.makedirs(os.path.dirname(self._path), exist_ok=True)
        tmp = self._path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(self._data, f, ensure_ascii=False)
        os.replace(tmp, self._path)

    def _used_today(self):
        u = self._data['usage']
        return u['count'] if u.get('date') == date.today().isoformat() else 0

    def status(self):
        ok, why = self._available()
        enabled = bool(ok and REVIEW_AI)
        return {'enabled': enabled, 'reason': '' if enabled else (why or 'REVIEW_AI=0'), 'busy': self._busy,
                'used_today': self._used_today(), 'daily_max': REVIEW_DAILY_MAX}

    def refresh(self, records_asc, cards_asc, on_update=None):
        """연패 구간 저장(모양 포함) → 분석 안 된 최신 구간이 있으면 AI 분석 시작."""
        found = build(records_asc)
        with self._lock:
            store = self._data['incidents']
            changed = False
            for inc in found:
                old = store.get(inc['id']) or {}
                merged = dict(inc, ai=old.get('ai'))
                if merged != old:
                    store[inc['id']] = merged
                    changed = True
            if changed:
                self._save()
            todo = next((store[i['id']] for i in reversed(found)
                          if i['length'] > ((store[i['id']].get('ai') or {}).get('length_at') or 0)), None)
            st = self.status()
            if not todo or not st['enabled'] or self._busy or self._used_today() >= REVIEW_DAILY_MAX:
                return False
            self._busy = todo['id']
            self._data['usage'] = {'date': date.today().isoformat(), 'count': self._used_today() + 1}
            self._save()
        stats = key_stats(records_asc, {x['shape']['key'] for x in todo['rounds'] if x['shape']}, todo['from'])
        near = nearby_rounds(records_asc, todo['from'])
        job = lambda: self._analyze(dict(todo, nearby=near), stats, list(cards_asc), on_update)  # noqa: E731
        if self._run_async:
            threading.Thread(target=job, daemon=True).start()
        else:
            job()
        return True

    def _analyze(self, inc, stats, cards, on_update):
        started = time.time()
        ai = {'at': started, 'length_at': inc['length']}
        try:
            prompt = build_prompt(inc, stats, *flow_text(cards, inc['to']))
            text, ms = self._ask(prompt)
            why, lesson, raws = parse(text)
            ai.update(status='ok', why=why, lesson=lesson, ms=ms, prompt=prompt, answer=(text or '')[:3000],
                      hypotheses=self._judge(raws, cards))
        except Exception as e:      # 실패해도 예측은 계속
            ai.update(status='error', error=f'{type(e).__name__}: {e}'[:300])
        finally:
            ai['took'] = round(time.time() - started, 1)
            with self._lock:
                rec = self._data['incidents'].get(inc['id'])
                if rec is not None:
                    rec['ai'] = ai
                self._busy = None
                self._save()
            if on_update:
                on_update()

    def report(self):
        with self._lock:
            incs = sorted(self._data['incidents'].values(), key=lambda x: x['from'], reverse=True)
            total = len(incs)
            shown = [dict(x, ai=dict(x['ai'], prompt=None) if x.get('ai') else None) for x in incs[:REVIEW_SEND]]
        if shown and shown[0].get('ai'):
            shown[0]['ai']['prompt'] = (self._data['incidents'][shown[0]['id']]['ai'] or {}).get('prompt')
        return {'status': self.status(), 'total': total, 'incidents': shown}
