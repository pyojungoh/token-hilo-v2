"""[사용자 규칙] 분석기 바꿀 때 옵션도 지금 상황에 맞춰 추천 (바꿔야 할 것만).
버튼 교체 → 팝업에 추천만 보여 주고 '이렇게 셋팅' 버튼으로 적용.
자동 교체 → 옵션까지 자동으로 적용. 지난 흐름 기준이지 예측이 아님."""

LABEL_EXTRA = {'chop_rest': '구간쉼 (쉬는 구간 자동 쉼)', 'sentry': '승률감지', 'flip': '조합 %'}


def _cur(rules, sentry):
    st = sentry.get()
    return {**{k: rules.on(k) for k in rules.SPEC}, 'chop_rest': bool(st.get('chop_rest')),
            'sentry': bool(st.get('on')), 'flip': (rules.num('flip_on'), rules.num('flip_off'))}


def plan(cur, info):
    """cur: 지금 값, info: 상황 숫자 → 바꿀 것 [{'key','to','why'}] (순수 함수, 테스트용)."""
    out = []

    def want(key, to, why):
        if cur.get(key) != to:
            out.append({'key': key, 'to': to, 'why': why})
    flip = cur.get('r_flip')
    # 구간쉼: 최근 1시간 정상·리시버 둘 다 4연패+ 3번 이상이거나 지금 쉬는 구간이면 ON, 둘 다 1번 이하면 OFF
    nl, rl = info.get('n_lose4', 0), info.get('r_lose4', 0)
    if info.get('chop') or (nl >= 3 and rl >= 3):
        want('chop_rest', True, f"쉬는 구간{' 진행 중' if info.get('chop') else ''} · 최근 1시간 4연패+ 정상 {nl}번·리시버 {rl}번")
    elif nl <= 1 and rl <= 1:
        want('chop_rest', False, f'최근 1시간 4연패+ 정상 {nl}번·리시버 {rl}번으로 잠잠함 → 쉬지 않고 걸기')
    if flip:
        sc, k = info.get('shake', 0), info.get('shake_k', 3)
        if sc >= k:
            want('r_flip_shake', True, f'최근 30판 조합전환 {sc}번 → 흔들리는 중')
        elif sc == 0:
            want('r_flip_shake', False, '최근 30판 조합전환 0번 → 안 흔들림')
        if (info.get('long_pct') or 0) >= 15:
            want('r_flip_line', True, f"최근 1시간 긴 줄(5장+) {info.get('long_pct')}% → 긴 줄이면 정상")
        want('r_flip_swap', True, '30분이 되기 전에 사망이 쌓이면 바로 교체')
        if cur.get('sentry'):
            want('sentry', False, '조합전환과 겹침')
        best = info.get('flip_best')
        if best and tuple(best[:2]) != tuple(cur.get('flip') or ()):
            out.append({'key': 'flip', 'to': list(best[:2]), 'why': best[2]})
    return out


def build(ox, nxt=None):
    from services.prediction import rules, sentry, receiver, flow_report, flip_tune, flip_auto
    from services.prediction.mood_alerts import chop_state
    cur = _cur(rules, sentry)
    rep = flow_report.build(ox)
    b0 = (rep.get('blocks') or [{}])[0]
    gl = ox.get('gids') or []
    nxt = nxt or ((gl[-1] + 1) if gl else 0)
    info = {'chop': bool(chop_state(ox)[0]),
            'n_lose4': (b0.get('normal') or {}).get('lose4') or 0,
            'r_lose4': (b0.get('recv') or {}).get('lose4') or 0,
            'shake': receiver.flip_count(nxt, rules.num('shake_n')) if nxt else 0,
            'shake_k': rules.num('shake_k'), 'long_pct': b0.get('long_pct')}
    try:
        res = flip_tune.analyze(ox, rules.num('flip_on') / 100, rules.num('flip_off') / 100)
        info['flip_best'] = flip_auto.decide(res, 10 ** 12, 0, 0)
    except Exception as e:
        print(f'[option_reco] 조합 % 계산 오류: {e}')
    ch = plan(cur, info)
    for c in ch:
        c['label'] = LABEL_EXTRA.get(c['key']) or rules.label(c['key'])
        c['text'] = (f"{c['to'][0]} / {c['to'][1]}" if c['key'] == 'flip'
                     else ('ON' if c['to'] else 'OFF'))
    return ch


def apply(changes):
    """추천 목록을 적용. 적용한 것만 돌려준다."""
    from services.prediction import rules, sentry
    done, patch = [], {}
    for c in changes or []:
        k, to = c.get('key'), c.get('to')
        if k == 'chop_rest':
            sentry.set_chop_rest(bool(to))
        elif k == 'sentry':
            sentry.set_on(bool(to))
        elif k == 'flip' and isinstance(to, (list, tuple)) and len(to) == 2:
            patch.update(flip_on=int(to[0]), flip_off=int(to[1]))
        elif k in rules.SPEC:
            patch[k] = bool(to)
        else:
            continue
        done.append(c)
    if patch:
        rules.set_rules(patch)
    return done
