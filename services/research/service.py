"""AI 연구 세션: RESEARCH_EVERY_MIN 분마다 (또는 화면 버튼으로) 백그라운드에서
1) 저장된 카드로 회차별 특징을 만들고 학습/검증 구간으로 나눔
2) 학습 구간 요약 + 지난 연구 기록을 AI 에게 보내 세어 볼 조건을 받고, 학습 구간에서만 세어 돌려준 뒤 최종 규칙을 받음
3) 각 규칙을 학습·검증 구간에서 채점 → 통과하면 채택 (채택 회차 이후부터 'AI 연구 규칙' 분석기로 투표)
매 회차 채택 규칙의 실전 성적을 갱신하고, 기준 아래로 떨어지면 퇴출한다."""
import json
import os
import threading
import time
from collections import deque
from datetime import date

from config import (
    RESEARCH_DAILY_MAX, RESEARCH_DATA_MAX, RESEARCH_ENABLED, RESEARCH_EVERY_MIN, RESEARCH_FEATURE_CARDS,
    RESEARCH_JOURNAL_SEND, RESEARCH_LIVE_CHECK_N, RESEARCH_LIVE_MIN_RATE, RESEARCH_LOG_FILE, RESEARCH_MAX_PROBES,
    RESEARCH_MAX_RULES, RESEARCH_MIN_CARDS, RESEARCH_SHADOW_MIN_RATE, RESEARCH_SHADOW_N, RESEARCH_TIMEOUT,
    RESEARCH_USAGE_FILE,
)
from services.prediction import llm_client
from services.research.backtest import evaluate, probe, score, split
from services.research.data_summary import summarize
from services.research.features import rows as build_rows
from services.research.plain import latest as plain_latest
from services.research.prompt import build_final_prompt, build_probe_prompt, parse, parse_plain, parse_probes
from services.research.registry import registry as default_registry
from services.research.rules import describe, normalize
from services.storage import llm_log as jsonl


def _default_ask(prompt):
    return llm_client.ask(prompt, timeout=RESEARCH_TIMEOUT)


