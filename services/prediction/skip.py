"""쉬기 판단.
1) 참여 연패가 SKIP_BREATH_AT 이상이면 그 연패에서 한 판만 쉰다. 같은 방식으로 연패를 이어가지 않기 위해서다.
2) 지휘가 모은 색의 자리 최근 성적이 ORCHESTRA_SKIP_LO 이상 ORCHESTRA_SKIP_HI 미만이면 쉼.
확신 하위·보류 과다는 그 판이 더 맞아서 쉼 조건이 아니다.
연속 SKIP_MAX_STREAK 회를 이미 쉬었거나 최근 SKIP_WINDOW 중 쉰 비율이 SKIP_MAX_SHARE 이상이면 참여한다.
past 항목: {'skip': bool, 'hit': bool} (대상 회차 이전, 오래된 → 최신)."""
from config import (
    ORCHESTRA_SKIP_HI, ORCHESTRA_SKIP_LO, SKIP_BREATH_AT, SKIP_ENABLED, SKIP_MAX_SHARE, SKIP_MAX_STREAK, SKIP_WINDOW,
)


def _heat(orchestra):
    """지휘가 모은 색을 낸 자리들의 최근 성적 평균. 쉼 구간이면 이유 문장."""
    if not orchestra or orchestra.get('pick') not in ('RED', 'BLACK'):
        return None
    agree = [s for s in orchestra.get('seats') or []
             if s.get('color') == orchestra['pick'] and isinstance(s.get('rate'), (int, float))]
    if len(agree) < 2:
        return None
    avg = sum(s['rate'] for s in agree) / len(agree)
    if not (ORCHESTRA_SKIP_LO <= avg < ORCHESTRA_SKIP_HI):
        return None
    lo, hi, pct = round(ORCHESTRA_SKIP_LO * 100), round(ORCHESTRA_SKIP_HI * 100), round(avg * 100)
    return f'지휘가 모은 색, 자리 최근 성적 {pct}% ({len(agree)}자리). {lo}~{hi}% 구간이라 쉼'


def _breath(past):
    """이번 연패에서 아직 한 판도 쉬지 않았고, 참여 연패가 기준 이상이면 이유 문장."""
    streak = 0
    breathed = False
    for p in reversed(past or []):
        if p.get('skip'):
            breathed = True
            continue
        if p.get('hit') is True:
            break
        if p.get('hit') is False:
            streak += 1
    if streak >= SKIP_BREATH_AT and not breathed:
        return f'{streak}연패 뒤 한 판 쉼. 같은 방식으로 연패를 이어가지 않음'
    return None


def decide(votes, adaptive, confidence, past, orchestra=None):
    on_time = [v for v in (votes or []) if not v.get('late')]
    abstain = sum(1 for v in on_time if not v.get('color'))
    reasons = []
    heat = _heat(orchestra)
    breath = _breath(past)
    if breath:
        reasons.append(breath)
    if heat:
        reasons.append(heat)
    recent = past[-SKIP_WINDOW:]
    skipped = sum(1 for p in recent if p.get('skip'))
    streak = 0
    for p in reversed(past):
        if not p.get('skip'):
            break
        streak += 1
    out = {'skip': False, 'reasons': reasons, 'abstain': abstain, 'total': len(on_time),
           'recent_skips': skipped, 'recent_n': len(recent), 'streak': streak, 'note': None}
    if not SKIP_ENABLED or not reasons:
        return out
    if streak >= SKIP_MAX_STREAK:
        out['note'] = f'{streak}회 연속 쉬어서 이번엔 참여'
    elif recent and skipped / len(recent) >= SKIP_MAX_SHARE:
        out['note'] = f'최근 {len(recent)}회 중 {skipped}회 쉬어서 이번엔 참여'
    else:
        out['skip'] = True
    return out
