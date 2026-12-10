"""현재 모양 읽기 + 과거 기억 (예측 아님 — 보는 걸 돕는 도구).
- 최근 구간들을 사람 말(덩어리·퐁당·줄)로 라벨링한다.
- 지문(최근 끝난 줄 SHAPE_K개 길이 + 현재 줄 길이, SHAPE_COLOR면 현재 줄 색까지)이 과거
  (최근 SHAPE_LOOKBACK장)에서 몇 번 나왔고, 그 중 '가장 최근 SHAPE_RECENT번'의 다음 카드가
  현재 줄을 '이어갔는지(같은 색)/꺾었는지(반대 색)'를 세어 보여준다.
줄은 색이 번갈아 나오므로 '현재 줄 색' 하나만 지문에 넣으면 과거 줄 색까지 모두 정해진다.
승률을 올려주는 게 아니라, 사람이 다 기억 못 하는 걸 대신 세어 주는 용도. 매 라운드 O(N).
color_flow: [(회차,'RED'|'BLACK')] 오래된 → 최신."""
from config import SHAPE_CAP, SHAPE_COLOR, SHAPE_K, SHAPE_LOOKBACK, SHAPE_MIN_N, SHAPE_RECENT
from services.analysis.segments import segments

OPP = {'RED': 'BLACK', 'BLACK': 'RED'}


def _fp(done, cur_len, cur_color):
    """done: 지금까지 끝난 줄 길이들, cur_len: 현재 줄 길이, cur_color: 현재 줄 색. 부족하면 None."""
    if len(done) < SHAPE_K:
        return None
    key = (tuple(min(x, SHAPE_CAP) for x in done[-SHAPE_K:]), min(cur_len, SHAPE_CAP))
    return key + ((cur_color,) if SHAPE_COLOR else ())


def _label(color_flow, n=4):
    segs = segments(color_flow)
    recent = segs[-n:] if len(segs) >= n else segs
    return ' · '.join(s['label'] for s in recent) if recent else '-'


def read(color_flow):
    """→ {'label','fp','n','total','same'%,'flip'%,'lean' 색,'dir' '이어짐'|'꺾임'|'반반'}."""
    colors = [c for _, c in (color_flow or [])]
    label = _label(color_flow)
    none = {'label': label, 'fp': None, 'n': 0, 'total': 0, 'same': None, 'flip': None, 'lean': None, 'dir': None, 'recent_list': []}
    if len(colors) < SHAPE_K + 2:
        return none
    # 현재(맨 끝) 지문
    done0, cl0, c0 = [], 0, None
    for c in colors:
        if c == c0:
            cl0 += 1
        else:
            if c0 is not None:
                done0.append(cl0)
            c0, cl0 = c, 1
    cur_fp = _fp(done0, cl0, c0)
    if cur_fp is None:
        return none
    # 과거 한 패스로 같은 지문의 '다음 카드' 수집
    start = max(0, len(colors) - SHAPE_LOOKBACK)
    outcomes = []   # 오래된→최신, 1=이어짐 0=꺾임
    done, cl, cur = [], 0, None
    for i, c in enumerate(colors):
        if c == cur:
            cl += 1
        else:
            if cur is not None:
                done.append(cl)
            cur, cl = c, 1
        if i >= start and i < len(colors) - 1 and len(done) >= SHAPE_K:
            if _fp(done, cl, cur) == cur_fp:
                outcomes.append(1 if colors[i + 1] == c else 0)
    total = len(outcomes)
    recent_list = list(reversed(outcomes[-8:]))   # 최신순: 1=이어짐 0=꺾임
    recent = outcomes[-SHAPE_RECENT:]
    same = sum(recent)
    flip = len(recent) - same
    n = len(recent)
    color_prefix = ('빨강' if cur_fp[-1] == 'RED' else '검정') if SHAPE_COLOR else ''
    fp_str = color_prefix + '-'.join(str(x) for x in cur_fp[0]) + f'|{cur_fp[1]}'
    if n < SHAPE_MIN_N:
        return {'label': label, 'fp': fp_str, 'n': n, 'total': total,
                'same': None, 'flip': None, 'lean': None, 'dir': None, 'recent_list': recent_list}
    cur_color = colors[-1]
    if same > flip:
        lean, d = cur_color, '이어짐'
    elif flip > same:
        lean, d = OPP[cur_color], '꺾임'
    else:
        lean, d = None, '반반'
    return {'label': label, 'fp': fp_str, 'n': n, 'total': total,
            'same': round(same / n * 100), 'flip': round(flip / n * 100), 'lean': lean, 'dir': d, 'recent_list': recent_list}
