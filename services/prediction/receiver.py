"""리시버 모드: 켜면 종합 픽을 '오늘 조합 5개 전부(멈춤·사망도 다시 살려) 다수결'의 반대로 낸다.
상태는 서버 파일에 저장해서 폰·PC·배팅 컴퓨터가 같은 픽을 받는다.

자동 리시버 (auto=True 일 때, 결과가 나올 때마다 한 번 판단):
  승률은 '판당 1표 · 최근 20판 가중(최근일수록 무겁게)' = mood.ana_w(분석기 전체) / mood.combo_w(오늘 조합)
  ① 자동 ON  : 리시버 꺼짐 + 분석기·조합 둘 다 45% 이하 + 둘 다 100판보다 5%p 이상 떨어짐 + 사망 2개 이상
               (자동으로 끈 뒤/교체완료 뒤 10판 안에는 다시 켜지 않음)
  ② 변경 조건 : 리시버 켜짐 + 조합 45% 초과 + 분석기·조합 둘 다 올라가는 중(5판 전보다 높음)
  ③ 자동 OFF : 변경 조건에서 조합 50% 초과 + 둘 다 올라가는 중 → 리시버 끄고 종합 픽 OFF
               (조합만 오르고 분석기는 안 오르면 조건 아님. 변경 조건에서 조합이 45% 이하로 내려가면 ②로 돌아감)
  픽 OFF 는 사용자가 '교체완료' 버튼을 눌러야 풀린다 (release).

[사용자 규칙] 리시버를 쓰다가 끄면(수동 OFF·자동 OFF·교체완료) 그 다음 회차(reset_gid)부터
  오늘 조합의 사망·연패를 0에서 다시 센다 → 끈 직후 첫 픽에 5개 조합 전부 다시 쓴다.
  (2연패 제외·사망 규칙 자체는 그대로 계속 적용)"""
import json
import os
import threading
import time

from config import DATA_DIR

FILE = os.path.join(DATA_DIR, 'receiver.json')
_lock = threading.Lock()
_st = {'on': False, 'at': 0.0, 'gid': None,
       'auto': False, 'stage': 'idle', 'pickoff': False, 'cool_gid': 0, 'eval_gid': 0, 'hist': [],
       'reset_gid': 0, 'flip_hist': [], 'shake_until': 0,
       # [2026-12-31 20:55 발견] 아래 둘이 기본값에 없어서 _load 가 파일에서 안 읽어 왔다 → 서버가 다시 켜질 때마다(푸시·재시작)
       #   arrow_since 가 비어 '채굴기 바뀜'으로 잘못 보고 화살표 방향을 처음부터 다시 정함(20:24 배포: 차이 −10.4, 역방향 → 정방향으로 뒤집힘).
       #   기본값에 넣어 재시작 뒤에도 방향을 그대로 이어간다. flip_hold(전환 고정)도 같은 이유로 풀리고 있었다.
       'arrow_since': None, 'flip_hold': False, 'arrow_wait': None,
       # [2027-01-01 21:15 사용자 "내가 수동으로 똑같이 방향 바꿀 수도 있어야 해"] 손으로 버튼을 누른 자리: [[블록 번호, 역방향이냐], …] 최근 40개
       #   표마왕 규칙이 실전 방향을 잡을 때 이 블록들은 손으로 정한 방향이 먼저다. 파일에 저장해 서버가 다시 켜져도 이어진다.
       'man_log': []}
_events = []   # 텔레그램으로 보낼 자동 전환 알림

ON_MAX = 0.45      # 자동 ON: 분석기·조합 둘 다 이 이하
DROP = 0.05        # 자동 ON: 100판보다 이만큼 이상 떨어짐
CHANGE_OVER = 0.45  # 변경 조건: 조합이 이 초과
OFF_OVER = 0.50    # 자동 OFF: 조합이 이 초과
DEAD_MIN = 2       # 자동 ON: 사망 조합 수
RISE_BACK = 5      # '올라가는 중' = 5판 전보다 높음
COOL = 10          # 자동으로 끈 뒤/교체완료 뒤 이 판 수 안에는 다시 자동 ON 안 함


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
        print(f'[receiver] 저장 실패: {e}')


def get():
    with _lock:
        return {k: v for k, v in _st.items() if k not in ('hist', 'man_log')}


