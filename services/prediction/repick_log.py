"""분석기 교체 기록: 교체할 때마다 한 줄. 얼마나 썼는지(시간·판 수), 그동안 결과, 사망이 몇 개까지 나왔는지.
나중에 '보통 몇 분 쓰고 바꾸는지'를 보고 교체 시점을 맞추는 용도. 정상 조합 / 연패 조합(리시버용)을 따로 본다."""
import json
import os
import threading
import time

from config import DATA_DIR

FILE = os.path.join(DATA_DIR, 'repick_log.json')
KEEP = 500
_lock = threading.Lock()
_rows = []


def _load():
    try:
        with open(FILE, encoding='utf-8') as f:
            d = json.load(f)
        if isinstance(d, list):
            _rows[:] = d[-KEEP:]
    except (OSError, ValueError):
        pass


_load()


def _save():
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        tmp = FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(_rows[-KEEP:], f, ensure_ascii=False)
        os.replace(tmp, FILE)
    except OSError as e:
        print(f'[repick_log] 저장 실패: {e}')


def _stats(cells):
    bets = [c for c in cells if c in ('O', 'X')]
    cur = mx = 0
    for c in bets:
        cur = cur + 1 if c == 'X' else 0
        mx = max(mx, cur)
    return {'bets': len(bets), 'wins': bets.count('O'), 'max_lose': mx}


def update(ox, recv_pick):
    """결과가 날 때마다: 지금 묶음(since)의 기록을 갱신하고, since 가 바뀌었으면 앞 묶음을 닫고 새 줄을 연다.
    ox: 화면에 떴던 픽으로 다시 채점한 뒤의 ox_panels, recv_pick: {회차: 리시버로 떴던 픽}."""
    since = ox.get('daily_since')
    gids = ox.get('gids') or []
    if not since or not gids:
        return
    hist = ox.get('history') or {}
    mc = (hist.get('daily_mix') or {}).get('cells') or []
    acts = ox.get('acts') or ''
    now = time.time()
    shown, recv = [], []
    if len(mc) == len(gids):
        for i, g in enumerate(gids):
            if g < since:
                continue
            shown.append(mc[i])
            if g in recv_pick and len(acts) == len(gids):
                a = 'RED' if acts[i] == 'R' else 'BLACK'
                recv.append('O' if recv_pick[g] == a else 'X')
    rounds = sum(1 for g in gids if g >= since)
    dead = len(ox.get('daily_retired') or [])
    with _lock:
        cur = _rows[-1] if _rows else None
        if not cur or cur.get('since') != since:
            if cur and not cur.get('end_at'):
                cur['end_at'] = now
                cur['end_gid'] = since - 1
            start = now
            try:   # '분석기 바꿔줘' 한 시각(REPICK)이 있으면 그걸 시작으로 (배포 기다린 2~3분 빼고)
                from datetime import datetime, timedelta, timezone
                from services.prediction import daily_combo
                rp = daily_combo.current_repick()[0]
                t = datetime.strptime(rp, '%Y-%m-%d %H:%M:%S' if rp.count(':') == 2 else '%Y-%m-%d %H:%M').replace(
                    tzinfo=timezone(timedelta(hours=9))).timestamp()
                if now - 6 * 3600 < t <= now and (not _rows or t > (_rows[-1].get('start_at') or 0)):
                    start = t
            except Exception:
                pass
            cur = {'since': since, 'mode': ox.get('daily_mode') or 'normal', 'start_at': start,
                   'end_at': None, 'end_gid': None, 'labels': [m.get('label') for m in (ox.get('daily_meta') or [])],
                   'dead_max': 0}
            _rows.append(cur)
        cur['rounds'] = rounds
        cur['last_gid'] = gids[-1]
        cur['shown'] = _stats(shown)      # 종합 칸에 실제로 떴던 픽 (정상/리시버 상관없이)
        cur['recv'] = _stats(recv)        # 그중 리시버로 떴던 픽
        cur['dead_now'] = dead
        cur['dead_max'] = max(cur.get('dead_max') or 0, dead)
        if dead and not cur.get('first_dead_at'):
            cur['first_dead_at'] = now
            cur['first_dead_round'] = rounds
        _save()


def recent(n=20):
    with _lock:
        rows = [dict(r) for r in _rows[-n:]]
    now = time.time()
    for r in rows:
        r['minutes'] = round(((r.get('end_at') or now) - (r.get('start_at') or now)) / 60, 1)
    return list(reversed(rows))


def averages():
    """끝난 묶음만: 모드별 평균 사용 시간(분)·판 수, 첫 사망까지 평균 판 수."""
    with _lock:
        done = [r for r in _rows if r.get('end_at')]
    out = {}
    for mode in ('normal', 'lose', 'pong'):
        rs = [r for r in done if (r.get('mode') or 'normal') == mode]
        if not rs:
            continue
        mins = [(r['end_at'] - r['start_at']) / 60 for r in rs]
        fd = [r['first_dead_round'] for r in rs if r.get('first_dead_round')]
        out[mode] = {'n': len(rs), 'minutes': round(sum(mins) / len(mins), 1),
                     'rounds': round(sum(r.get('rounds') or 0 for r in rs) / len(rs), 1),
                     'first_dead_rounds': round(sum(fd) / len(fd), 1) if fd else None}
    return out
