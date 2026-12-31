"""[사용자 규칙] 조합전환이 켜져 있고 사망 조합이 N개 이상이면 '추천대로 교체'를 자동으로 (10분에 한 번까지)."""
import threading
import time

_auto_swap = {'at': 0.0}   # 마지막 자동 교체 시각
_swap_lock = threading.Lock()   # 계산이 동시에 여러 번 돌 때 교체가 겹쳐 5번씩 일어나던 문제 막기


def apply_recv(reco, nxt):
    """[사용자 규칙] 자동 교체면 리시버도 추천대로 맞추고, 조합 %가 중간으로 들어올 때까지 그대로 유지."""
    from services.prediction import receiver, rules as _r
    if receiver.get().get('pickoff'):
        return
    # [사용자 요청] 조합전환·모양 전환을 다 꺼 두고 리시버를 직접 고정했으면 자동 교체가 리시버를 건드리지 않음
    if not (_r.on('r_flip') or _r.on('r_shape')) or _r.on('r_arrow'):
        return   # 화살표 전환이 켜져 있으면 리시버는 화살표가 정함
    receiver.set_on(reco.get('recv') == 'on', nxt or None)
    receiver.set_flip_hold(True)


def arrow_kind(reco):
    """[사용자 규칙] 화살표 전환을 쓸 때는 연패·퐁당 분석기를 가져오지 않는다 (화살표는 정상 분석기에서만 돎)."""
    from services.prediction import rules as _r
    if reco.get('kind') in ('lose', 'pong'):
        old = {'lose': '연패', 'pong': '퐁당'}[reco['kind']]
        if _r.on('r_arrow'):
            return dict(reco, kind='normal', why=f"{reco.get('why', '')} · 화살표 사용 중이라 {old} 대신 정상".strip(' ·'))
        # [사용자 규칙 2026-12-27] 화살표를 끄고 리시버를 직접 고정해도 연패·퐁당 분석기는 안 가져온다
        #   (12-27 16:59·17:43 연패 분석기 자동 선택 + 리시버 고정이 겹쳐 9연속 실패 → 다운)
        if not (_r.on('r_flip') or _r.on('r_shape')):
            return dict(reco, kind='normal', why=f"{reco.get('why', '')} · 리시버 직접 고정 중이라 {old} 대신 정상".strip(' ·'))
    return reco


def recv_text(reco):
    """자동 교체 알림의 리시버 부분: 실제로 어떻게 되는지 그대로 (추천만 적고 안 바꾸던 문제)."""
    from services.prediction import rules as _r
    if reco.get('kind') in ('lose', 'pong'):
        return '리시버 고정 ' + ('ON' if _r.on('r_lose_recv') else 'OFF (정상 픽)')
    if _r.on('r_arrow'):
        return '리시버는 화살표가 정함'
    if not (_r.on('r_flip') or _r.on('r_shape')):
        return '리시버 그대로'
    return '리시버 ' + ('ON' if reco.get('recv') == 'on' else 'OFF')


def auto_options(ox, nxt):
    """[사용자 규칙] 자동 교체면 옵션도 상황에 맞춰 자동으로 바꾼다 (바뀐 것만)."""
    try:
        from services.prediction import option_reco
        return option_reco.apply(option_reco.build(ox, nxt))
    except Exception as e:
        print(f'[auto_swap] 옵션 자동 조정 오류: {e}')
        return []


def _opt_text(done):
    return ', '.join(f"{c.get('label')} {c.get('text')}" for c in done)


def martin_busy():
    """[사용자 규칙 2026-12-22] 마틴 중이면 분석기를 바꾸지 않는다.
    마틴 중 = 한 번이라도 지고 이어서 거는 중(마틴 단계 1 이상).
    (처음 금액 배팅이 걸려 있는 것만으로는 마틴 중으로 안 봄 — 봇이 거의 매판 걸어서 교체가 계속 밀리던 문제)"""
    try:
        from services import remote_desk
        d = remote_desk.public() or {}
    except Exception:
        return False, 0
    step = int(d.get('martinStep') or 0)
    return step > 0, step


_martin_wait = {'logged': 0.0}


def _already_bet(nxt):
    """[2026-12-31] 봇이 이 블록에 이미 걸었으면 교체를 다음 블록으로 미룬다 (건 뒤에 채굴기가 바뀌면 기록·신호가 실제 채굴과 어긋남)."""
    try:
        from services import bet_log
        return bool(nxt and bet_log.placed(nxt))
    except Exception:
        return False


def _wait_martin(kind, nxt):
    """마틴 중이면 True (교체 미룸). 기록은 5분에 한 번만."""
    from services.prediction import rules as _r
    if not _r.on('c_swap_martin_wait'):
        return False
    busy, step = martin_busy()
    if not busy:
        return False
    if time.time() - _martin_wait['logged'] > 300:
        _martin_wait['logged'] = time.time()
        msg = f"⏸ {kind} 교체할 때가 됐지만 마틴 중이라 미룸 ({step}연패 중 · 마틴 끝나면 바로 교체)"
        try:
            from services import bet_log
            bet_log.add_event(msg, nxt or 0)
        except Exception as e:
            print(f'[auto_swap] 기록 오류: {e}')
    return True


def check(ox, nxt):
    if not _swap_lock.acquire(blocking=False):
        return
    try:
        return _check(ox, nxt)
    finally:
        _swap_lock.release()