def set_on(on, gid=None):
    with _lock:
        if not on and _st['on']:
            _st['reset_gid'] = gid or ((_st.get('eval_gid') or 0) + 1)
        _st.update(on=bool(on), at=time.time(), gid=gid, stage='on' if on else 'idle')
        _st['flip_hold'] = False   # 손으로 바꾸면 자동 교체 유지 풀림 (자동 교체는 이 뒤에 다시 켬)
        _save()
        return {k: v for k, v in _st.items() if k != 'hist'}


def note_manual(gid, on):
    """손으로 역방향 버튼을 누른 자리를 적어 둔다(다음에 신호가 나갈 블록 번호 기준)."""
    try:
        g = int(gid or 0)
    except (TypeError, ValueError):
        g = 0
    if g <= 0:
        return
    with _lock:
        log = [x for x in (_st.get('man_log') or []) if isinstance(x, (list, tuple)) and len(x) == 2 and int(x[0]) != g]
        log.append([g, bool(on)])
        _st['man_log'] = log[-40:]
        _save()


def man_map():
    """손으로 바꾼 블록 → 방향(True=역방향)."""
    with _lock:
        out = {}
        for x in _st.get('man_log') or []:
            try:
                out[int(x[0])] = bool(x[1])
            except (TypeError, ValueError, IndexError):
                pass
        return out


def pyo_step(gid, want, why='', since=None, who='표마왕 규칙'):
    """[2027-01-01 21:15 사용자 "내가 만든 규칙을 적용시켜 · 화살표 ON 일 때 내 규칙이 들어가는 것"]
    표마왕 규칙이 정한 방향(want: True=역방향)으로 리시버를 맞춘다. 바뀌면 ('on'|'off', 글), 그대로면 None.
    화살표 전환(arrow_step)과 같은 방식으로 상태를 바꾼다(끌 때 reset_gid · 전환 횟수 표시). 픽 OFF 중엔 안 함."""
    if not gid:
        return None
    with _lock:
        if _st.get('pickoff'):
            return None
        dirty = False
        if since is not None and _st.get('arrow_since') != since:
            _st['arrow_since'] = since; dirty = True    # 규칙을 끄고 화살표로 돌아갈 때 '채굴기 바뀜'으로 잘못 보지 않게
        if _st.get('arrow_wait'):
            _st['arrow_wait'] = None; dirty = True
        want = bool(want)
        if want == bool(_st['on']):
            if dirty:
                _save()
            return None
        if want:
            _st.update(on=True, at=time.time(), gid=gid, stage='on')
            ev = ('on', f'◆ {who}: {why} → 리시버 ON (역방향)')
        else:
            _st['reset_gid'] = gid
            _st.update(on=False, at=time.time(), gid=gid, stage='idle')
            ev = ('off', f'◆ {who}: {why} → 리시버 OFF (정방향)')
        _flip_mark(gid)
        _save()
        return ev


def set_auto(on):
    with _lock:
        _st['auto'] = bool(on)
        if not on and not _st['on']:
            _st['stage'] = 'idle'
        _save()
        return {k: v for k, v in _st.items() if k != 'hist'}


def release(gid=None):
    """교체완료: 픽 OFF 를 풀고 정상 종합으로. 자동 리시버는 다시 대기."""
    with _lock:
        _st.update(pickoff=False, stage='idle', cool_gid=gid or _st.get('eval_gid') or 0, at=time.time(),
                   reset_gid=(gid or _st.get('eval_gid') or 0) + 1)
        _save()
        return {k: v for k, v in _st.items() if k != 'hist'}


def _flip_mark(gid):
    """조합전환으로 리시버를 바꾼 회차 기록 (흔들림 셈용, 최근 20개)."""
    h = _st.setdefault('flip_hist', [])
    h.append(gid)
    del h[:-20]


def set_shake_until(gid):
    """흔들림 쉼: 이 회차 전까지 쉼."""
    with _lock:
        _st['shake_until'] = int(gid)
        _save()


def shake_until():
    with _lock:
        return int(_st.get('shake_until') or 0)


def flip_count(gid, n):
    """gid 기준 최근 n판 안에 조합전환으로 바꾼 횟수."""
    with _lock:
        return sum(1 for g in (_st.get('flip_hist') or []) if 0 <= gid - g < n)


