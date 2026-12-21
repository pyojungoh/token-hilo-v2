"""[사용자 규칙] 조합% 기준 자동 조정 (조합전환에 붙음):
최근 1000판으로 켜는 %·끄는 % 조합을 다시 계산해 보고(flip_tune), 지금 값보다
5연패+ 가 100번당 GAIN 이상 확실히 줄고 최장 연패도 늘지 않을 때만 바꾼다.
한 번 바꾸면 HOLD 분 동안은 그대로. 계산은 CHECK 분에 한 번만 (서버 부담 줄이기).
지난 흐름 기준이지 예측이 아님 — 바꿀 때마다 텔레그램·배팅 로그에 남겨 실제로 나아지는지 본다."""
import time

GAIN = 0.3        # 5연패+ 100번당 이만큼 이상 줄어야 바꿈
CHECK = 10 * 60   # 계산 간격(초)
_st = {'checked': 0.0, 'changed': 0.0, 'last': None}


def decide(res, now, changed_at, hold_min, gain=GAIN):
    """res: flip_tune.analyze 결과. → (on%, off%, 설명) 또는 None."""
    if not res or not res.get('ok'):
        return None
    if now - changed_at < hold_min * 60:
        return None
    best, cur = res.get('best') or {}, res.get('current') or {}
    if not best or not cur:
        return None
    if (best.get('on'), best.get('off')) == (cur.get('on'), cur.get('off')):
        return None
    if best.get('l5', 99) > cur.get('l5', 0) - gain:
        return None
    if best.get('max', 99) > cur.get('max', 0):
        return None
    why = (f"조합 % {cur['on']}/{cur['off']} → {best['on']}/{best['off']} "
           f"(최근 {res.get('rounds')}판: 5연패+ {cur['l5']} → {best['l5']}/100번, 최장 {cur['max']} → {best['max']})")
    return best['on'], best['off'], why


def check(ox, nxt):
    from services.prediction import rules as _r
    if not (_r.on('r_flip') and _r.on('r_flip_auto')):
        return None
    now = time.time()
    if now - _st['checked'] < CHECK:
        return None
    _st['checked'] = now
    from services.prediction import flip_tune, receiver
    res = flip_tune.analyze(ox, _r.num('flip_on') / 100, _r.num('flip_off') / 100)
    d = decide(res, now, _st['changed'], _r.num('flip_auto_hold'))
    if not d:
        return None
    lo, hi, why = d
    _r.set_rules({'flip_on': int(lo), 'flip_off': int(hi)})
    _st['changed'] = now
    _st['last'] = why
    msg = f'🎚 조합 % 자동 조정: {why}'
    receiver._events.append(msg)
    try:
        from services import bet_log
        bet_log.add_event(msg, nxt or 0)
    except Exception as e:
        print(f'[flip_auto] 기록 오류: {e}')
    return d
