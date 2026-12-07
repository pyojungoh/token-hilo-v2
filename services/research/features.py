"""AI 규칙이 조건으로 쓸 수 있는 특징. 예측 대상 회차 직전 카드만으로 계산한다.
- cur_run / cur_color: 지금 색 구간 길이·색
- prev_runs: 끝난 색 구간 길이들 (최신 먼저)
- run_types: 끝난 구간 모양 (최신 먼저, L = 줄(2개 이상), P = 1개짜리)
- chunk_lines: 지금 묶음(퐁당 없이 이어진 줄들)의 줄 수. 줄 진행 중이면 그 줄 포함, 줄 끝나고 1개째면 끝난 줄들
- groups: 끝난 묶음들의 줄 수 (최신 먼저, 1 = 줄, 2 이상 = 덩어리)
- pong_len: 지금 1개짜리가 몇 번 연속 바뀌는 중인지 (줄 진행 중이면 0)
- red15 / red15_change: 최근 15장 빨강 수, 5장 전 대비 변화
- last_rel: 최근 색 (최신 먼저, X = 마지막 카드 색, Y = 반대 색)
- match_last / match_run: 최근 정/꺽 (최신 먼저, J = 정, K = 꺽), 지금 정/꺽 구간 길이
- phases: 끝난 흐름 조각 (최신 먼저, P_long/P_short/L_short/L_long)
- state: 지금 상황 (pong/line_end/line_2/line_3p)"""
from config import COMPARE_OFFSET, RESEARCH_FEATURE_CARDS
from services.analysis.flows import color_flow, match_flow
from services.analysis.rotation import episodes
from services.prediction.situation import state_of

MIN_COLORS = 20


def _run_lengths(values):
    out = []
    for v in values:
        if out and out[-1][0] == v:
            out[-1][1] += 1
        else:
            out.append([v, 1])
    return out


def _groups(done):
    """끝난 묶음(퐁당 사이 줄들)마다 줄 수, 최신 먼저. 1 = 줄, 2 이상 = 덩어리.
    맨 끝 묶음(줄로 끝난 경우)은 다음 구간이 줄이면 이어지므로 아직 진행 중 → 제외."""
    sizes, n = [], 0
    for length in done:
        if length >= 2:
            n += 1
        elif n:
            sizes.append(n)
            n = 0
    return list(reversed(sizes))


def features(cards_before):
    cf = color_flow(cards_before)
    colors = [c for _, c in cf]
    if len(colors) < MIN_COLORS:
        return None
    rs = _run_lengths(colors)
    done = [n for _, n in rs[:-1]]
    cur_color, cur_run = rs[-1]
    trailing = 0
    for n in reversed(done):
        if n != 1:
            break
        trailing += 1
    red15 = sum(1 for c in colors[-15:] if c == 'RED')
    red15_prev = sum(1 for c in colors[-20:-5] if c == 'RED')
    matches = [m for _, m in match_flow(cards_before)]
    mrs = _run_lengths(matches)
    trailing_lines = 0
    for n in reversed(done):
        if n < 2:
            break
        trailing_lines += 1
    return {
        'cur_run': cur_run, 'cur_color': cur_color,
        'prev_runs': list(reversed(done))[:8],
        'run_types': ''.join('L' if n >= 2 else 'P' for n in reversed(done[-12:])),
        'chunk_lines': trailing_lines + (1 if cur_run >= 2 else 0),
        'groups': _groups(done)[:6],
        'pong_len': trailing + 1 if cur_run == 1 else 0,
        'red15': red15, 'red15_change': red15 - red15_prev,
        'last_rel': ''.join('X' if c == cur_color else 'Y' for c in reversed(colors[-12:])),
        'match_last': ''.join('J' if m == '정' else 'K' for m in reversed(matches[-12:])),
        'match_run': mrs[-1][1] if mrs else 0,
        'phases': [e['phase'] for e in reversed(episodes(done))][:6],
        'state': state_of(cf),
    }


def rows(cards_asc):
    """회차마다 (회차, 특징, 실제 색, 15회 전 색). 조커·특징 부족 회차는 뺀다. 오래된 → 최신."""
    by_gid = {c['gameID']: c for c in cards_asc}
    out = []
    for i, card in enumerate(cards_asc):
        if card.get('color') not in ('RED', 'BLACK'):
            continue
        f = features(cards_asc[max(0, i - RESEARCH_FEATURE_CARDS):i])
        if f is None:
            continue
        cmp_card = by_gid.get(card['gameID'] - COMPARE_OFFSET) or {}
        out.append({'gameID': card['gameID'], 'f': f, 'actual': card['color'], 'compare': cmp_card.get('color')})
    return out