def flip_step(gid, rate, on_pct, off_pct, line=None):
    """[사용자 규칙] 조합% 자동 전환: rate ≤ on_pct 면 리시버 ON, ≥ off_pct 면 OFF, 그 사이는 그대로.
    픽 OFF(교체완료 기다림) 중엔 안 함. 바뀌면 ('on'|'off', 글) 을 돌려준다."""
    if not gid:
        return None
    with _lock:
        if _st.get('pickoff'):
            return None
        if line:   # 긴 줄 모드: 조합 %와 상관없이 정상
            if not _st['on']:
                return None
            _st['reset_gid'] = gid
            _st.update(on=False, at=time.time(), gid=gid, stage='idle')
            ev = ('off', f'🔄 조합전환: {line} → 리시버 OFF (정상)')
            _flip_mark(gid)
            _events.append(ev[1])
            _save()
            return ev
        if rate is None:
            return None
        # [사용자 규칙] 분석기 자동 교체 직후: 추천한 리시버 상태를 유지.
        # 조합 %가 한 번 중간(켜는 %와 끄는 % 사이)으로 들어온 뒤부터 다시 %대로 전환.
        if _st.get('flip_hold'):
            if on_pct < rate < off_pct:
                _st['flip_hold'] = False
                _save()
            return None
        p = f'{round(rate * 100)}%'
        if not _st['on'] and rate <= on_pct:
            _st.update(on=True, at=time.time(), gid=gid, stage='on')
            ev = ('on', f'🔄 조합% 자동 전환: 조합 {p} ≤ {round(on_pct * 100)}% → 리시버 ON')
        elif _st['on'] and rate >= off_pct:
            _st['reset_gid'] = gid   # 리시버 끈 다음 판부터 사망·연패 다시 셈 (규칙 켜져 있을 때 적용)
            _st.update(on=False, at=time.time(), gid=gid, stage='idle')
            ev = ('off', f'🔄 조합% 자동 전환: 조합 {p} ≥ {round(off_pct * 100)}% → 리시버 OFF')
        else:
            return None
        _flip_mark(gid)
        _events.append(ev[1])
        _save()
        return ev


def arrow_step(gid, cw, c100, th, since=None, hold=False):
    """[사용자 규칙] 조합 화살표 전환: 조합 %(20판 가중)가 100판 평균보다 th 넘게 낮으면(↘) 리시버 ON,
    th 넘게 높으면(↗) OFF, 그 사이는 그대로. 텔레그램엔 안 보냄(판마다 바뀔 수 있어서) — 배팅 로그에만."""
    if not gid or cw is None or c100 is None:
        return None
    with _lock:
        if _st.get('pickoff'):
            return None
        d = cw - c100
        pp = f'{round(cw * 100)}% (100판 {round(c100 * 100)}%)'
        # [사용자 요청] 분석기가 바뀌면 새 조합 기준으로 처음부터: ↘면 ON, 아니면 OFF
        if since is not None and _st.get('arrow_since') != since:
            _st['arrow_since'] = since
            want = d <= -th
            if want == bool(_st['on']):
                _save()
                return None
            if want:
                _st.update(on=True, at=time.time(), gid=gid, stage='on')
                ev = ('on', f'↘ 분석기 바뀜 · 새 조합 {pp} → 리시버 ON')
            else:
                _st['reset_gid'] = gid
                _st.update(on=False, at=time.time(), gid=gid, stage='idle')
                ev = ('off', f'분석기 바뀜 · 새 조합 {pp} → 리시버 OFF (정상)')
            _flip_mark(gid)
            _save()
            return ev
        due = 'on' if (not _st['on'] and d <= -th) else ('off' if (_st['on'] and d >= th) else None)
        # [2027-01-01 사용자 "꺾이 연승하고 있는데 바꾸라는 신호가 오면, 패를 한 뒤에 바꾸는 게 낫지 않아?"]
        #   hold=True(실제로 낸 신호가 최근 N번 연달아 맞은 상태)면 전환을 미룬다. 실제 신호가 한 번 지면(hold 가 풀리면) 그때 바꾼다.
        #   11:21~22 역방향으로 5연승 → 쉬는 사이 11:27 화살표가 정방향으로 → 복귀 뒤 두 판 실패(역방향이면 둘 다 성공)였던 자리.
        if due and hold:
            if _st.get('arrow_wait') != due:
                _st['arrow_wait'] = due
                _save()
                return ('wait', f"⏳ 조합 화살표: {pp} → 리시버 {'ON' if due == 'on' else 'OFF'} 로 바꿀 때지만, 낸 신호가 연승 중이라 미룸 (한 번 지면 바꿈)")
            return None
        if _st.get('arrow_wait') and not due:
            _st['arrow_wait'] = None
        if due == 'on':
            _st.update(on=True, at=time.time(), gid=gid, stage='on', arrow_wait=None)
            ev = ('on', f'↘ 조합 화살표: {pp} → 리시버 ON')
        elif due == 'off':
            _st['reset_gid'] = gid
            _st.update(on=False, at=time.time(), gid=gid, stage='idle', arrow_wait=None)
            ev = ('off', f'↗ 조합 화살표: {pp} → 리시버 OFF')
        else:
            return None
        _flip_mark(gid)
        _save()
        return ev


