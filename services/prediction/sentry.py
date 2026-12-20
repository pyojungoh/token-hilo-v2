"""승률감지: 조합 승률(mood.combo_w = 화면 위 '조합' %)을 보고 종합 픽을 멈췄다가 다시 켠다.

[사용자 규칙]
  리시버 ON : 조합 승률이 55% 넘으면 → 지금 마틴(직전 배팅이 졌으면 승 나올 때까지)만 마저 하고 멈춤.
              55% 이하로 내려오면 다시 픽.
  리시버 OFF: 조합 승률이 45% 이하면 → 지금 마틴만 마저 하고 멈춤. 45% 넘게 올라오면 다시 픽.
  '마저 하기' = 직전에 실제로 떴던 종합 픽이 졌으면(조커 포함) 승이 나올 때까지 계속, 이겼으면 바로 멈춤.
상태는 서버 파일에 저장 (폰·PC·배팅 컴퓨터가 같은 픽을 받게)."""
import json
import os
import threading

from config import DATA_DIR

FILE = os.path.join(DATA_DIR, 'sentry.json')
RECV_STOP = 0.55   # 리시버 ON: 이 초과면 멈춤 (기본값, 화면 메뉴>설정에서 바꿈)
NORM_STOP = 0.45   # 리시버 OFF: 이 이하면 멈춤 (기본값)
_lock = threading.Lock()
_st = {'on': False, 'state': 'run', 'recv_stop': RECV_STOP, 'norm_stop': NORM_STOP,   # state: run | finish | stop
       'chop_rest': False}   # 쉬는 구간(정상·리시버 둘 다 4연패+)이면 자동으로 쉼


def _load():
    try:
        with open(FILE, encoding='utf-8') as f:
            d = json.load(f)
        if isinstance(d, dict):
            _st.update({k: d[k] for k in _st if k in d})
    except (OSError, ValueError):
        pass


_load()


def _save():
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        tmp = FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(_st, f)
        os.replace(tmp, FILE)
    except OSError as e:
        print(f'[sentry] 저장 실패: {e}')


def get():
    with _lock:
        return dict(_st)


def set_chop_rest(on):
    with _lock:
        _st['chop_rest'] = bool(on)
        _save()
        return dict(_st)


def set_on(on):
    with _lock:
        _st.update(on=bool(on), state='run')
        _save()
        return dict(_st)


def set_levels(recv_stop=None, norm_stop=None):
    """멈춤 기준(%) 바꾸기: 30~70 사이 정수 퍼센트."""
    with _lock:
        for key, v in (('recv_stop', recv_stop), ('norm_stop', norm_stop)):
            if v is None:
                continue
            try:
                n = int(round(float(v)))
            except (TypeError, ValueError):
                continue
            _st[key] = max(30, min(70, n)) / 100
        _save()
        return dict(_st)


def _lv():
    return float(_st.get('recv_stop') or RECV_STOP), float(_st.get('norm_stop') or NORM_STOP)


def bad(rate, recv_on):
    """지금 조합 승률이 '멈춤' 쪽인가. 승률을 모르면 None."""
    if rate is None:
        return None
    rs, ns = _lv()
    return rate > rs if recv_on else rate <= ns


def step(rate, recv_on, last_bet):
    """매 계산마다: 상태를 바꾸고 (픽을 내도 되는가, 바뀐 것 설명 또는 None) 을 돌려준다.
    last_bet: 직전에 실제로 떴던 종합 픽의 결과 'O' | 'X' | None(아직 없음)."""
    with _lock:
        if not _st['on']:
            return True, None
        b = bad(rate, recv_on)
        s0 = s = _st['state']
        if b is None:
            pass
        elif not b:
            s = 'run'
        elif s == 'run':
            s = 'finish' if last_bet == 'X' else 'stop'
        elif s == 'finish' and last_bet == 'O':
            s = 'stop'
        ev = None
        if s != s0:
            _st['state'] = s
            _save()
            p = '-' if rate is None else f'{round(rate * 100)}%'
            ev = {'run': f'▶️ 승률감지: 조합 {p} → 픽 다시 켬',
                  'finish': f'⏳ 승률감지: 조합 {p} → 이번 마틴 승 나오면 멈춤',
                  'stop': f'⏸ 승률감지: 조합 {p} → 픽 멈춤'}[s]
        return s != 'stop', ev


def describe(rate, recv_on):
    """픽 칸에 띄울 짧은 설명."""
    with _lock:
        on, s = _st['on'], _st['state']
        rs, ns = _lv()
    if not on:
        return ''
    p = '-' if rate is None else f'{round(rate * 100)}%'
    if recv_on:
        line = f'{round(rs * 100)}% 넘으면 멈춤' if s == 'run' else f'{round(rs * 100)}% 이하면 다시'
    else:
        line = f'{round(ns * 100)}% 이하면 멈춤' if s == 'run' else f'{round(ns * 100)}% 넘으면 다시'
    if s == 'stop':
        return f'승률감지 멈춤 · 조합 {p} ({line})'
    if s == 'finish':
        return f'승률감지 · 조합 {p} · 이번 마틴 승 나오면 멈춤'
    return f'승률감지 켬 · 조합 {p} ({line})'
