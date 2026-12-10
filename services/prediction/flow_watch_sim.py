"""지문 대비 감시 (시험용, 메인 픽에는 쓰지 않는다).
- 지문 = 최근 끝난 줄 FLOW_K 개 길이(색 무시, 상한 FLOW_CAP) + 현재 진행 줄 길이.
- 같은 지문이 최근 FLOW_LOOKBACK 카드 안에서 FLOW_MIN_N 번 이상 나왔고, 그때 '이어짐/꺾임'이
  FLOW_SHARE 이상 한쪽으로 쏠렸으면, 그 쪽으로 '대비 픽'을 적어 둔다. 기록만 하고 나중에 성적을 센다.
color_flow: [(회차, 'RED'|'BLACK')] 오래된 → 최신."""
from collections import deque

from config import FLOW_CAP, FLOW_K, FLOW_LOOKBACK, FLOW_MIN_N, FLOW_SHARE, FLOW_WIN

OPP = {'RED': 'BLACK', 'BLACK': 'RED'}


def _runs(seq):
    out = []
    for c in seq:
        if out and out[-1][0] == c:
            out[-1][1] += 1
        else:
            out.append([c, 1])
    return out


def _fingerprint(colors):
    """최근 FLOW_WIN 색으로 지문 (끝난 줄 FLOW_K개 + 현재 줄). 부족하면 None."""
    r = _runs(colors[-FLOW_WIN:])
    if len(r) < FLOW_K + 1:
        return None
    done = tuple(min(x[1], FLOW_CAP) for x in r[-FLOW_K - 1:-1])
    cur = min(r[-1][1], FLOW_CAP)
    return (done, cur)


def read(color_flow):
    """→ {fp, n, share, dir('same'|'flip'|None), pick}. 메인 픽에는 쓰지 않는다."""
    colors = [c for _, c in (color_flow or [])]
    if len(colors) < FLOW_K + 2:
        return {'fp': None, 'n': 0, 'share': None, 'dir': None, 'pick': None}
    cur_fp = _fingerprint(colors)
    if cur_fp is None:
        return {'fp': None, 'n': 0, 'share': None, 'dir': None, 'pick': None}
    # 최근 FLOW_LOOKBACK 카드 안에서 같은 지문이 나온 지점들의 '다음 카드 이어짐/꺾임'
    same = flip = 0
    start = max(0, len(colors) - FLOW_LOOKBACK)
    for i in range(start, len(colors) - 1):
        fp_i = _fingerprint(colors[:i + 1])
        if fp_i == cur_fp:
            if colors[i + 1] == colors[i]:
                same += 1
            else:
                flip += 1
    n = same + flip
    fp_str = '-'.join(str(x) for x in cur_fp[0]) + f'|{cur_fp[1]}'
    if n < FLOW_MIN_N:
        return {'fp': fp_str, 'n': n, 'share': None, 'dir': None, 'pick': None}
    share = max(same, flip) / n
    if share < FLOW_SHARE:
        return {'fp': fp_str, 'n': n, 'share': round(share, 2), 'dir': None, 'pick': None}
    last = colors[-1]
    if same > flip:
        return {'fp': fp_str, 'n': n, 'share': round(share, 2), 'dir': 'same', 'pick': last}
    return {'fp': fp_str, 'n': n, 'share': round(share, 2), 'dir': 'flip', 'pick': OPP.get(last)}
