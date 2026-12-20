"""[사용자 규칙] 조합전환이 켜져 있고 사망 조합이 N개 이상이면 '추천대로 교체'를 자동으로 (10분에 한 번까지)."""
import time

_auto_swap = {'at': 0.0}   # 마지막 자동 교체 시각


def check(ox, nxt):
    """[사용자 규칙] 조합전환이 켜져 있고 사망 조합이 N개 이상이면 '추천대로 교체'를 자동으로.
    다음 계산부터 새 조합이 쓰인다 (여기서 다시 계산하진 않음). 텔레그램·배팅 로그에 남김."""
    from services.prediction import rules as _r
    if not (_r.on('r_flip') and _r.on('r_flip_swap')):
        return
    dead = len(ox.get('daily_retired') or [])
    if dead < _r.num('flip_swap_n') or time.time() - _auto_swap['at'] < 600:
        return
    from services.prediction import daily_combo, flow_report, receiver
    from services.prediction.mood_alerts import chop_state
    rep = flow_report.build(ox)
    reco = flow_report.recommend(rep, chop_state(ox)[0])
    daily_combo.request_repick(reco['kind'], reco=dict(reco, auto=True))
    _auto_swap['at'] = time.time()
    name = {'normal': '정상', 'lose': '연패', 'pong': '퐁당'}.get(reco['kind'], '정상')
    msg = f"♻️ 조합전환 자동 교체: 사망 {dead}개 → {name} 분석기로 교체 ({reco['why']})"
    receiver._events.append(msg)   # 텔레그램으로 (리시버 알림과 같이 감)
    try:
        from services import bet_log
        bet_log.add_event(msg, nxt or 0)
    except Exception as e:
        print(f'[auto_swap] 기록 오류: {e}')
