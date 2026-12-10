"""현재 모양 읽기 + 과거 기억 (예측 아님 — 보는 걸 돕는 도구).
- 최근 구간들을 사람 말(덩어리·퐁당·줄)로 라벨링한다.
- 최근 끝난 줄 길이들(지문)과 같은 모양이 과거(최근 SHAPE_LOOKBACK장)에 몇 번 나왔고,
  그 다음 카드가 현재 줄을 '이어갔는지(같은 색)/꺾었는지(반대 색)'를 세어 보여준다.
승률을 올려주는 게 아니라, 사람이 다 기억 못 하는 걸 대신 세어 주는 용도.
매 라운드 호출되므로 과거 전체를 한 번만 훑는다(O(N)). color_flow: [(회차,'RED'|'BLACK')] 오래된 → 최신."""
from config import SHAPE_CAP, SHAPE_K, SHAPE_LOOKBACK, SHAPE_MIN_N, SHAPE_RECENT
from services.analysis.segments import segments

OPP = {'RED': 'BLACK', 'BLACK': 'RED'}


def _cur_fp(colors):
    """현재(맨 끝) 지문 = 최근 끝난 줄 SHAPE_K개 길이(상한 SHAPE_CAP) + 현재 진행 줄 길이."""
    done = []
    cur_len = 0
    cur = None
    for c in colors:
        if c == cur:
            cur_len += 1
        else:
            if cur is not None:
                done.append(cur_len)
            cur, cur_len = c, 1
    if len(done) < SHAPE_K:
        return None
    return (tuple(min(x, SHAPE_CAP) for x in done[-SHAPE_K:]), min(cur_len, SHAPE_CAP))


def _label(color_flow, n=4):
    segs = segments(color_flow)
    recent = segs[-n:] if len(segs) >= n else segs
    return ' · '.join(s['label'] for s in recent) if recent else '-'


def read(color_flow):
    """→ {'label', 'fp', 'n', 'same'%, 'flip'%, 'lean' 색, 'dir' '이어짐'|'꺾임'|'반반'}."""
    colors = [c for _, c in (color_flow or [])]
    label = _label(color_flow)
    cur_fp = _cur_fp(colors)
    if cur_fp is None or len(colors) < SHAPE_K + 2:
        return {'label': label, 'fp': None, 'n': 0, 'total': 0, 'same': None, 'flip': None, 'lean': None, 'dir': None}
    start = max(0, len(colors) - SHAPE_LOOKBACK)
    outcomes = []   # 오래된→최신 순, 1=이어짐 0=꺾임
    done = []
    cur_len = 0
    cur = None
    for i, c in enumerate(colors):
        if c == cur:
            cur_len += 1
        else:
            if cur is not None:
                done.append(cur_len)
            cur, cur_len = c, 1
        if i >= start and i < len(colors) - 1 and len(done) >= SHAPE_K:
            fp = (tuple(min(x, SHAPE_CAP) for x in done[-SHAPE_K:]), min(cur_len, SHAPE_CAP))
            if fp == cur_fp:
                outcomes.append(1 if colors[i + 1] == c else 0)
    total = len(outcomes)
    recent = outcomes[-SHAPE_RECENT:]   # 가장 최근 발생분만
    same = sum(recent)
    flip = len(recent) - same
    n = len(recent)
    fp_str = '-'.join(str(x) for x in cur_fp[0]) + f'|{cur_fp[1]}'
    if n < SHAPE_MIN_N:
        return {'label': label, 'fp': fp_str, 'n': n, 'total': total, 'same': None, 'flip': None, 'lean': None, 'dir': None}
    cur_color = colors[-1]
    if same > flip:
        lean, d = cur_color, '이어짐'
    elif flip > same:
        lean, d = OPP[cur_color], '꺾임'
    else:
        lean, d = None, '반반'
    return {'label': label, 'fp': fp_str, 'n': n, 'total': total,
            'same': round(same / n * 100), 'flip': round(flip / n * 100), 'lean': lean, 'dir': d}