def _check(ox, nxt):
    """[사용자 규칙] 조합전환이 켜져 있고 사망 조합이 N개 이상이면 '추천대로 교체'를 자동으로.
    다음 계산부터 새 조합이 쓰인다 (여기서 다시 계산하진 않음). 텔레그램·배팅 로그에 남김."""
    from services.prediction import rules as _r
    # [사용자 요청 2026-12-21] 조합전환과 상관없이 사망 N개면 자동 교체
    if not _r.on('r_flip_swap'):
        return
    dead = len(ox.get('daily_retired') or [])
    if dead < _r.num('flip_swap_n') or time.time() - _auto_swap['at'] < 600:
        return
    if _already_bet(nxt) or _wait_martin('사망 자동', nxt):
        return
    from services.prediction import daily_combo, flow_report, receiver
    from services.prediction.mood_alerts import chop_state
    rep = flow_report.build(ox)
    reco = arrow_kind(flow_report.recommend(rep, chop_state(ox)[0]))
    opts = auto_options(ox, nxt)
    daily_combo.request_repick(reco['kind'], reco=dict(reco, auto=True, options=opts))
    apply_recv(reco, nxt)
    _auto_swap['at'] = time.time()
    name = {'normal': '정상', 'lose': '연패', 'pong': '퐁당'}.get(reco['kind'], '정상')
    msg = (f"♻️ 사망 자동 교체: 사망 {dead}개 → {name} 분석기 · {recv_text(reco)} ({reco['why']})"
           + (f" · 옵션: {_opt_text(opts)}" if opts else ''))
    receiver._events.append(msg)   # 텔레그램으로 (리시버 알림과 같이 감)
    try:
        from services import bet_log
        bet_log.add_event(msg, nxt or 0)
    except Exception as e:
        print(f'[auto_swap] 기록 오류: {e}')


def _parse(at):
    from datetime import datetime
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d %H:%M'):
        try:
            return datetime.strptime(str(at), fmt)
        except (TypeError, ValueError):
            continue
    return None


def timed_due(last_at, now, minutes):
    """[사용자 규칙] 마지막 교체(버튼·자동·코드 어느 것이든)에서 minutes 분이 지났나."""
    last = _parse(last_at)
    if last is None:
        return True
    return (now - last).total_seconds() >= int(minutes) * 60


def check_timed(ox, nxt, now=None):
    if not _swap_lock.acquire(blocking=False):
        return None
    try:
        return _check_timed(ox, nxt, now)
    finally:
        _swap_lock.release()


def _check_timed(ox, nxt, now=None):
    """[사용자 규칙] N분마다 전체 분석기 자동 교체 (추천대로: 흐름 보고 정상·연패·퐁당 중 고름).
    마지막 교체 시각에서 N분이 지나야 함 → 중간에 손으로 바꾸면 그때부터 다시 N분."""
    from services.prediction import rules as _r
    if not _r.on('c_timed_swap'):
        return None
    from datetime import datetime
    from services.prediction import daily_combo, flow_report, receiver
    from services.prediction.mood_alerts import chop_state
    now = now or datetime.now(daily_combo.KST).replace(tzinfo=None)
    last_at, _kind = daily_combo.current_repick()
    mins = _r.num('timed_swap_min')
    if not timed_due(last_at, now, mins) or time.time() - _auto_swap['at'] < 120:
        return None
    if _already_bet(nxt) or _wait_martin(f'{mins}분 자동', nxt):
        return None
    rep = flow_report.build(ox)
    if not rep.get('blocks'):
        return None
    # [사용자 요청] 시간이 됐어도 지금 분석기가 잘 되고 있으면 미룸 (나빠지면 그때 바로 교체)
    if _r.on('c_timed_keep'):
        keep, kwhy = flow_report.keep_current(rep.get('current'), _r.num('timed_keep_max'))
        if keep:
            if _auto_swap.get('deferred') != ox.get('daily_since'):
                _auto_swap['deferred'] = ox.get('daily_since')
                msg = f"⏸ {mins}분 됐지만 지금 분석기가 잘 되는 중이라 교체 미룸 ({kwhy})"
                receiver._events.append(msg)
                try:
                    from services import bet_log
                    bet_log.add_event(msg, nxt or 0)
                except Exception as e:
                    print(f'[auto_swap] 기록 오류: {e}')
            return None
    reco = arrow_kind(flow_report.recommend(rep, chop_state(ox)[0]))
    if _r.on('c_timed_keep'):
        reco = dict(reco, why=f"{reco['why']} · 교체 이유: {flow_report.keep_current(rep.get('current'), _r.num('timed_keep_max'))[1]}")
    opts = auto_options(ox, nxt)
    daily_combo.request_repick(reco['kind'], reco=dict(reco, auto=True, timed=True, options=opts))
    apply_recv(reco, nxt)
    _auto_swap['at'] = time.time()
    name = {'normal': '정상', 'lose': '연패', 'pong': '퐁당'}.get(reco['kind'], '정상')
    msg = (f"⏱ {mins}분 자동 교체: {name} 분석기 · {recv_text(reco)} ({reco['why']})"
           + (f" · 옵션: {_opt_text(opts)}" if opts else ''))
    receiver._events.append(msg)
    try:
        from services import bet_log
        bet_log.add_event(msg, nxt or 0)
    except Exception as e:
        print(f'[auto_swap] 기록 오류: {e}')
    return reco
