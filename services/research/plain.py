"""AI 연구 결과를 쉬운 말로: 규칙 조건(기호·약어 없이, 순서는 옛날 → 최근)과 판정 결과를 한 문장씩."""
from config import (
    RESEARCH_MAX_P, RESEARCH_MIN_TEST_N_HALF, RESEARCH_MIN_TEST_RATE, RESEARCH_MIN_TRAIN_N, RESEARCH_MIN_TRAIN_RATE,
)
from services.research.rules import PHASE_TEXT

STATE = {'pong': '색이 번갈아 바뀌는(퐁당) 중', 'line_end': '줄이 막 끊긴 직후', 'line_2': '같은 색이 2개째 이어질 때',
         'line_3p': '같은 색이 3개 이상 이어질 때'}
PREDICT = {'same': '다음 카드도 같은 색', 'flip': '다음 카드는 색이 바뀜',
           'jung': '다음 카드는 15판 전과 같은 색(정)', 'kkeok': '다음 카드는 15판 전과 다른 색(꺽)'}


def _n(r, unit):
    lo, hi = r
    if lo == hi:
        return f'{lo}{unit}'
    if hi is None:
        return f'{lo}{unit} 이상'
    if lo is None:
        return f'{hi}{unit} 이하'
    return f'{lo}~{hi}{unit}'


POS = ('직전', '그 전', '그 전전', '4번째 전', '5번째 전', '6번째 전')


def _seq(items):
    """최신 먼저 목록 → '옛날부터 a, b, c'."""
    return '옛날부터 ' + ', '.join(reversed(items))


def _each(items, what):
    """최신 먼저 목록(None = 상관없음) → '직전 묶음 2줄 · 그 전 묶음 3줄 이상'."""
    return ' · '.join(f'{POS[i]} {what} {t}' for i, t in enumerate(items) if t is not None)


def _part(key, v):
    if key == 'state':
        return ' 또는 '.join(STATE[s] for s in v)
    if key == 'cur_run':
        return '색이 막 바뀐 첫 장' if v == [1, 1] else f'같은 색이 {_n(v, "개")} 이어짐'
    if key == 'pong_len':
        return f'색이 {_n(v, "번")} 연속 번갈아 바뀜'
    if key == 'chunk_lines':
        return f'퐁당 없이 줄이 {_n(v, "개")} 붙어 나옴'
    if key == 'match_run':
        return f'정/꺽이 같은 쪽으로 {_n(v, "번")} 이어짐'
    if key == 'match_last':
        return f"최근 정/꺽이 {_seq(['정' if c == 'J' else '꺽' for c in v])}"
    if key == 'run_types':
        return f"최근 끝난 구간이 {_seq(['줄' if c == 'L' else '1개짜리' for c in v])}"
    if key == 'last_rel':
        return f"최근 {len(v)}장 색이 {_seq(['같음' if c == 'X' else '다름' for c in v])} (마지막 카드 기준)"
    if key == 'prev_runs':
        return _each([None if r is None else _n(r, '개') for r in v], '구간 길이')
    if key == 'groups':
        return _each([None if r is None else _n(r, '줄') for r in v], '묶음')
    if key == 'phases':
        return _each([None if p is None else PHASE_TEXT[p] for p in v], '흐름')
    return key


def rule_parts(rule):
    """→ (조건 문장, 예측 문장)."""
    return ' · '.join(p for p in (_part(k, v) for k, v in rule['when'].items()) if p), PREDICT[rule['predict']]


def rule_text(rule):
    cond, pred = rule_parts(rule)
    return f'{cond} 이면 {pred}'


def _pct(r):
    return f'{r:.0%}' if r is not None else '-'


def result_text(h):
    """판정 결과 한 문장."""
    if not h.get('rule'):
        return 'AI 가 규칙 형식을 잘못 써서 시험하지 못함'
    r = h['result']
    tr, te = r['train'], r['test']
    ta, tb = r.get('test_a') or te, r.get('test_b') or te
    if h.get('adopted'):
        return f"통과 — AI 가 못 본 최근 기록에서도 {_pct(te['rate'])} 맞아서 그림자로 60판 지켜본 뒤 예측에 사용"
    if '이미 켜져' in r['verdict']:
        return '지금 켜져 있는 규칙과 같은 조건이라 또 넣지 않음'
    if tr['n'] < RESEARCH_MIN_TRAIN_N:
        return f"과거 기록에 이런 경우가 {tr['n']}번뿐이라 판단할 수 없음 ({RESEARCH_MIN_TRAIN_N}번 이상 필요)"
    if (tr['rate'] or 0) < RESEARCH_MIN_TRAIN_RATE:
        return f"과거 기록에서 {_pct(tr['rate'])}만 맞음 — 반반(50%)과 별 차이 없음 ({RESEARCH_MIN_TRAIN_RATE:.0%} 이상 필요)"
    if ta['n'] < RESEARCH_MIN_TEST_N_HALF or tb['n'] < RESEARCH_MIN_TEST_N_HALF:
        return f"과거엔 {_pct(tr['rate'])} 맞았지만, AI 가 못 본 최근 기록(앞·뒤)에 이런 경우가 적어 확인 못 함"
    if (ta['rate'] or 0) < RESEARCH_MIN_TEST_RATE or (tb['rate'] or 0) < RESEARCH_MIN_TEST_RATE:
        return f"과거엔 {_pct(tr['rate'])} 맞았지만 AI 가 못 본 최근 기록에선 {_pct(te['rate'])} — 우연이었던 것으로 판단"
    p_use = r.get('p_adj', r.get('p', 1))
    if p_use > RESEARCH_MAX_P:
        return f"최근 기록에서 {_pct(te['rate'])} 맞았지만 횟수({te['n']}번)가 적어 우연일 수 있음"
    return r['verdict']


