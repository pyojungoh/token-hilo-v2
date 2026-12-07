"""흐름 로테이션: 흐름을 조각(긴 퐁당 / 짧은 퐁당 / 짧은 줄 / 긴 줄)으로 나누고,
직전 조각들의 순서가 같았던 과거 사례에서 지금 조각이 어떻게 됐는지로 다음 카드(이어짐/바뀜)를 정한다.
- 조각: 1개짜리 구간이 연속된 묶음 = 퐁당(개수), 2개 이상 구간 하나 = 줄(길이).
- 판단 세 가지:
  줄 진행 중(지금 구간 2개 이상)   → 같은 맥락의 줄이 더 길어졌나 vs 여기서 끝났나
  퐁당 진행 중(1개짜리 연속 중)    → 같은 맥락의 퐁당이 더 이어졌나 vs 여기서 줄로 넘어갔나
  줄 끝나고 1개째                  → 같은 맥락 다음 조각이 퐁당이었나 vs 바로 줄이었나
- 맥락은 직전 ROT_CONTEXT 개 조각부터, 사례가 모자라면 하나씩 줄여 간다.
flow: [(gameID, 값)] 오래된 → 최신. 마지막 구간은 진행 중."""
from collections import Counter

from config import ROT_CONTEXT, ROT_LINE_LONG, ROT_MIN_SAMPLES, ROT_PONG_LONG, ROT_RECENT
from services.analysis.segments import runs

PHASE_LABEL = {'P_long': '긴 퐁당', 'P_short': '짧은 퐁당', 'L_short': '짧은 줄', 'L_long': '긴 줄'}


def _phase(kind, size):
    if kind == 'P':
        return 'P_long' if size >= ROT_PONG_LONG else 'P_short'
    return 'L_long' if size >= ROT_LINE_LONG else 'L_short'


def episodes(lengths):
    """완료된 구간 길이들 → [{'kind', 'size', 'phase'}]."""
    out, singles = [], 0
    for n in lengths:
        if n == 1:
            singles += 1
            continue
        if singles:
            out.append({'kind': 'P', 'size': singles, 'phase': _phase('P', singles)})
            singles = 0
        out.append({'kind': 'L', 'size': n, 'phase': _phase('L', n)})
    if singles:
        out.append({'kind': 'P', 'size': singles, 'phase': _phase('P', singles)})
    return out


def _decide(eps, ctx_end, test):
    """eps[:ctx_end] 끝 k 개 조각과 같은 순서 뒤에 온 사례들에 test(i) → 'yes'|'no'|None 를 세어 판단."""
    for k in range(min(ROT_CONTEXT, ctx_end), -1, -1):
        ctx = [e['phase'] for e in eps[ctx_end - k:ctx_end]]
        c = Counter()
        for i in range(k, ctx_end):
            if [e['phase'] for e in eps[i - k:i]] == ctx:
                r = test(i)
                if r:
                    c[r] += 1
        if c['yes'] + c['no'] >= ROT_MIN_SAMPLES and c['yes'] != c['no']:
            return {'k': k, 'context': ctx, 'yes': c['yes'], 'no': c['no']}
    return None


def rotation(flow):
    rs = runs(flow)
    if len(rs) < 3:
        return None
    done = [r['length'] for r in rs[:-1]]
    cur = rs[-1]
    eps = episodes(done)
    trailing = 0
    for n in reversed(done):
        if n != 1:
            break
        trailing += 1

    if cur['length'] >= 2:
        n = len(eps)
        L = cur['length']
        m = _decide(eps, n, lambda i: None if eps[i]['kind'] != 'L' or eps[i]['size'] < L
                    else ('yes' if eps[i]['size'] > L else 'no'))
        case, label = 'line', f'{PHASE_LABEL[_phase("L", L)]} 진행 중 ({L}개째)'
        yes_text, no_text = '더 길어짐', f'{L}개에서 끝남'
        same_if_yes = True
    elif trailing:
        n = len(eps) - 1          # 진행 중인 퐁당 조각(마지막) 앞까지가 맥락
        c = trailing + 1
        m = _decide(eps, n, lambda i: None if eps[i]['kind'] != 'P' or eps[i]['size'] < c - 1
                    else ('yes' if eps[i]['size'] >= c else 'no'))
        case, label = 'pong', f'퐁당 진행 중 ({c}개째)'
        yes_text, no_text = '퐁당 계속', '줄로 넘어감'
        same_if_yes = False
    else:
        n = len(eps)
        m = _decide(eps, n, lambda i: 'yes' if eps[i]['kind'] == 'P' else 'no')
        case, label = 'after_line', '줄 끝나고 1개째'
        yes_text, no_text = '퐁당 시작', '바로 줄'
        same_if_yes = False

    recent = [dict(e, label=PHASE_LABEL[e['phase']]) for e in reversed(eps[-ROT_RECENT:])]
    trans = Counter((a['phase'], b['phase']) for a, b in zip(eps, eps[1:]))
    out = {'case': case, 'label': label, 'value': cur['value'], 'recent': recent, 'episodes': len(eps),
           'transitions': [{'from': PHASE_LABEL[a], 'to': PHASE_LABEL[b], 'n': v} for (a, b), v in trans.most_common()],
           'pick': None, 'why': '같은 순서 사례 부족 또는 반반', 'match': m}
    if m:
        yes = m['yes'] > m['no']
        out['pick'] = 'same' if yes == same_if_yes else 'flip'
        ctx = ' → '.join(PHASE_LABEL[p] for p in m['context']) or '전체'
        out['why'] = f"{ctx} 뒤: {yes_text} {m['yes']} vs {no_text} {m['no']}"
    return out