class ResearchService:
    def __init__(self, registry=default_registry, ask=_default_ask, available=llm_client.available,
                 rates_text=lambda: '-', log_file=RESEARCH_LOG_FILE, usage_file=RESEARCH_USAGE_FILE, run_async=True):
        self._registry = registry
        self._ask = ask
        self._available = available
        self._rates_text = rates_text
        self._log_file = log_file
        self._usage_file = usage_file
        self._run_async = run_async
        self._lock = threading.Lock()
        self._busy = False
        self._error = None
        self._sessions = deque(jsonl.load(log_file, 50), maxlen=50)
        self._usage = self._load_usage()
        self._just_retired = {}
        self._brief = ''
        self._urgent = False

    def _load_usage(self):
        try:
            with open(self._usage_file, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {'date': None, 'count': 0}

    def _used_today(self):
        return self._usage['count'] if self._usage.get('date') == date.today().isoformat() else 0

    def _count(self):
        self._usage = {'date': date.today().isoformat(), 'count': self._used_today() + 1}
        os.makedirs(os.path.dirname(self._usage_file), exist_ok=True)
        with open(self._usage_file, 'w', encoding='utf-8') as f:
            json.dump(self._usage, f)

    def _last_at(self):
        return self._sessions[-1]['at'] if self._sessions else None

    def status(self):
        ok, why = self._available()
        last = self._last_at()
        return {'enabled': bool(ok and RESEARCH_ENABLED), 'reason': why if not ok else ('' if RESEARCH_ENABLED else 'RESEARCH_ENABLED=0'),
                'busy': self._busy, 'last_at': last, 'next_at': (last or 0) + RESEARCH_EVERY_MIN * 60,
                'every_min': RESEARCH_EVERY_MIN, 'used_today': self._used_today(), 'daily_max': RESEARCH_DAILY_MAX,
                'error': self._error}

    def refresh_live(self, cards_asc):
        """그림자 성적 → 승격/퇴출, 승격 뒤 실전 성적 → 퇴출."""
        active = self._registry.active()
        if not active or not cards_asc:
            return {}
        first = min(r['adopted_gid'] for r in active)
        gids = [c['gameID'] for c in cards_asc]
        idx = next((i for i, g in enumerate(gids) if g > first), len(gids))
        rows = build_rows(cards_asc[max(0, idx - RESEARCH_FEATURE_CARDS):])
        latest = cards_asc[-1]['gameID']
        live, retire, promote = {}, {}, {}
        for r in active:
            status = r.get('status') or 'shadow'
            if status == 'shadow':
                s = score(r, [x for x in rows if x['gameID'] > r['adopted_gid']])
                live[r['id']] = s
                if s['n'] >= RESEARCH_SHADOW_N:
                    if s['rate'] is not None and s['rate'] >= RESEARCH_SHADOW_MIN_RATE:
                        promote[r['id']] = {'live': s, 'promoted_gid': latest}
                    else:
                        retire[r['id']] = '그림자 60판 55% 미달'
                continue
            start = r.get('promoted_gid') or r['adopted_gid']
            s = score(r, [x for x in rows if x['gameID'] > start])
            live[r['id']] = s
            if s['n'] >= RESEARCH_LIVE_CHECK_N and (s['rate'] or 0) < RESEARCH_LIVE_MIN_RATE:
                retire[r['id']] = (
                    f"실전 {s['hits']}/{s['n']} ({s['rate']:.0%}) — 기준 {RESEARCH_LIVE_MIN_RATE:.0%} 미달"
                )
        self._registry.update_live(live, retire, promote)
        if retire:
            self._just_retired = retire
        return retire

    def pending_retired(self):
        """아직 연구로 넘기지 않은 퇴출. 세션이 시작되면 비운다."""
        return dict(self._just_retired)

    def brief(self):
        """진행 중인 연구에 넘긴 오케스트라 지시."""
        return self._brief or ''

    def ready(self, n_cards):
        """간격·하루 한도·카드 수가 맞아 연구 세션을 열 수 있는지."""
        st = self.status()
        cap = st.get('daily_max')
        return bool(st['enabled'] and not self._busy and (cap is None or self._used_today() < cap)
                    and n_cards >= RESEARCH_MIN_CARDS and time.time() >= (st.get('next_at') or 0))

    def maybe_run(self, cards_asc, on_update=None, force=False, brief='', urgent=False):
        """조건이 맞으면 연구 세션을 시작. 시작했으면 True.
        urgent=True 이면 30분 간격·하루 횟수를 무시한다 (4연패 긴급 연구)."""
        st = self.status()
        if not st['enabled']:
            return False
        with self._lock:
            if self._busy or len(cards_asc) < RESEARCH_MIN_CARDS:
                return False
            if not urgent and self._used_today() >= RESEARCH_DAILY_MAX:
                return False
            if not force and not urgent and time.time() < st['next_at']:
                return False
            self._busy = True
            self._brief = brief or ''
            self._urgent = bool(urgent)
            self._just_retired = {}
            if not urgent:
                self._count()
        cards = list(cards_asc[-RESEARCH_DATA_MAX:])
        brief_used = self._brief
        urgent_used = self._urgent
        job = lambda: self._session(cards, on_update, brief_used, urgent_used)  # noqa: E731
        if self._run_async:
            threading.Thread(target=job, daemon=True).start()
        else:
            job()
        return True

    def _tested(self, rule):
        """지금 켜져 있는 규칙만 막는다. 예전에 탈락했거나 실전에서 빠진 규칙은 구간이 바뀌면 다시 채택할 수 있다."""
        return any(r['when'] == rule['when'] and r['predict'] == rule['predict'] for r in self._registry.active())

    def judge(self, raws, cards_asc, prefix='v'):
        """다른 곳(연패 복기)에서 AI 가 낸 규칙도 같은 기준(학습·검증 구간 채점)으로 판정하고, 통과하면 채택."""
        cards = list(cards_asc[-RESEARCH_DATA_MAX:])
        rows = build_rows(cards)
        started = time.time()
        n_hyp = max(RESEARCH_MAX_PROBES + RESEARCH_MAX_RULES, len(raws))
        return [self._judge(raw, i, rows, started, cards[-1]['gameID'], prefix, n_hyp=n_hyp)
                for i, raw in enumerate(raws)]

    def _judge(self, raw, i, rows, started, latest_gid, prefix='r', n_hyp=None):
        try:
            rule = normalize(raw)
        except ValueError as e:
            return {'raw': raw, 'error': str(e)}
        hyp_n = n_hyp if n_hyp is not None else (RESEARCH_MAX_PROBES + RESEARCH_MAX_RULES)
        res = evaluate(rule, rows, n_hyp=hyp_n)
        hyp = {'rule': rule, 'desc': describe(rule), 'result': res, 'adopted': False}
        if self._tested(rule):
            res.update(passed=False, verdict='이미 켜져 있는 규칙 — 같은 조건을 또 넣지 않음')
        elif res['passed']:
            self._registry.adopt(dict(
                rule,
                id=f'{prefix}{int(started)}_{i}',
                adopted_gid=latest_gid,
                adopted_at=time.time(),
                status='shadow',
                train=res['train'],
                test=res['test'],
                test_a=res.get('test_a'),
                test_b=res.get('test_b'),
                p=res['p'],
                p_adj=res.get('p_adj'),
                n_hyp=res.get('n_hyp'),
                live={'n': 0, 'hits': 0, 'rate': None},
            ))
            hyp['adopted'] = True
        return hyp

    def _past_for_seats(self, gid):
        """자리 검증용 직전 기록 (투표·실제). 순환 import 피하려고 저장소에서만 읽는다."""
        from services.storage.prediction_log import load as load_preds

        try:
            records = load_preds() or {}
        except OSError:
            return []
        done = sorted(
            (r for r in records.values()
             if r.get('actual') in ('RED', 'BLACK') and (r.get('gameID') or 0) < gid),
            key=lambda r: r['gameID'],
        )
        out = []
        for r in done[-400:]:
            votes = r.get('votes') or []
            if isinstance(votes, dict):
                vote_map = {k: v for k, v in votes.items() if v in ('RED', 'BLACK')}
            else:
                vote_map = {v['name']: v.get('color') for v in votes
                            if isinstance(v, dict) and v.get('color') in ('RED', 'BLACK')}
            out.append({'votes': vote_map, 'actual': r['actual'],
                        'hit': r.get('hit'), 'skip': bool(r.get('skip'))})
        return out

    def _apply_urgent_seats(self, raw_seats, strategy, gid, entry, cards=None):
        """연패 연구가 낸 자리를 지금 흐름 숫자·최근 성적으로 걸러 낸 뒤 앉힌다."""
        from services.prediction.llm_prompt import parse_seats
        from services.prediction.orchestra import save_roster
        from services.prediction.streak_research_brief import allowed_analyzers
        from services.research.flow_snapshot import filter_seats, snapshot

        text = json.dumps({'seats': raw_seats or {}, 'reason': strategy or ''}, ensure_ascii=False)
        seats, reason = parse_seats(text, allowed_analyzers())
        entry['seats_raw'] = seats
        entry['seat_reason'] = reason
        snap = snapshot(cards or [])
        entry['flow_snap'] = {k: snap[k] for k in (
            'look', 'line_n', 'pong_n', 'avg_line', 'chunk_lines', 'cur_run', 'mood', 'gap_avg', 'open_label'
        ) if k in snap}
        past = self._past_for_seats(gid)
        kept, notes = filter_seats(seats, past, snap)
        entry['seats'] = kept
        entry['seat_filter'] = notes
        if not kept:
            entry['roster_saved'] = False
            entry['seat_skip'] = '지금 그림·성적에 맞는 자리 없음'
            return
        why = reason or strategy or '연패 연구 자리 교체'
        if notes:
            why = f"{why} · " + '; '.join(notes[:5])
        roster = {'seats': kept, 'reason': why[:400], 'gameID': gid}
        try:
            save_roster(roster)
            entry['roster_saved'] = True
        except OSError as e:
            entry['roster_saved'] = False
            print(f'[research] 연패 자리 저장 실패: {e}')

    def _session(self, cards, on_update, brief='', urgent=False):
        started = time.time()
        entry = {'at': started, 'latest_gid': cards[-1]['gameID'], 'urgent': bool(urgent)}
        try:
            rows = build_rows(cards)
            train, test_a, test_b = split(rows)
            test_n = len(test_a) + len(test_b)
            entry.update(train_n=len(train), test_n=test_n,
                         test_from=test_a[0]['gameID'] if test_a else (test_b[0]['gameID'] if test_b else None),
                         test_to=(test_b[-1]['gameID'] if test_b else (test_a[-1]['gameID'] if test_a else None)))
            ctx = (summarize(train), list(self._sessions)[-RESEARCH_JOURNAL_SEND:], self._registry.active(),
                   self._rates_text())
            prompt1 = build_probe_prompt(*ctx, brief)
            text1, ms1 = self._ask(prompt1)
            entry.update(probe_prompt=prompt1, probe_answer=(text1 or '')[:3000])
            thinking, raw_probes = parse_probes(text1)
            probes = [probe(raw, train) for raw in raw_probes]
            entry.update(thinking=thinking, probes=probes)
            prompt2 = build_final_prompt(*ctx, probes, brief, urgent=urgent)
            text2, ms2 = self._ask(prompt2)
            entry.update(prompt=prompt2, answer=(text2 or '')[:3000], ms=(ms1 or 0) + (ms2 or 0))
            observation, next_idea, raws, strategy, raw_seats = parse(text2)
            n_hyp = max(RESEARCH_MAX_PROBES + RESEARCH_MAX_RULES, len(probes) + len(raws))
            entry['n_hyp'] = n_hyp
            entry.update(status='ok', observation=observation, next_idea=next_idea, plain=parse_plain(text2),
                         strategy=strategy,
                         hypotheses=[self._judge(raw, i, rows, started, cards[-1]['gameID'], n_hyp=n_hyp)
                                     for i, raw in enumerate(raws)])
            if urgent:
                self._apply_urgent_seats(raw_seats, strategy, cards[-1]['gameID'], entry, cards=cards)
            self._error = None
        except Exception as e:      # 호출·해석 실패해도 예측은 계속
            self._error = f'{type(e).__name__}: {e}'[:300]
            entry.update(status='error', error=self._error)
        finally:
            entry['took'] = round(time.time() - started, 1)
            self._sessions.append(entry)
            try:
                jsonl.append(self._log_file, entry)
            except OSError as e:
                print(f'[research] 기록 저장 실패: {e}')
            self._busy = False
            if urgent:
                try:
                    from services.prediction.streak_gate import on_research_done
                    on_research_done()
                except Exception as e:
                    print(f'[research] 연패 문 갱신 실패: {e}')
            if on_update:
                on_update()

    def report(self, cards=None):
        sessions = list(self._sessions)[-RESEARCH_JOURNAL_SEND:][::-1]
        with_desc = lambda rs: [dict(r, desc=describe(r)) for r in rs]  # noqa: E731
        latest = plain_latest(list(self._sessions), self._registry.active(), cards=cards)
        return {
            'status': self.status(),
            'active': with_desc(self._registry.active()),
            'retired': with_desc(self._registry.retired(5)),
            'sessions': [dict(s, **({} if i == 0 else {'prompt': None, 'answer': None, 'probe_prompt': None,
                                                         'probe_answer': None}))
                         for i, s in enumerate(sessions)],
            'total_sessions': len(self._sessions),
            'latest': latest,
        }
