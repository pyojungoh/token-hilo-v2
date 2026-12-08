"""흐름 기억 픽 (AI 개입용). past = 대상 회차 이전 판정 기록 (오래된 → 최신), 항목마다 shape_key·act_dir·hit·skip.
- lose_streak: 메인 픽 연패 수 (참여 회차만, 쉰 회차는 건너뜀 — 화면 연승/연패와 같은 방식)
- 같은 모양(key) 다음에 실제로 이어졌는지/꺾였는지 센다. REVIEW_STREAK 연패 구간 안의 회차(복기 기억)는 REVIEW_LESSON_WEIGHT 배.
- 표본이 REVIEW_MEMORY_MIN_N 보다 적으면 흐름대로: 줄 진행 중이면 유지, 아니면 꺾임."""
from config import REVIEW_ANALYZE_STREAK, REVIEW_LESSON_WEIGHT, REVIEW_MEMORY_MIN_N, REVIEW_STREAK, CYCLE_MIN_LOSSES
from services.prediction.context import opposite

DIR_TEXT = {'same': '이어짐', 'flip': '꺾임'}


def _hit(p):
    """조커는 패. 예전 기록에 hit 이 비어 있어도 같게 본다."""
    if p.get('skip'):
        return None
    if p.get('actual') == 'JOKER':
        return False
    return p.get('hit')


def _played(past):
    out = []
    for p in past:
        hit = _hit(p)
        if hit is None:
            continue
        out.append({**p, 'hit': hit})
    return out


def lose_streak(past):
    n = 0
    for p in reversed(_played(past)):
        if p['hit']:
            break
        n += 1
    return n


def win_gap_cycles(past, min_losses=None):
    """연패 다음 한 번 승이 끝에서 몇 번 반복되는지. 진행 중인 연패는 빼고 센다."""
    if min_losses is None:
        min_losses = CYCLE_MIN_LOSSES
    seq = [bool(p['hit']) for p in _played(past)]
    while seq and not seq[-1]:
        seq.pop()
    n = 0
    i = len(seq) - 1
    while i >= 0 and seq[i]:
        losses = 0
        j = i - 1
        while j >= 0 and not seq[j]:
            losses += 1
            j -= 1
        if losses < min_losses:
            break
        n += 1
        i = j
    return n


def lesson_items(past):
    """REVIEW_STREAK 연패 이상 구간에 속한 회차 (복기 기억)."""
    out, cur = [], []
    for p in _played(past):
        if p['hit']:
            if len(cur) >= REVIEW_STREAK:
                out.extend(cur)
            cur = []
        else:
            cur.append(p)
    if len(cur) >= REVIEW_STREAK:
        out.extend(cur)
    return out


def _count(items, key):
    same = sum(1 for p in items if p.get('shape_key') == key and p.get('act_dir') == 'same')
    flip = sum(1 for p in items if p.get('shape_key') == key and p.get('act_dir') == 'flip')
    return same, flip


def decide(shape, last_color, past, streak):
    hist_same, hist_flip = _count(past, shape['key'])
    les_same, les_flip = _count(lesson_items(past), shape['key'])
    same = hist_same + REVIEW_LESSON_WEIGHT * les_same
    flip = hist_flip + REVIEW_LESSON_WEIGHT * les_flip
    if hist_same + hist_flip >= REVIEW_MEMORY_MIN_N and same != flip:
        d = 'same' if same > flip else 'flip'
        basis = 'memory'
        reason = (f"같은 모양 과거 {hist_same + hist_flip}회: 이어짐 {hist_same} · 꺾임 {hist_flip}"
                  f"{f' + 연패 기억 이어짐 {les_same} · 꺾임 {les_flip}' if les_same + les_flip else ''} → {DIR_TEXT[d]}")
    else:
        d = 'same' if shape['cur_run'] >= 2 else 'flip'
        basis = 'flow'
        reason = (f"같은 모양 표본 부족({hist_same + hist_flip}회) → 흐름대로: "
                  f"{'줄 진행 중이라 유지' if d == 'same' else '퐁당/줄 끝이라 꺾임'}")
    return {'pick': last_color if d == 'same' else opposite(last_color), 'dir': d, 'basis': basis, 'streak': streak,
            'hist': [hist_same, hist_flip], 'lesson': [les_same, les_flip], 'reason': reason}


def streak_response(streak, research_color, intervene):
    """5연패 이상이면 픽을 바꾼다. 지금 조건에 맞는 연구 규칙이 있으면 그 색, 없으면 흐름 기억 색."""
    if (streak or 0) < REVIEW_ANALYZE_STREAK:
        return None
    if research_color in ('RED', 'BLACK'):
        return {'pick': research_color, 'method': 'research', 'streak': streak,
                'reason': f'{streak}연패 대응: 지금 조건에 맞는 연구 규칙'}
    if intervene and intervene.get('pick') in ('RED', 'BLACK'):
        return {'pick': intervene['pick'], 'method': 'intervene', 'streak': streak,
                'reason': intervene.get('reason') or f'{streak}연패 대응: 같은 모양의 과거 결과'}
    return None
