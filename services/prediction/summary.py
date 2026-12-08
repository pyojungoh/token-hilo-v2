"""예측 화면용 요약: 메인 픽 성적, 방식 자동 전환·후보 방식별 성적, 종합 픽 vs 다수결, 확신도별 성적, 분석기별 승률(지금 상황 포함), 교집합, 히스토리."""
from config import (
    BET_RECENT_N, PREDICT_HISTORY_SEND, PREDICT_RECENT_SEND, PREDICT_STATS_RECENT, SWITCH_LOSE_STREAK, SWITCH_MARGIN, SWITCH_METHODS,
    SWITCH_RECENT,
)
from services.prediction.agreement import agreement
from services.prediction.analyzers import ANALYZERS
from services.prediction.bet_record import bet_record
from services.prediction.ensemble import analyzer_rates
from services.prediction.history import build_rows, page
from services.prediction.situation import STATES
from services.prediction.situation_pick import situation_pick
from services.prediction.stats import summarize
from services.prediction.switcher import METHODS

GRADES = ('초강', '강', '중', '약')


def _method_stats(colored):
    def outcomes(key):
        return [r[key] == r['actual'] for r in colored if r.get(key)]
    adaptive = [(r['adaptive'], r['adaptive']['pick'] == r['actual']) for r in colored
                if (r.get('adaptive') or {}).get('pick')]
    main = [((r.get('confidence') or {}).get('grade'), r['pick'] == r['actual']) for r in colored if r.get('pick')]
    by_grade = [{'grade': g, **summarize([h for gr, h in main if gr == g], PREDICT_STATS_RECENT)} for g in GRADES]
    finals = [r['final'] for r in colored if (r.get('final') or {}).get('pick')]
    switch = [f['pick'] == r['actual'] for r in colored for f in [r.get('final') or {}] if f.get('pick')]
    changes = sum(1 for a, b in zip(finals, finals[1:]) if a['method'] != b['method'])
    candidates = [{'method': m, 'label': label, 'selectable': m in SWITCH_METHODS,
                   **summarize([r['candidates'][m] == r['actual'] for r in colored
                                if (r.get('candidates') or {}).get(m)], PREDICT_STATS_RECENT)}
                  for m, label in METHODS.items()]
    situation = _situation_stats(colored)
    return {
        'switch': {**summarize(switch, PREDICT_STATS_RECENT), 'changes': changes,
                   'rule': {'lose_streak': SWITCH_LOSE_STREAK, 'margin': SWITCH_MARGIN, 'recent': SWITCH_RECENT}},
        'candidates': candidates,
        'adaptive': summarize([h for _, h in adaptive], PREDICT_STATS_RECENT),
        'majority': summarize(outcomes('majority'), PREDICT_STATS_RECENT),
        'situation': situation,
        'by_grade': by_grade,
    }


def _situation_stats(colored):
    """상황 픽은 메인 픽을 세 상황에서만 바꾼 비교다. 조커는 colored 에 없다."""
    hits, live, changed = [], [], []
    for r in colored:
        s = situation_pick(r.get('votes'), r.get('state'), r.get('pick'))
        if s['pick'] not in ('RED', 'BLACK'):
            continue
        hit = s['pick'] == r['actual']
        hits.append(hit)
        if not r.get('sim'):
            live.append(hit)
        if s['replaced'] and not s['same']:
            changed.append(hit)
    return {**summarize(hits, PREDICT_STATS_RECENT),
            'live_n': len(live), 'live_wins': sum(live),
            'live_rate': round(sum(live) / len(live), 4) if live else None,
            'changed': len(changed), 'changed_wins': sum(changed),
            'changed_rate': round(sum(changed) / len(changed), 4) if changed else None}


