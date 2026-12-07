"""줄 높이 분석 (덩어리 묶음과 무관하게 같은 값 연속 구간 하나하나의 길이만 본다).
- 국면: 최근 완료 구간 중 줄(2개 이상) 비율로 '줄 나오는 구간' / '낮게 가는 구간' 판단
- 연속: 지금까지 줄이 몇 개째 연달아 나오는지 (퐁당이 끼면 끊김), 퐁당이 몇 개째인지
- 추세: 최근 줄들(퐁당 제외)이 뒤로 갈수록 계속 길어지는지 / 짧아지는지"""
from config import (
    HEIGHT_PHASE_RUNS, HEIGHT_HIGH_LINE_RATIO, HEIGHT_TREND_LINES, HEIGHT_SEND_RUNS,
)
from services.analysis.segments import runs


def _phase(done):
    recent = done[-HEIGHT_PHASE_RUNS:]
    if not recent:
        return None
    lengths = [r['length'] for r in recent]
    lines = sum(1 for n in lengths if n >= 2)
    ratio = lines / len(lengths)
    high = ratio >= HEIGHT_HIGH_LINE_RATIO
    return {
        'kind': 'high' if high else 'low',
        'label': '줄 나오는 구간' if high else '낮게 가는 구간',
        'line_ratio': round(ratio, 2),
        'avg': round(sum(lengths) / len(lengths), 2),
        'max': max(lengths),
        'window': len(lengths),
    }


def _streaks(all_runs):
    """마지막(진행 중) 구간까지 포함해 끝에서부터 센다."""
    line = pong = 0
    for r in reversed(all_runs):
        if r['length'] >= 2:
            if pong:
                break
            line += 1
        else:
            if line:
                break
            pong += 1
    return {'line': line, 'pong': pong}


def _trend(done):
    """완료된 줄만 (퐁당 제외) 최근 HEIGHT_TREND_LINES개. steps = 최신 줄부터 거꾸로 같은 방향이 이어진 횟수."""
    lines = [r['length'] for r in done if r['length'] >= 2][-HEIGHT_TREND_LINES:]
    if len(lines) < 2:
        return {'kind': None, 'label': '줄 부족', 'steps': 0, 'lengths': lines}
    last, prev = lines[-1], lines[-2]
    kind = 'up' if last > prev else 'down' if last < prev else 'flat'
    steps = 0
    for i in range(len(lines) - 1, 0, -1):
        a, b = lines[i - 1], lines[i]
        if (kind == 'up' and b > a) or (kind == 'down' and b < a) or (kind == 'flat' and b == a):
            steps += 1
        else:
            break
    word = {'up': '길어짐', 'down': '짧아짐', 'flat': '같은 높이'}[kind]
    label = f'{steps + 1}줄 연속 {word}' if steps >= 2 else f'직전 줄보다 {word}'
    return {'kind': kind, 'label': label, 'steps': steps, 'lengths': lines}


def run_heights(flow):
    """[(회차, 값)] (오름차순) → 줄 높이 요약. heights 는 최신순."""
    all_runs = runs(flow)
    if not all_runs:
        return None
    current = all_runs[-1]
    done = all_runs[:-1]
    prev_line = next((r['length'] for r in reversed(done) if r['length'] >= 2), None)
    return {
        'heights': [
            {'length': r['length'], 'value': r['value'], 'start': r['start'], 'end': r['end'],
             'open': i == 0}
            for i, r in enumerate(reversed(all_runs[-HEIGHT_SEND_RUNS:]))
        ],
        'current': {'value': current['value'], 'length': current['length'], 'prev_line': prev_line},
        'phase': _phase(done),
        'streak': _streaks(all_runs),
        'trend': _trend(done),
    }
