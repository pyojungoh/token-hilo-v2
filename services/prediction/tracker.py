"""예측 기록 관리: 다음 회차 예측 만들기 → 카드가 들어오면 판정.
- 예측은 대상 회차 직전까지의 카드·판정 기록만 쓴다 (미래 정보 없음).
- 메인 픽 = 방식 자동 전환(switcher)으로 고른 방식의 픽. 종합 픽·다수결 등 후보 방식의 픽도 모두 남긴다.
- 서버가 꺼져 있어 실시간 예측이 없던 회차는 같은 방식으로 재현해 채운다 (sim=True).
- 분석기·종합 방식이 나중에 추가되면 기존 회차에도 그 값을 채운다 (메인 픽은 그대로).
- 조커가 나온 회차는 패로 친다."""
import bisect
import threading
import time

from config import (
    BALANCE_GROW_HISTORY, COMPARE_OFFSET, CYCLE_NEED, DEFAULT_ROUND_SEC, ENS_LOOKBACK, ENS_MIN_N, PREDICT_WINDOW,
    PREDICT_MIN_HISTORY, ORCHESTRA_BURST_GAP, ORCHESTRA_GAP, ORCHESTRA_WATCH, PREDICT_BACKFILL, PREDICT_HISTORY_SEND,
    JOKER_FAR, PONG_SHORT_WINDOW, PONG_WATCH_MIN, RECENT_HISTORY, PICTURE_WINDOW, REVIEW_INTERVENE, REVIEW_STREAK, SHAPE_WINDOW,
    SIMILAR_HISTORY,
    SUPERVISOR_ASK, SUPERVISOR_STREAK,
)
from services.analysis.day_rhythm import read_rhythm
from services.analysis.similar_change import judge as similar_judge
from services.analysis.flows import color_flow
from services.analysis.flow_watch import decide as flow_decide, watch as flow_watch
from services.analysis.exact_picture import read as read_exact
from services.analysis.flow_exit import read as read_flow_exit
from services.analysis.line_hold import read as read_line_hold
from services.analysis.line_wave import read as read_wave
from services.analysis.wide_flow import read as read_wide_flow
from services.analysis.color_line import read as read_color_line
from services.analysis.joker_risk import read as read_joker_risk
from services.analysis.picture_notes import read as read_picture_note
from services.analysis.regime import sense as sense_regime
from services.prediction.analyzers import ANALYZERS, LABELS, Context, run_all
from services.prediction.confidence import calibrate
from services.prediction.ensemble import analyzer_rates, combine
from services.prediction.final_vote import decide as final_vote_decide
from services.prediction.grade_calib import pong20_ratio
from services.prediction.pong_watch import read as read_pong_watch
from services.prediction.flow_watch_sim import read as read_flow_watch
from services.prediction.dyn_cut import read as read_dyn_cut
from services.prediction.copy_section import read as read_copy_section
from services.prediction.height_seq import read as read_height_seq
from services.prediction.shape_read import read as read_shape
from services.prediction.history import build_rows, page
from services.prediction.main_confidence import grade as main_grade
from services.prediction import grade_calib
from services.prediction.ml_model import predict as ml_predict
from services.prediction.situation import state_of
from services.prediction.skip import decide as decide_skip, gap_of
from services.prediction.summary import build_lite, build_payload
from services.prediction.supervisor import choose as supervise, recent_table
from services.prediction.switcher import candidates, choose
from services.prediction.vote import decide
from services.prediction.orchestra import (
    load_roster, loss_bursts, play as orchestra_play, played_rate, save_roster, should_ask, weak_roster,
)
from services.prediction.recency import judge as recency_judge, stamp_ultra
from services.prediction.ride import ride_pick
from services.prediction import streak_gate
from services.prediction.balance_grow import decide as balance_grow
from services.prediction.balance_opp_line import decide as balance_opp_line
from services.prediction.pong_short_surge import decide as pong_short_surge
from services.prediction.streak_hot import decide as streak_hot
from services.prediction.tail_rule import judge as tail_judge
from services.review.memory import decide as flow_memory, lose_streak, streak_response, win_gap_cycles
from services.review.shape import direction, shape_of
from services.storage import prediction_log

NAMES = [name for name, _, _ in ANALYZERS]
CALC_VERSION = 10   # 메인 픽을 덮어쓰기 사슬 → 가중 투표로 바꿈


def _actual(card):
    return card['color'] if card.get('color') in ('RED', 'BLACK') else 'JOKER'


def _propose(out, name, pick, why=''):
    if pick in ('RED', 'BLACK'):
        out.append({'name': name, 'pick': pick, 'why': why or ''})


def _past_entry(rec):
    return {'state': rec.get('state'), 'actual': rec['actual'],
            'votes': {v['name']: v['color'] for v in rec['votes'] if v['color']},
            'methods': rec.get('candidates') or {}, 'final_method': (rec.get('final') or {}).get('method'),
            'adaptive_prob': (rec.get('adaptive') or {}).get('prob'), 'skip': bool(rec.get('skip')),
            'conf_signals': (rec.get('confidence') or {}).get('signals'),
            'conf_score': (rec.get('confidence') or {}).get('score'),
            'pick_method': rec.get('method'),
            'tally': rec.get('tally'),
            'grade': rec.get('grade'),
            'pong20': rec.get('pong20'),
            'lose_streak': rec.get('lose_streak'),
            'proposals': [{'name': p.get('name'), 'pick': p.get('pick')}
                          for p in (rec.get('proposals') or [])
                          if p.get('name') and p.get('pick') in ('RED', 'BLACK')],
            'last_color': rec.get('last_color'), 'hit': rec.get('hit'),
            'shape_key': (rec.get('shape') or {}).get('key'),
            'method_gap': gap_of((rec.get('final') or {}).get('scores')),
            'sim': bool(rec.get('sim')),
            'act_dir': direction(rec['actual'], rec.get('last_color'))}