def _analyzer_rows(colored, nxt, past):
    state = nxt.get('state') if nxt else None
    rates = analyzer_rates(past, state, [n for n, _, _ in ANALYZERS])
    used = {u['name'] for u in (nxt or {}).get('adaptive', {}).get('used', [])} if nxt else set()
    rows = []
    for name, label, _ in ANALYZERS:
        outcomes, abstain = [], 0
        for r in colored:
            v = next((x for x in r['votes'] if x['name'] == name), None)
            if v is None or not v['color']:
                abstain += 1
                continue
            outcomes.append(v['color'] == r['actual'])
        vote = next((x for x in nxt['votes'] if x['name'] == name), None) if nxt else None
        rows.append({'name': name, 'label': label, 'abstain': abstain, 'next': vote, 'used': name in used,
                     'trend_rate': rates[name]['p_global'], 'state_rate': rates[name]['p_state'],
                     'state_n': rates[name]['n_state'], **summarize(outcomes, PREDICT_STATS_RECENT)})
    return rows


def _next(nxt):
    if not nxt:
        return None
    out = {k: nxt.get(k) for k in ('gameID', 'pick', 'tally', 'tiebreak', 'votes', 'sim', 'grade', 'prob',
                                   'state', 'majority', 'adaptive', 'method', 'final', 'candidates', 'best_single', 'ml', 'llm', 'last_color',
                                   'skip', 'skip_info', 'confidence', 'intervene', 'supervisor', 'flow_ai', 'shape', 'recency', 'orchestra',
                                   'lose_streak', 'supervisor_asked', 'regime', 'rhythm', 'streak_response', 'similar',
                                   'flow_watch', 'wide_flow', 'color_line', 'joker_risk', 'wave', 'exact', 'picture_note',
                                   'flow_exit', 'line_hold', 'streak_hot', 'balance_grow', 'balance_opp_line',
                                   'pong_short_surge')}
    out['state_label'] = STATES.get(nxt.get('state'))
    out['method_labels'] = METHODS
    out['situation'] = situation_pick(nxt.get('votes'), nxt.get('state'), nxt.get('pick'))
    return out


def _intervene_stats(colored):
    """연패 중 회차: 흐름 기억 픽 vs 자동 전환 픽 (각 회차 직전 기록만으로 계산) + 실제로 개입한 회차 성적."""
    rows = [r for r in colored if (r.get('intervene') or {}).get('pick') and (r.get('final') or {}).get('pick')]
    live = [r['hit'] for r in colored if r.get('method') == 'intervene' and r.get('hit') is not None and not r.get('skip')]
    return {'memory': summarize([r['intervene']['pick'] == r['actual'] for r in rows], PREDICT_STATS_RECENT),
            'switch': summarize([r['final']['pick'] == r['actual'] for r in rows], PREDICT_STATS_RECENT),
            'live': summarize(live, PREDICT_STATS_RECENT)}


def build_payload(recs, nxt, past):
    resolved = [r for r in recs if r.get('actual') is not None]
    colored = [r for r in resolved if r['actual'] in ('RED', 'BLACK')]
    # 조커는 패로 넣어 성적·연패에 반영 (예전 hit=None 기록도 보정)
    judged = []
    for r in resolved:
        if not r.get('pick'):
            continue
        if r.get('actual') == 'JOKER':
            judged.append({**r, 'hit': False})
        elif r.get('hit') is not None:
            judged.append(r)
    played = [r for r in judged if not r.get('skip')]
    return {
        'next': _next(nxt),
        'final': summarize([r['hit'] for r in played], PREDICT_STATS_RECENT),
        'all': summarize([r['hit'] for r in judged], PREDICT_STATS_RECENT),
        'skipped': summarize([r['hit'] for r in judged if r.get('skip')], PREDICT_STATS_RECENT),
        'live': summarize([r['hit'] for r in played if not r.get('sim')], PREDICT_STATS_RECENT),
        'bet': bet_record(resolved, BET_RECENT_N),
        'methods': _method_stats(colored),
        'intervene': _intervene_stats(colored),
        'analyzers': _analyzer_rows(colored, nxt, past),
        'agreement': agreement(colored, ANALYZERS),
        'history': page(build_rows(recs), limit=PREDICT_HISTORY_SEND),
        'recent': [{k: r.get(k) for k in ('gameID', 'pick', 'actual', 'hit', 'sim', 'grade', 'skip')}
                   for r in reversed(resolved[-PREDICT_RECENT_SEND:])],
        'counts': {'live': sum(1 for r in resolved if not r.get('sim')),
                   'sim': sum(1 for r in resolved if r.get('sim'))},
    }
