"""쉬기 판단.
1위·2위 방식의 최근 점수 차이가 SKIP_GAP 미만이면 좁음, 아니면 넓음.
그 묶음의 이전 판만 모아, 표본이 SKIP_MIN_N 이상이고 적중률이 SKIP_MAX_RATE 미만이면 쉼.
다음 판에서 다시 세어 기준을 넘으면 참여한다.
연패 횟수, 확신 등급, 보류 비율로는 쉬지 않는다.
past 항목: {'method_gap': float|None, 'hit': bool, 'skip': bool, 'sim': bool} (대상 회차 이전, 오래된 → 최신).
서버가 꺼져 있던 재현 판은 세지 않는다."""
from config import SKIP_ENABLED, SKIP_GAP, SKIP_MAX_RATE, SKIP_MIN_N, SKIP_WINDOW


def gap_of(scores):
    """방식별 최근 점수 중 1위와 2위의 차이. 점수가 둘 미만이면 None."""
    ps = sorted(
        (b.get('p') for b in (scores or {}).values()
         if isinstance(b, dict) and isinstance(b.get('p'), (int, float))),
        reverse=True)
    if len(ps) < 2:
        return None
    return ps[0] - ps[1]


def bucket_of(gap):
    if not isinstance(gap, (int, float)):
        return None
    return 'close' if gap < SKIP_GAP else 'wide'


def decide(votes, adaptive, confidence, past, scores=None):
    on_time = [v for v in (votes or []) if not v.get('late')]
    abstain = sum(1 for v in on_time if not v.get('color'))
    gap = gap_of(scores)
    bucket = bucket_of(gap)
    same = [p for p in (past or [])
            if not p.get('sim') and bucket_of(p.get('method_gap')) == bucket and p.get('hit') in (True, False)]
    n = len(same)
    rate = sum(1 for p in same if p['hit']) / n if n else None
    recent = (past or [])[-SKIP_WINDOW:]
    skipped = sum(1 for p in recent if p.get('skip'))
    reasons = []
    note = None
    skip = False
    if SKIP_ENABLED and bucket and n >= SKIP_MIN_N and rate < SKIP_MAX_RATE:
        skip = True
        label = '좁음' if bucket == 'close' else '넓음'
        reasons.append(
            f"1·2위 방식 점수차 {round(gap * 100, 1)}%p ({label}). "
            f"같은 묶음 과거 {n}판 적중 {round(rate * 100, 1)}%. {round(SKIP_MAX_RATE * 100)}% 미만이라 쉼")
    elif bucket and n < SKIP_MIN_N:
        note = f'같은 묶음 과거 {n}판. {SKIP_MIN_N}판이 안 되어 참여'
    return {'skip': skip, 'reasons': reasons, 'abstain': abstain, 'total': len(on_time),
            'recent_skips': skipped, 'recent_n': len(recent), 'streak': 0, 'note': note,
            'bucket': bucket, 'gap': gap, 'past_n': n, 'past_rate': rate}