def _rule_dict(rule):
    if not rule:
        return {'when': '형식 오류', 'predict': ''}
    cond, pred = rule_parts(rule)
    return {'when': cond, 'predict': pred}


SEAT_KO = {'color': '색줄', 'match': '정꺽', 'balance': '15장', 'shape': '모양', 'research': '연구'}
MOOD_KO = {'line': '줄이 많은 흐름', 'pong': '퐁당이 많은 흐름', 'mix': '줄과 퐁당이 섞인 흐름'}


def _seats_line(seats):
    """자리 → 한글 분석기 이름 한 줄."""
    if not seats:
        return ''
    from services.prediction.analyzers import LABELS
    bits = []
    for key in ('color', 'match', 'balance', 'shape', 'research'):
        name = seats.get(key)
        if not name:
            continue
        bits.append(f"{SEAT_KO.get(key, key)} {LABELS.get(name, name)}")
    return ' · '.join(bits)


def _flow_line(snap):
    if not snap:
        return ''
    mood = MOOD_KO.get(snap.get('mood'), '지금 흐름')
    line_n = snap.get('line_n')
    pong_n = snap.get('pong_n')
    avg = snap.get('avg_line')
    chunk = snap.get('chunk_lines')
    parts = [mood]
    if line_n is not None and pong_n is not None:
        parts.append(f"줄 {line_n} · 퐁당 {pong_n}")
    if avg:
        parts.append(f"평균 줄 {avg}장")
    if chunk:
        parts.append(f"덩어리 {chunk}줄")
    return ' · '.join(parts)


def _strategy_line(session, roster):
    strategy = (session or {}).get('strategy') or ''
    if strategy.strip():
        return strategy.strip()[:120]
    reason = (roster or {}).get('reason') or ''
    # 자리 교체 메모에 필터 설명이 길면 앞만
    if ' · ' in reason:
        reason = reason.split(' · ')[0]
    return reason.strip()[:120]


def _new_rules_line(session, active):
    """이번 연구로 켠 규칙 + 지금 쓰는 규칙 짧게."""
    hyps = (session or {}).get('hypotheses') or []
    new = []
    for h in hyps:
        if not h.get('adopted') or not h.get('rule'):
            continue
        new.append(rule_text(h['rule']))
    if new:
        return '새 규칙: ' + ' / '.join(new[:2])
    if active:
        return f"쓰는 규칙 {len(active)}개: {rule_text(active[0])}"
    return '새 규칙 없음'


def latest(sessions, active, cards=None):
    """가장 최근 연구(성공한 것) 쉬운 말 요약 + 상단바용 짧은 안내."""
    from services.prediction.orchestra import load_roster
    from services.research.flow_snapshot import snapshot

    s = next((x for x in reversed(sessions) if x.get('status') == 'ok'), None)
    roster = load_roster() or {}
    seats = (s or {}).get('seats') or roster.get('seats') or {}
    snap = (s or {}).get('flow_snap')
    if not snap and cards:
        full = snapshot(cards)
        snap = {k: full[k] for k in (
            'look', 'line_n', 'pong_n', 'avg_line', 'chunk_lines', 'cur_run', 'mood', 'gap_avg', 'open_label'
        ) if k in full}
    hyps = (s or {}).get('hypotheses') or []
    adopted = sum(1 for h in hyps if h.get('adopted'))
    fallback = (f'이번 연구에서 믿을 만한 새 규칙 {adopted}개를 찾아 예측에 추가했어요.' if adopted
                else '이번 연구에서는 믿을 만한 새 규칙을 찾지 못했어요. 예측 방식은 그대로예요.')
    flow = _flow_line(snap)
    strategy = _strategy_line(s, roster)
    agents = _seats_line(seats)
    rules_short = _new_rules_line(s, active)
    top_bits = [x for x in (flow, strategy and f'전략: {strategy}', agents and f'분석기: {agents}', rules_short) if x]
    topbar = ' | '.join(top_bits) if top_bits else ''
    if not s and not topbar:
        return None
    return {
        'at': (s or {}).get('at'),
        'plain': ((s or {}).get('plain') or fallback) if s else (topbar or 'AI 연구 기록이 아직 없어요.'),
        'tried': len(hyps), 'adopted': adopted,
        'rules': [{**_rule_dict(h.get('rule')), 'result': result_text(h), 'adopted': bool(h.get('adopted'))}
                  for h in hyps],
        'active': [rule_text(r) for r in active],
        'flow': flow,
        'strategy': strategy,
        'agents': agents,
        'rules_short': rules_short,
        'topbar': topbar,
        'urgent': bool((s or {}).get('urgent')),
    }
