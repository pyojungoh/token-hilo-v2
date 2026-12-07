"""AI 연구 결과를 쉬운 말로: 규칙 조건(기호·약어 없이, 순서는 옛날 → 최근)과 판정 결과를 한 문장씩."""
from config import (
    RESEARCH_MAX_P, RESEARCH_MIN_TEST_N, RESEARCH_MIN_TEST_RATE, RESEARCH_MIN_TRAIN_N, RESEARCH_MIN_TRAIN_RATE,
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
    if h.get('adopted'):
        return f"통과 — AI 가 못 본 최근 기록에서도 {_pct(te['rate'])} 맞아서 지금부터 예측에 사용"
    if '이미 켜져' in r['verdict']:
        return '지금 켜져 있는 규칙과 같은 조건이라 또 넣지 않음'
    if tr['n'] < RESEARCH_MIN_TRAIN_N:
        return f"과거 기록에 이런 경우가 {tr['n']}번뿐이라 판단할 수 없음 ({RESEARCH_MIN_TRAIN_N}번 이상 필요)"
    if tr['rate'] < RESEARCH_MIN_TRAIN_RATE:
        return f"과거 기록에서 {_pct(tr['rate'])}만 맞음 — 반반(50%)과 별 차이 없음 ({RESEARCH_MIN_TRAIN_RATE:.0%} 이상 필요)"
    if te['n'] < RESEARCH_MIN_TEST_N:
        return f"과거엔 {_pct(tr['rate'])} 맞았지만, AI 가 못 본 최근 기록엔 이런 경우가 {te['n']}번뿐이라 확인 못 함"
    if te['rate'] < RESEARCH_MIN_TEST_RATE:
        return f"과거엔 {_pct(tr['rate'])} 맞았지만 AI 가 못 본 최근 기록에선 {_pct(te['rate'])} — 우연이었던 것으로 판단"
    if r['p'] > RESEARCH_MAX_P:
        return f"최근 기록에서 {_pct(te['rate'])} 맞았지만 횟수({te['n']}번)가 적어 우연일 수 있음"
    return r['verdict']


def _rule_dict(rule):
    if not rule:
        return {'when': '형식 오류', 'predict': ''}
    cond, pred = rule_parts(rule)
    return {'when': cond, 'predict': pred}


def latest(sessions, active):
    """가장 최근 연구(성공한 것) 쉬운 말 요약."""
    s = next((x for x in reversed(sessions) if x.get('status') == 'ok'), None)
    if not s:
        return None
    hyps = s.get('hypotheses') or []
    adopted = sum(1 for h in hyps if h.get('adopted'))
    fallback = (f'이번 연구에서 믿을 만한 새 규칙 {adopted}개를 찾아 예측에 추가했어요.' if adopted
                else '이번 연구에서는 믿을 만한 새 규칙을 찾지 못했어요. 예측 방식은 그대로예요.')
    return {
        'at': s['at'], 'plain': s.get('plain') or fallback,
        'tried': len(hyps), 'adopted': adopted,
        'rules': [{**_rule_dict(h.get('rule')), 'result': result_text(h), 'adopted': bool(h.get('adopted'))}
                  for h in hyps],
        'active': [rule_text(r) for r in active],
    }