class _Past:
    """판정 끝난(레드/블랙) 회차를 회차 순으로 보관. before(target) = 대상 회차 이전만."""

    def __init__(self, records):
        done = sorted((r for r in records if r.get('actual') in ('RED', 'BLACK')), key=lambda r: r['gameID'])
        self.gids = [r['gameID'] for r in done]
        self.items = [_past_entry(r) for r in done]

    def add(self, rec):
        if rec.get('actual') not in ('RED', 'BLACK'):
            return
        i = bisect.bisect_left(self.gids, rec['gameID'])
        if i < len(self.gids) and self.gids[i] == rec['gameID']:
            self.items[i] = _past_entry(rec)
            return
        self.gids.insert(i, rec['gameID'])
        self.items.insert(i, _past_entry(rec))

    def before(self, target):
        i = bisect.bisect_left(self.gids, target)
        return self.items[max(0, i - ENS_LOOKBACK):i]

    def before_all(self, target):
        """쉼 묶음 성적은 창을 자르지 않고 대상 회차 이전 전체를 본다."""
        i = bisect.bisect_left(self.gids, target)
        return self.items[:i]


class PredictionTracker:
    def __init__(self, store=prediction_log):
        self._lock = threading.Lock()
        self._store = store
        self._records = {}
        self._latest = None
        self._past = _Past([])
        self._roster = None
        self._complete = set()  # calc==CALC_VERSION 이고 분석기 빠진 것 없는 회차
        self._last_fill_more = False

    def fill_more(self):
        """직전 sync 의 _fill_missing 이 더 남았으면 True."""
        return bool(self._last_fill_more)

    def load(self):
        with self._lock:
            self._records = self._store.load()
            self._past = _Past(self._records.values())
            self._roster = load_roster()
            self._complete = {
                g for g, r in self._records.items()
                if r.get('calc') == CALC_VERSION and not (set(NAMES) - {v['name'] for v in r.get('votes') or []})
            }
            self._last_fill_more = False

    @staticmethod
    def _context(target, cards_asc, gids, by_gid):
        i = bisect.bisect_left(gids, target)
        return Context(target, cards_asc[max(0, i - PREDICT_WINDOW):i], by_gid.get(target - COMPARE_OFFSET),
                       cards_asc[max(0, i - SHAPE_WINDOW):i], all_cards=cards_asc)

    def _decisions(self, rec, ctx):
        """다수결(당시 투표한 분석기만)과 종합 픽을 계산해 rec 에 넣는다."""
        past = self._past.before(rec['gameID'])
        rec['state'] = rec.get('state') or state_of(ctx.color_flow)
        rec['pong20'] = pong20_ratio(ctx.color_flow, 20)
        rec['pong_watch'] = read_pong_watch(ctx.color_flow)   # 시험용 기록. 메인 픽에는 안 쓴다
        rec['flow_watch_sim'] = read_flow_watch(ctx.color_flow)   # 지문 대비 감시(시험용). 메인 픽에는 안 쓴다
        rec['dyn_cut'] = read_dyn_cut(ctx.color_flow)   # 최근 30열 동적 꺾기 기준(시험용)
        rec['copy_section'] = read_copy_section(ctx.color_flow)   # 복사구간 감시(시험용). 메인 픽에는 안 쓴다
        rec['height_seq'] = read_height_seq(ctx.color_flow)   # 줄높이배열 감시(시험용). 메인 픽에는 안 쓴다
        rec['shape_read'] = read_shape(ctx.history_flows()[0])   # 현재 모양 읽기+과거 기억 (예측 아님, 표시용)
        rates = analyzer_rates(past, rec['state'], NAMES)
        on_time = [v for v in rec['votes'] if not v.get('late')]
        majority, tally, tiebreak = decide(on_time, {n: r['p_global'] for n, r in rates.items()}, ctx.last_color)
        rec['majority'] = majority
        rec.setdefault('tally', tally)
        rec.setdefault('tiebreak', tiebreak)
        a = combine(rec['votes'], rec['state'], past, majority, rates)
        rec['adaptive'] = dict(a, **calibrate(a['prob'], past, a['fallback']))
        voted = [v['name'] for v in rec['votes'] if v['color'] and rates[v['name']]['n_global'] >= ENS_MIN_N]
        best = max(voted, key=lambda n: rates[n]['p_global']) if voted else None
        rec['best_single'] = best
        best_pick = next((v['color'] for v in rec['votes'] if v['name'] == best), None)
        rec['last_color'] = ctx.last_color
        rec['ml'] = ml_predict({v['name']: v['color'] for v in rec['votes'] if v['color']}, rec['state'],
                               ctx.last_color, past, NAMES)
        rec['candidates'] = candidates(rec['adaptive']['pick'], majority, best_pick, ctx.last_color,
                                       (rec['ml'] or {}).get('pick'), (rec.get('llm') or {}).get('pick'))
        rec['final'] = choose(rec['candidates'], past)
        rec['shape'] = shape_of(ctx.history_cards)
        rec['tail'] = tail_judge(ctx.history_cards)
        streak = lose_streak(past)
        rec['lose_streak'] = streak
        rec['intervene'] = (flow_memory(rec['shape'], ctx.last_color, past, streak)
                            if rec['shape'] and ctx.last_color and streak >= REVIEW_STREAK else None)
        if rec.get('actual') is not None and rec.get('pick'):
            main = rec['pick']
        else:
            main = rec['intervene']['pick'] if rec['intervene'] and REVIEW_INTERVENE else rec['final']['pick']
        method0 = (rec.get('final') or {}).get('method') or 'switch'
        rec['confidence'] = main_grade(main, method0, rec.get('last_color'), past)
        rec['skip_info'] = decide_skip(
            rec['votes'], rec['adaptive'], rec['confidence'], self._past.before_all(rec['gameID']),
            (rec.get('final') or {}).get('scores'))
        rec['skip_info'], rec['skip'] = streak_gate.force_skip(rec['skip_info'])
        rec['calc'] = CALC_VERSION

    def _fill_missing(self, cards_asc, gids, by_gid, limit=None):
        """새 분석기 투표나 바뀐 계산 방식이 반영 안 된 기존 회차를 다시 계산.
        이미 결과가 나온 회차의 메인 픽은 그대로 두고, 결과 전인 회차만 메인 픽을 새로 정한다.
        분석기가 빠지지 않았는데 calc 만 오래된 회차는, 최근 PREDICT_BACKFILL 밖이면
        재계산 없이 calc 표시만 올리고 건너뛴다.
        limit 이 있으면 무거운 재계산을 그 개수만큼만 하고 (changed, more) 를 돌려준다."""
        first = gids[0] + PREDICT_MIN_HISTORY
        recent_from = gids[-1] - PREDICT_BACKFILL
        changed = []
        heavy = 0
        more = False
        for g in sorted(self._records):
            if g in self._complete:
                continue
            rec = self._records[g]
            missing = set(NAMES) - {v['name'] for v in (rec.get('votes') or [])}
            if not missing and rec.get('calc') == CALC_VERSION:
                self._complete.add(g)
                continue
            if g < first or g > gids[-1] + 1:
                continue
            # [2026-12-25] 새 분석기가 붙었을 때 옛 회차(최근 PREDICT_BACKFILL 밖)까지 전부 다시 계산하면
            # 기록 2만 개를 한 번에 돌리느라 실시간 픽이 멈춘다(전환 그림 추가 때 14분). 옛 회차는 빈 투표만 붙인다.
            if missing and g < recent_from:
                rec['votes'] = (rec.get('votes') or []) + [
                    {'name': n, 'label': LABELS.get(n, n), 'color': None, 'why': '늦게 붙은 분석기 · 옛 회차는 계산 안 함', 'late': True}
                    for n in sorted(missing)]
                missing = set()
                if rec.get('calc') == CALC_VERSION:
                    self._complete.add(g)
                    continue
            # 투표는 있는데 calc 만 구버전이면, 오래된 회차는 표시만 맞춘다.
            if not missing and rec.get('calc') != CALC_VERSION and g < recent_from:
                rec['calc'] = CALC_VERSION
                self._complete.add(g)
                continue
            if limit is not None and heavy >= limit:
                more = True
                break
            ctx = self._context(g, cards_asc, gids, by_gid)
            if missing:
                rec['votes'] = rec['votes'] + [dict(v, late=True) for v in run_all(ctx, missing)]
            kept_skip = (rec.get('skip'), rec.get('skip_info')) if rec.get('actual') is not None else None
            self._decisions(rec, ctx)
            if kept_skip is not None:
                rec['skip'], rec['skip_info'] = kept_skip
            rec.setdefault('method', 'majority')
            if rec.get('actual') is None:
                self._attach_recency(rec, cards_asc, gids)
                self._attach_regime(rec, cards_asc, gids)
                self._attach_rhythm(rec, cards_asc, gids)
                self._attach_similar(rec, cards_asc, gids)
                self._attach_flow(rec, cards_asc, gids)
                self._attach_wide_flow(rec, cards_asc, gids)
                self._attach_color_line(rec, cards_asc, gids)
                self._attach_joker_risk(rec, cards_asc, gids)
                self._attach_wave(rec, cards_asc, gids)
                self._attach_exact(rec, cards_asc, gids)
                self._attach_flow_exit(rec, cards_asc, gids)
                self._attach_line_hold(rec, cards_asc, gids)
                self._attach_balance_grow(rec, cards_asc, gids)
                self._use_final(rec)
            else:
                rec['grade'] = (rec.get('confidence') or {}).get('grade') or rec.get('grade')
            if not (set(NAMES) - {v['name'] for v in rec['votes']}) and rec.get('calc') == CALC_VERSION:
                self._complete.add(g)
            self._past.add(rec)
            changed.append(rec)
            heavy += 1
        return changed, more

    def _make(self, target, cards_asc, gids, by_gid, sim):
        ctx = self._context(target, cards_asc, gids, by_gid)
        rec = {'gameID': target, 'votes': run_all(ctx), 'actual': None, 'hit': None, 'sim': sim, 'at': time.time()}
        self._decisions(rec, ctx)
        self._attach_recency(rec, cards_asc, gids)
        self._attach_regime(rec, cards_asc, gids)
        self._attach_rhythm(rec, cards_asc, gids)
        self._attach_similar(rec, cards_asc, gids)
        self._attach_flow(rec, cards_asc, gids)
        self._attach_wide_flow(rec, cards_asc, gids)
        self._attach_color_line(rec, cards_asc, gids)
        self._attach_joker_risk(rec, cards_asc, gids)
        self._attach_wave(rec, cards_asc, gids)
        self._attach_exact(rec, cards_asc, gids)
        self._attach_flow_exit(rec, cards_asc, gids)
        self._attach_line_hold(rec, cards_asc, gids)
        self._attach_balance_grow(rec, cards_asc, gids)
        self._use_final(rec)
        return rec

    def _attach_recency(self, rec, cards_asc, gids):
        """대상 회차 직전 카드만. 어제·오늘 시각은 마지막 카드에서 회차 간격으로 되돌린다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - RECENT_HISTORY):i]
        now = time.time()
        if window and gids:
            now -= max(0, gids[-1] - window[-1]['gameID']) * DEFAULT_ROUND_SEC
        rec['recency'] = recency_judge(window, now)

    def _attach_regime(self, rec, cards_asc, gids):
        """직전 PICTURE_WINDOW 장의 색 줄로 그림·규칙·연속줄을 감지한다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - PICTURE_WINDOW):i]
        rec['regime'] = sense_regime(color_flow(window))

    def _attach_rhythm(self, rec, cards_asc, gids):
        """직전 카드의 낮게·장줄 리듬. 오늘은 과거보다 먼저 본다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - RECENT_HISTORY):i]
        now = time.time()
        if window and gids:
            now -= max(0, gids[-1] - window[-1]['gameID']) * DEFAULT_ROUND_SEC
        rec['rhythm'] = read_rhythm(window, now)

    def _attach_similar(self, rec, cards_asc, gids):
        """왼쪽 1칸일 때 비슷한 15장으로 올릴지 멈출지. 직전 카드만 본다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - SIMILAR_HISTORY):i]
        now = time.time()
        if window and gids:
            now -= max(0, gids[-1] - window[-1]['gameID']) * DEFAULT_ROUND_SEC
        rec['similar'] = similar_judge(window, now)

    def _attach_flow(self, rec, cards_asc, gids):
        """직전 15장으로 줄 흐름을 고른다. 픽을 쓸지는 _use_final 에서 정한다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - 40):i]
        rec['flow_watch'] = flow_watch(window)

    def _attach_wide_flow(self, rec, cards_asc, gids):
        """15장을 먼저 보고 30장까지 넓힌다. 긴 줄에서 짧은 줄·퐁당으로 바뀌면 지금 색."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - 40):i]
        rec['wide_flow'] = read_wide_flow(window)

    def _attach_color_line(self, rec, cards_asc, gids):
        """색 줄·정/꺽 줄을 15→30→50으로 기록. 픽을 덮는 것은 _use_final 에서."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - 60):i]
        rec['color_line'] = read_color_line(window)

    def _attach_joker_risk(self, rec, cards_asc, gids):
        """조커 위험 표시. 최근 패턴에 더 무게. 자동 쉼은 하지 않는다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - JOKER_FAR):i]
        rec['joker_risk'] = read_joker_risk(window)

    def _attach_wave(self, rec, cards_asc, gids):
        """길게·짧게 반복과 최근 끊김. 끊김 길이는 최근 50판 줄로 잡고 최근일수록 무겁다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - RECENT_HISTORY):i]
        now = time.time()
        if window and gids:
            now -= max(0, gids[-1] - window[-1]['gameID']) * DEFAULT_ROUND_SEC
        rec['wave'] = read_wave(window, now)

    def _attach_exact(self, rec, cards_asc, gids):
        """길이까지 같은 그림. 3과 4는 묶지 않고, 오늘은 어제보다 무겁다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - RECENT_HISTORY):i]
        now = time.time()
        if window and gids:
            now -= max(0, gids[-1] - window[-1]['gameID']) * DEFAULT_ROUND_SEC
        rec['exact'] = read_exact(window, now)
        # 내가 저장한 그림 메모 (오늘·최근을 보고 직접 고른 쪽)
        note_window = cards_asc[max(0, i - max(RECENT_HISTORY, 900)):i]
        rec['picture_note'] = read_picture_note(note_window, now)

    def _attach_flow_exit(self, rec, cards_asc, gids):
        """퐁당이 방금 긴 줄로 바뀐 진행 중 줄. 픽을 덮는 것은 _use_final 마지막이다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - RECENT_HISTORY):i]
        rec['flow_exit'] = read_flow_exit(window)

    def _attach_line_hold(self, rec, cards_asc, gids):
        """줄이 이어지는 날의 진행 중 줄. 픽을 덮는 것은 _use_final 마지막이다."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - RECENT_HISTORY):i]
        rec['line_hold'] = read_line_hold(window)

    def _attach_balance_grow(self, rec, cards_asc, gids):
        """늘어나는 색·반대색 줄 버릇·짧은 퐁당 갑자기 김. 픽은 _use_final 에서."""
        i = bisect.bisect_left(gids, rec['gameID'])
        window = cards_asc[max(0, i - BALANCE_GROW_HISTORY):i]
        colors = [None if c.get('joker') else c.get('color') for c in window]
        rec['balance_grow'] = balance_grow(colors)
        rec['balance_opp_line'] = balance_opp_line(colors)
        surge_window = cards_asc[max(0, i - PONG_SHORT_WINDOW):i]
        rec['pong_short_surge'] = pong_short_surge(surge_window)

    def _use_final(self, rec):
        """메인 픽 = 소스별 제안의 가중 투표. 덮어쓰기 사슬은 쓰지 않는다."""
        proposals = []
        past = self._past.before(rec['gameID'])
        fin = rec.get('final') or {}
        fallback = fin.get('pick')
        _propose(proposals, 'switch', fallback, fin.get('reason') or '')

        iv = rec.get('intervene') if REVIEW_INTERVENE else None
        if not rec.get('sim'):
            ai = rec.get('supervisor_ai') or {}
            sup = supervise(rec, past, NAMES, ai.get('analyzers'))
            if sup and ai.get('reason') and ai.get('analyzers'):
                sup['reason'] = f"{sup['reason']} — {ai['reason']}"
            rec['supervisor'] = sup
            if sup and sup.get('changed'):
                _propose(proposals, 'supervise', sup.get('pick'), (sup.get('reason') or ''))
        orch = orchestra_play(rec.get('votes') or [], past,
                              None if rec.get('sim') else self._roster, LABELS)
        rec['orchestra'] = orch
        if orch and orch.get('pick') in ('RED', 'BLACK'):
            _propose(proposals, 'orchestra', orch['pick'], orch.get('why') or '')
        if iv and iv.get('pick') in ('RED', 'BLACK'):
            _propose(proposals, 'intervene', iv['pick'], iv.get('reason') or '')

        recent = rec.get('recency') or {}
        if recent.get('pick') in ('RED', 'BLACK'):
            _propose(proposals, 'recent', recent['pick'], recent.get('why') or '')

        reg_pick, regime_method = self._apply_regime(rec, fallback, 'switch')
        if regime_method in ('picture', 'run'):
            _propose(proposals, regime_method, reg_pick, (rec.get('regime') or {}).get('why') or '')

        ridden = ride_pick(rec.get('shape'), rec.get('last_color'), fallback if fallback in ('RED', 'BLACK') else 'RED')
        if ridden:
            rec['ride'] = ridden
            _propose(proposals, 'ride', ridden.get('pick'), ridden.get('reason') or '')

        rhythm_pick, rhythm_method = self._apply_rhythm(rec, fallback, 'switch')
        if rhythm_method == 'rhythm':
            _propose(proposals, 'rhythm', rhythm_pick, (rec.get('rhythm') or {}).get('why') or '')

        research_color = next((v.get('color') for v in rec.get('votes') or []
                                if v.get('name') == 'ai_research' and v.get('color') in ('RED', 'BLACK')), None)
        resp = streak_response(rec.get('lose_streak') or 0, research_color, iv)
        if resp:
            rec['streak_response'] = resp
            _propose(proposals, resp.get('method') or 'research', resp.get('pick'), resp.get('reason') or '')

        similar = rec.get('similar') or {}
        _propose(proposals, 'similar', similar.get('pick'), similar.get('why') or '')

        flow = flow_decide(rec.get('flow_watch'), rec.get('votes'), LABELS)
        rec['flow_watch'] = flow
        if flow.get('use'):
            _propose(proposals, 'flow', flow.get('pick'), flow.get('why') or '')

        wave = rec.get('wave') or {}
        _propose(proposals, 'wave', wave.get('pick'), wave.get('why') or '')

        exact = rec.get('exact') or {}
        _propose(proposals, 'exact', exact.get('pick'), exact.get('why') or '')

        note = rec.get('picture_note') or {}
        _propose(proposals, 'picture_note', note.get('pick'), note.get('why') or '')

        shift = rec.get('flow_exit') or {}
        _propose(proposals, 'flow_exit', shift.get('pick'), shift.get('why') or '')

        tail = rec.get('tail') or {}
        _propose(proposals, 'tail', tail.get('pick'), tail.get('reason') or '')

        hot = streak_hot(rec.get('lose_streak') or 0, rec.get('votes') or [], past, LABELS)
        rec['streak_hot'] = hot
        if hot:
            _propose(proposals, 'streak_hot', hot.get('pick'), hot.get('why') or '')

        grow = rec.get('balance_grow') or {}
        _propose(proposals, 'balance_grow', grow.get('pick'), grow.get('why') or '')
        opp = rec.get('balance_opp_line') or {}
        _propose(proposals, 'balance_opp_line', opp.get('pick'), opp.get('why') or '')
        surge = rec.get('pong_short_surge') or {}
        _propose(proposals, 'pong_short_surge', surge.get('pick'), surge.get('why') or '')
        hold = rec.get('line_hold') or {}
        _propose(proposals, 'line_hold', hold.get('pick'), hold.get('why') or '')
        wide = rec.get('wide_flow') or {}
        _propose(proposals, 'wide_flow', wide.get('pick'), wide.get('why') or '')
        lines = rec.get('color_line') or {}
        _propose(proposals, 'color_line', lines.get('pick'), lines.get('why') or '')

        # 퐁당 구간이면 꺾기(직전 반대)를 제안. final_vote 가 최근 성적만큼만 가중한다(약 51%).
        last = rec.get('last_color')
        if rec.get('state') == 'pong' and last in ('RED', 'BLACK'):
            _propose(proposals, 'pong_flip', 'BLACK' if last == 'RED' else 'RED', '퐁당 → 꺾기')
        # 긴 퐁당(번갈이 6+)만 꺾기 — 짧은 퐁당은 빼고 긴 것만 골라 거는 변형(어제 54.5% 쪽).
        pw = rec.get('pong_watch') or {}
        _propose(proposals, 'pong_long', pw.get('pick'), '긴 퐁당 → 꺾기')
        # 지문 대비 감시 픽도 제안. 같은 상황 과거 쏠림이 유지되는 만큼만 가중된다.
        fsim = rec.get('flow_watch_sim') or {}
        _propose(proposals, 'flow_sim', fsim.get('pick'), '지문 대비')
        # 최근 30열 동적 꺾기 기준 제안. 흐름에 맞춰 기준이 바뀐다.
        dc = rec.get('dyn_cut') or {}
        _propose(proposals, 'dyn_cut', dc.get('pick'), '최근30열 동적기준')

        # 긴 퐁당 구간에서는 '따라가기(직전 색과 같은)' 제안을 뺀다.
        # 긴 퐁당은 꺾기가 54.6%, 따라가기가 45.4% 라 따라가기 소스가 연패를 만든다.
        pw_alt = (rec.get('pong_watch') or {}).get('alt') or 0
        if pw_alt >= PONG_WATCH_MIN and last in ('RED', 'BLACK'):
            kept = [p for p in proposals if p.get('pick') != last or p.get('name') in ('pong_flip', 'pong_long')]
            if any(p.get('pick') != last for p in kept):   # 꺾기 제안이 하나라도 남을 때만
                proposals = kept

        rec['proposals'] = proposals
        voted = final_vote_decide(proposals, past, fallback)
        pick, method = voted.get('pick'), voted.get('method') or 'switch'
        rec['final_vote'] = {
            'weights': voted.get('weights') or {},
            'score': voted.get('score'),
            'used': voted.get('used') or [],
        }

        # ultra: exact·recency(day) 가 최종 method 일 때만
        ultra = False
        if method == 'exact' and exact.get('ultra') and exact.get('pick') == pick:
            ultra = True
        elif method in ('recent', 'day') and recent.get('ultra') and recent.get('pick') == pick:
            ultra = True
            if method == 'recent':
                _, method, ultra = stamp_ultra(pick, method, recent)
        rec['ultra'] = bool(ultra)

        rec.update(pick=pick, method=method)
        c = main_grade(pick, method, rec.get('last_color'), past)
        g = grade_calib.grade(rec, past)
        rec['confidence'] = dict(c, grade=g['grade'])
        rec['grade'] = g['grade']
        rec['prob'] = g['rate']
        rec['grade_info'] = g
        rec['skip_info'] = decide_skip(
            rec['votes'], rec['adaptive'], rec['confidence'], self._past.before_all(rec['gameID']),
            (rec.get('final') or {}).get('scores'))
        rec['skip_info'], rec['skip'] = streak_gate.force_skip(rec['skip_info'])

    def _apply_regime(self, rec, pick, method):
        """4연패 흐름 기억은 그대로 둔다. 그림 색이 있으면 그 색, 연속줄이면 색 줄 분석기 색."""
        if method == 'intervene':
            return pick, method
        regime = rec.get('regime') or {}
        if regime.get('name') in ('그림', '규칙') and regime.get('color') in ('RED', 'BLACK'):
            return regime['color'], 'picture'
        if regime.get('name') == '연속줄':
            vote = next((v.get('color') for v in rec.get('votes') or []
                         if v.get('name') == 'color_run' and v.get('color') in ('RED', 'BLACK')), None)
            if vote:
                return vote, 'run'
        return pick, method

    def _apply_rhythm(self, rec, pick, method):
        """4연패 흐름 기억은 그대로 둔다. 낮게 뒤 장줄, 장줄 뒤 낮게가 보이면 그 색."""
        if method == 'intervene':
            return pick, method
        color = (rec.get('rhythm') or {}).get('color')
        if color in ('RED', 'BLACK'):
            return color, 'rhythm'
        return pick, method

    def _resolve(self, rec, card):
        rec['actual'] = _actual(card)
        if rec['pick'] is None:
            rec['hit'] = None
        elif rec['actual'] == 'JOKER':
            rec['hit'] = False  # 조커 = 패
        else:
            rec['hit'] = rec['pick'] == rec['actual']
        self._past.add(rec)
        streak_gate.on_resolved(rec.get('hit'), rec.get('skip'))

    def sync(self, cards_asc, fill_limit=None):
        """빠진 값 채우기 → 판정 대기 중인 예측 판정 → 예측 없는 최근 회차 재현 → 다음 회차 예측.
        fill_limit 이 있으면 _fill_missing 무거운 재계산만 그 개수만큼 한다."""
        if not cards_asc:
            self._last_fill_more = False
            return 0
        gids = [c['gameID'] for c in cards_asc]
        by_gid = {c['gameID']: c for c in cards_asc}
        import time as _t
        _tm = self.timing = {}; _t0 = _t.perf_counter()
        with self._lock:
            # 연패 연구가 자리를 바꾸면 파일을 다시 읽어 지휘에 바로 쓴다.
            self._roster = load_roster() or self._roster
            _tm['roster'] = round(_t.perf_counter() - _t0, 3); _t0 = _t.perf_counter()
            if len(gids) > PREDICT_MIN_HISTORY:
                filled, more = self._fill_missing(cards_asc, gids, by_gid, limit=fill_limit)
                self._last_fill_more = more
            else:
                filled, self._last_fill_more = [], False
            _tm['fill'] = round(_t.perf_counter() - _t0, 3); _t0 = _t.perf_counter()
            changed = list(filled)
            for g, rec in self._records.items():
                if rec.get('actual') is None and g in by_gid:
                    self._resolve(rec, by_gid[g])
                    changed.append(rec)
            _tm['resolve'] = round(_t.perf_counter() - _t0, 3); _t0 = _t.perf_counter()
            for i in range(max(PREDICT_MIN_HISTORY, len(gids) - PREDICT_BACKFILL), len(gids)):
                g = gids[i]
                if g not in self._records:
                    rec = self._make(g, cards_asc, gids, by_gid, sim=True)
                    self._records[g] = rec
                    self._resolve(rec, by_gid[g])
                    changed.append(rec)
            nxt = gids[-1] + 1
            self._latest = gids[-1]
            if nxt not in self._records and len(gids) >= PREDICT_MIN_HISTORY:
                rec = self._make(nxt, cards_asc, gids, by_gid, sim=False)
                self._records[nxt] = rec
                changed.append(rec)
            pending = self._records.get(nxt)
            if pending and pending.get('actual') is None and len(gids) >= PREDICT_MIN_HISTORY:
                before = (pending.get('pick'), pending.get('method'), pending.get('grade'),
                          (pending.get('recency') or {}).get('why'), pending.get('skip'),
                          (pending.get('regime') or {}).get('why'),
                          (pending.get('rhythm') or {}).get('why'),
                          (pending.get('similar') or {}).get('why'),
                          (pending.get('flow_watch') or {}).get('why'),
                          (pending.get('wide_flow') or {}).get('why'),
                          (pending.get('color_line') or {}).get('why'),
                          (pending.get('joker_risk') or {}).get('why'),
                          (pending.get('wave') or {}).get('why'),
                          (pending.get('exact') or {}).get('why'),
                          (pending.get('picture_note') or {}).get('why'),
                          (pending.get('flow_exit') or {}).get('why'),
                          (pending.get('line_hold') or {}).get('why'),
                          (pending.get('balance_grow') or {}).get('why'),
                          (pending.get('balance_opp_line') or {}).get('why'),
                          (pending.get('pong_short_surge') or {}).get('why'))
                # 디스크에서 불러온 다음 픽에는 adaptive 등이 없을 수 있다. 다시 채운 뒤 덮는다.
                ctx = self._context(nxt, cards_asc, gids, by_gid)
                if not pending.get('votes'):
                    pending['votes'] = run_all(ctx)
                self._decisions(pending, ctx)
                self._attach_recency(pending, cards_asc, gids)
                self._attach_regime(pending, cards_asc, gids)
                self._attach_rhythm(pending, cards_asc, gids)
                self._attach_similar(pending, cards_asc, gids)
                self._attach_flow(pending, cards_asc, gids)
                self._attach_wide_flow(pending, cards_asc, gids)
                self._attach_color_line(pending, cards_asc, gids)
                self._attach_joker_risk(pending, cards_asc, gids)
                self._attach_wave(pending, cards_asc, gids)
                self._attach_exact(pending, cards_asc, gids)
                self._attach_flow_exit(pending, cards_asc, gids)
                self._attach_line_hold(pending, cards_asc, gids)
                self._attach_balance_grow(pending, cards_asc, gids)
                self._use_final(pending)
                after = (pending.get('pick'), pending.get('method'), pending.get('grade'),
                         (pending.get('recency') or {}).get('why'), pending.get('skip'),
                         (pending.get('regime') or {}).get('why'),
                         (pending.get('rhythm') or {}).get('why'),
                         (pending.get('similar') or {}).get('why'),
                         (pending.get('flow_watch') or {}).get('why'),
                         (pending.get('wide_flow') or {}).get('why'),
                         (pending.get('color_line') or {}).get('why'),
                         (pending.get('joker_risk') or {}).get('why'),
                         (pending.get('wave') or {}).get('why'),
                         (pending.get('exact') or {}).get('why'),
                         (pending.get('picture_note') or {}).get('why'),
                         (pending.get('flow_exit') or {}).get('why'),
                         (pending.get('line_hold') or {}).get('why'),
                         (pending.get('balance_grow') or {}).get('why'),
                         (pending.get('balance_opp_line') or {}).get('why'),
                         (pending.get('pong_short_surge') or {}).get('why'))
                if after != before and pending not in changed:
                    changed.append(pending)
            _tm['predict'] = round(_t.perf_counter() - _t0, 3); _t0 = _t.perf_counter()
        self._store.save(changed)
        _tm['save'] = round(_t.perf_counter() - _t0, 3); _tm['n_changed'] = len(changed)
        return len(changed)

    def command_context(self):
        """이번 판 명령에 필요한 값. 다음 회차가 없으면 연주 쪽 기본값."""
        with self._lock:
            if self._latest is None:
                return {'skip': False, 'rate': None, 'since': 0, 'streak': 0, 'weak': []}
            gid = self._latest + 1
            rec = self._records.get(gid) or {}
            past = self._past.before(gid)
            roster = self._roster or {}
            return {
                'skip': bool(rec.get('skip')),
                'rate': played_rate(past, ORCHESTRA_WATCH),
                'since': gid - (roster.get('gameID') or 0),
                'streak': rec.get('lose_streak') or 0,
                'streak_asked': self._asked_this_streak(gid, rec.get('lose_streak') or 0),
                'bursts': loss_bursts(past),
                'cycles': win_gap_cycles(past),
                'regime': rec.get('regime') or {'name': '보통'},
                'weak': weak_roster(past, roster),
            }

    def _asked_this_streak(self, gid, streak):
        """이번 연패(마지막 참여 적중 이후)에 이미 자리 질문을 했는지. 락을 잡은 쪽에서 부른다."""
        if streak < SUPERVISOR_ASK:
            return False
        since_win = []
        for g in sorted(self._records):
            if g >= gid:
                break
            rec = self._records[g]
            if rec.get('hit') is True and not rec.get('skip'):
                since_win = []
            else:
                since_win.append(rec)
        return any(r.get('supervisor_asked') for r in since_win)

    def _asked_recently(self, gid, n):
        """최근 참여 n판 안에 자리 질문을 했는지. 락을 잡은 쪽에서 부른다."""
        played = []
        for g in sorted(self._records):
            if g >= gid:
                break
            rec = self._records[g]
            if rec.get('hit') in (True, False) and not rec.get('skip'):
                played.append(rec)
        return any(r.get('supervisor_asked') for r in played[-n:])

    def played_span(self, after_gid, before_gid, method=None):
        """after 초과, before 미만인 참여 판의 (적중 수, 판 수). 쉼은 빼다.
        method 를 주면 그 방식으로 친 판만 센다."""
        with self._lock:
            hits = n = 0
            for gid, rec in self._records.items():
                if not (after_gid < gid < before_gid):
                    continue
                if method and rec.get('method') != method:
                    continue
                if rec.get('hit') in (True, False) and not rec.get('skip'):
                    n += 1
                    hits += int(bool(rec['hit']))
            return hits, n

    def blame_names(self, gid, pick):
        """그 회차에서 그 색을 낸 자리 이름. 지휘 색이 아니면 빈 목록."""
        with self._lock:
            rec = self._records.get(gid) or {}
            if rec.get('method') != 'orchestra':
                return []
            seats = (rec.get('orchestra') or {}).get('seats') or []
            return [s['name'] for s in seats if s.get('color') == pick and s.get('name')]

    def supervisor_inputs(self):
        """지휘가 자리를 다시 앉힐 판. 최근 승률이 낮고 배치가 오래됐거나, 3연패가 시작된 판.
        → (회차, 레코드, 라벨, 최근 성적표)."""
        with self._lock:
            if self._latest is None:
                return None
            gid = self._latest + 1
            rec = self._records.get(gid)
            if not rec or rec.get('actual') is not None or rec.get('supervisor_asked') or rec.get('sim'):
                return None
            past = self._past.before(gid)
            since = gid - ((self._roster or {}).get('gameID') or 0)
            streak = rec.get('lose_streak') or 0
            bursts = loss_bursts(past)
            cycles = win_gap_cycles(past)
            seek = cycles >= CYCLE_NEED and not self._asked_recently(gid, ORCHESTRA_BURST_GAP)
            if not seek and not should_ask(played_rate(past, ORCHESTRA_WATCH), since, streak,
                                            self._asked_this_streak(gid, streak), bursts):
                return None
            table = recent_table(past, NAMES)
            shown = dict(rec, bursts=bursts, cycles=cycles)
            return gid, shown, LABELS, table

    def mark_supervisor_asked(self, gid):
        with self._lock:
            rec = self._records.get(gid)
            if not rec or rec.get('actual') is not None:
                return False
            rec['supervisor_asked'] = True
        self._store.save([rec])
        return True

    def _recompute(self, rec):
        """투표 한 칸이 바뀐 뒤 종합·메인 픽만 다시 계산한다. 이미 있는 상황·모양은 유지."""
        past = self._past.before(rec['gameID'])
        rates = analyzer_rates(past, rec.get('state'), NAMES)
        on_time = [v for v in rec['votes'] if not v.get('late')]
        majority, tally, tiebreak = decide(on_time, {n: r['p_global'] for n, r in rates.items()}, rec.get('last_color'))
        rec['majority'] = majority
        rec['tally'] = tally
        rec['tiebreak'] = tiebreak
        a = combine(rec['votes'], rec.get('state'), past, majority, rates)
        rec['adaptive'] = dict(a, **calibrate(a['prob'], past, a['fallback']))
        voted = [v['name'] for v in rec['votes'] if v['color'] and rates[v['name']]['n_global'] >= ENS_MIN_N]
        best = max(voted, key=lambda n: rates[n]['p_global']) if voted else None
        rec['best_single'] = best
        best_pick = next((v['color'] for v in rec['votes'] if v['name'] == best), None)
        rec['candidates'] = candidates(rec['adaptive']['pick'], majority, best_pick, rec.get('last_color'),
                                       (rec.get('ml') or {}).get('pick'), (rec.get('llm') or {}).get('pick'))
        rec['final'] = choose(rec['candidates'], past)
        self._use_final(rec)

    def flow_inputs(self):
        """가운데가 길거나 장줄이 끝날 때. 2연패 감독이 먼저다. → 회차 또는 None."""
        with self._lock:
            if self._latest is None:
                return None
            gid = self._latest + 1
            rec = self._records.get(gid)
            if not rec or rec.get('actual') is not None or rec.get('flow_asked') or rec.get('sim'):
                return None
            if (rec.get('lose_streak') or 0) >= SUPERVISOR_STREAK:
                return None
            return gid

    def mark_flow_asked(self, gid):
        with self._lock:
            rec = self._records.get(gid)
            if not rec or rec.get('actual') is not None:
                return False
            rec['flow_asked'] = True
        self._store.save([rec])
        return True

    def set_flow(self, gid, info):
        """AI 가 읽은 밸런스 흐름. 색이 있으면 15장 밸런스 표를 그 색으로 바꾸고 종합을 다시 계산."""
        with self._lock:
            rec = self._records.get(gid)
            if not rec or rec.get('actual') is not None:
                return False
            rec['flow_ai'] = {'pick': info.get('pick'), 'reason': info.get('reason'), 'seen': info.get('seen')}
            if info.get('pick') in ('RED', 'BLACK'):
                for vote in rec['votes']:
                    if vote['name'] == 'balance_color':
                        vote['color'] = info['pick']
                        vote['why'] = f"AI 흐름: {info.get('reason') or ''}"
                self._recompute(rec)
            applied = info.get('pick')
        self._store.save([rec])
        return {'pick': applied}

    def set_supervisor(self, gid, info):
        """결과가 나오기 전에 도착한 분석기 목록만 반영해 메인 픽을 다시 정한다. 늦으면 False."""
        with self._lock:
            rec = self._records.get(gid)
            if not rec or rec.get('actual') is not None:
                return False
            names = list(info.get('analyzers') or [])
            rec['supervisor_ai'] = {'analyzers': names, 'seats': info.get('seats') or {},
                                    'reason': info.get('reason'), 'ms': info.get('ms'), 'at': info.get('at')}
            if info.get('seats'):
                self._roster = {'seats': dict(info['seats']), 'reason': info.get('reason') or '', 'gameID': gid}
                try:
                    save_roster(self._roster)
                except OSError as e:
                    print(f'[orchestra] 배치 저장 실패: {e}')
            self._use_final(rec)
            applied = rec.get('pick')
        self._store.save([rec])
        return {'pick': applied, 'analyzers': names}

    def rates_text(self):
        """AI 연구 질문용: 분석기별 최근 승률 한 줄."""
        with self._lock:
            past = self._past.items[-ENS_LOOKBACK:]
        rates = analyzer_rates(past, None, NAMES)
        return ', '.join(f"{LABELS[n]} {r['p_global']:.0%}" for n, r in rates.items() if r['n_global'])

    def llm_answers(self):
        """예측 기록에 남아 있는 Cursor AI 답 (활동 기록이 생기기 전 것 포함, 오래된 → 최신)."""
        with self._lock:
            return [{'gameID': g, 'at': r['llm'].get('at'), 'status': 'ok' if r['llm'].get('pick') else 'parse_fail',
                     'pick': r['llm'].get('pick'), 'reason': r['llm'].get('reason'), 'ms': r['llm'].get('ms')}
                    for g, r in sorted(self._records.items()) if r.get('llm')]

    def review_records(self, last=3000):
        """연패 복기용: 회차 오름차순, 판정·모양에 필요한 값만.
        [2026-12-28] 기록 2만 개를 블록마다 전부 복사하느라 1.4초씩 걸려(서버) 최근 last 개만 돌려준다
        (복기는 최근 연패 구간, 승률 감시는 300판 창만 쓴다)."""
        keys = ('gameID', 'pick', 'actual', 'hit', 'skip', 'method', 'final', 'shape', 'last_color', 'intervene')
        with self._lock:
            gids = sorted(self._records)
            if last:
                gids = gids[-int(last):]
            return [{k: self._records[g].get(k) for k in keys} for g in gids]

    def actuals(self, gids):
        with self._lock:
            return {g: (self._records.get(g) or {}).get('actual') for g in gids}

    def history(self, before=None, limit=PREDICT_HISTORY_SEND, live_only=False):
        with self._lock:
            recs = sorted(self._records.values(), key=lambda r: r['gameID'])
        return page(build_rows(recs), before, limit, live_only)

    def payload(self, ox=None):
        with self._lock:
            recs = sorted(self._records.values(), key=lambda r: r['gameID'])
            nxt = self._records.get(self._latest + 1) if self._latest is not None else None
            past = self._past.items[-ENS_LOOKBACK:]
        return build_payload(recs, nxt, past, ox=ox)

    def payload_lite(self):
        """모바일용: 다음 픽·최종 성적·OX 패널만."""
        with self._lock:
            recs = sorted(self._records.values(), key=lambda r: r['gameID'])
            nxt = self._records.get(self._latest + 1) if self._latest is not None else None
        return build_lite(recs, nxt)