def set_flip_hold(on=True):
    with _lock:
        _st['flip_hold'] = bool(on)
        _save()


def flip_hold():
    return bool(_st.get('flip_hold'))


def pop_events():
    with _lock:
        out = list(_events)
        _events.clear()
        return out


def _rising(hist, i):
    return len(hist) > RISE_BACK and hist[-1][i] is not None and hist[-1 - RISE_BACK][i] is not None \
        and hist[-1][i] > hist[-1 - RISE_BACK][i]


def _p(x):
    return '-' if x is None else f'{round(x * 100)}%'


def auto_step(gid, mood, dead_n):
    """마지막 결과 회차(gid)마다 한 번: 승률 기록 + 자동 전환. 바뀐 것을 ('on'|'change'|'back'|'pickoff', 글) 로 돌려준다."""
    mood = mood or {}
    aw, cw = mood.get('ana_w'), mood.get('combo_w')
    a100, c100 = mood.get('ana_100r'), mood.get('combo_100r')
    with _lock:
        if not gid or gid <= (_st.get('eval_gid') or 0):
            return None
        _st['eval_gid'] = gid
        hist = _st['hist']
        hist.append([gid, aw, cw])
        del hist[:-12]
        ev = None
        if _st['auto'] and not _st['pickoff'] and aw is not None and cw is not None:
            both_up = _rising(hist, 1) and _rising(hist, 2)
            if not _st['on']:
                if (gid - (_st.get('cool_gid') or 0) > COOL and aw <= ON_MAX and cw <= ON_MAX
                        and a100 is not None and c100 is not None
                        and aw - a100 <= -DROP and cw - c100 <= -DROP and dead_n >= DEAD_MIN):
                    _st.update(on=True, at=time.time(), gid=gid + 1, stage='on')
                    ev = ('on', f'🔄 자동 리시버 ON: 분석기 {_p(aw)}(100판 {_p(a100)}) · 조합 {_p(cw)}(100판 {_p(c100)}) · 사망 {dead_n}개')
            else:
                stage = _st['stage'] if _st['stage'] in ('on', 'change') else 'on'
                if stage == 'on' and cw > CHANGE_OVER and both_up:
                    _st['stage'] = 'change'
                    ev = ('change', f'🟡 변경 조건: 조합 {_p(cw)} 45% 넘음 · 분석기 {_p(aw)} 같이 오르는 중 (50% 넘으면 리시버 끄고 픽 OFF)')
                elif stage == 'change' and cw > OFF_OVER and both_up:
                    _st.update(on=False, pickoff=True, stage='pickoff', at=time.time(), gid=gid + 1, cool_gid=gid,
                               reset_gid=gid + 1)
                    ev = ('pickoff', f'⛔ 자동 리시버 OFF + 픽 OFF: 조합 {_p(cw)} · 분석기 {_p(aw)}. 분석기 교체 후 교체완료 버튼을 누르세요')
                elif stage == 'change' and cw <= CHANGE_OVER:
                    _st['stage'] = 'on'
                    ev = ('back', f'↩️ 변경 조건 풀림: 조합 {_p(cw)} 다시 45% 이하 (리시버 유지)')
                else:
                    _st['stage'] = stage
        if ev:
            _events.append(ev[1])
        _save()
        return ev


def runs(cells, mark, at_least):
    """cells(O/X/빈칸) 중 건 판만 이어서, mark 가 at_least 번 이상 이어진 덩어리 수."""
    out = cur = 0
    for x in [c for c in cells if c in ('O', 'X')] + [None]:
        if x == mark:
            cur += 1
        else:
            out += cur >= at_least
            cur = 0
    return out
