"""오늘의 조합 OX 를 '화면에 실제로 떴던 픽' 기준으로 채점한다.

회차 결과가 나오기 전에 마지막으로 보낸 오늘1~6·종합 픽을 회차별로 얼려 두고,
결과가 나온 뒤 OX 줄은 다시 계산한 픽이 아니라 이 얼린 픽으로 O/X/빈칸을 정한다.
(픽이 쉼이었으면 결과가 어떻게 나와도 빈칸)
분석기를 바꾸면 바꾼 회차 전 칸은 새 6개로 다시 계산한 과거 기록을 보여 준다."""
import json
import os
import threading
import time

from config import DATA_DIR

LIVE_FILE = os.path.join(DATA_DIR, 'daily_live_picks.json')
KEEP = 3000
_lock = threading.Lock()
_live = {}          # gameID -> {key: 'RED'|'BLACK'|None}
_dirty = False


def _load():
    global _live
    try:
        with open(LIVE_FILE, encoding='utf-8') as f:
            _live = {int(k): v for k, v in json.load(f).items()}
    except (OSError, ValueError):
        _live = {}


_load()


def _save():
    global _dirty
    try:
        os.makedirs(os.path.dirname(LIVE_FILE), exist_ok=True)
        tmp = LIVE_FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump({str(k): v for k, v in _live.items()}, f)
        os.replace(tmp, LIVE_FILE)
        _dirty = False
    except OSError as e:
        print(f'[daily_live] 저장 실패: {e}')


_audit = {}   # gameID -> {'close': 마감 예상 시각, 'changes': [[시각, 종합픽], ...], 'locked': 잠근 시각}


def freeze(gid, current, keys, closed=False, close_at=None):
    """아직 결과 안 난 다음 회차(gid)의 지금 픽을 덮어써 둔다 (마지막 것이 남음).
    엄격 규칙: closed=True(배팅 마감 3초 전이 지남)면 더는 바꾸지 않는다.
    마감 전까지 픽이 한 번도 안 왔으면 '쉼'으로 남긴다. 바뀐 기록은 _audit 에 시각과 함께 남긴다."""
    global _dirty
    if not gid:
        return
    snap = {k: (current or {}).get(k) for k in keys}
    now = time.time()
    with _lock:
        au = _audit.setdefault(gid, {'close': close_at, 'changes': [], 'locked': None})
        if close_at:
            au['close'] = close_at
        if closed:
            if au['locked'] is None:
                au['locked'] = now
            if gid not in _live:
                _live[gid] = {k: None for k in keys}
                au['changes'].append([round(now, 1), 'none(late)'])
                _dirty = True
            return
        if _live.get(gid) != snap:
            old = (_live.get(gid) or {}).get('daily_mix', '-')
            if snap.get('daily_mix') != old or not au['changes']:
                au['changes'].append([round(now, 1), snap.get('daily_mix')])
            _live[gid] = snap
            _dirty = True
            if len(_live) > KEEP:
                for old_g in sorted(_live)[:len(_live) - KEEP]:
                    del _live[old_g]
        if len(_audit) > 300:
            for old_g in sorted(_audit)[:len(_audit) - 300]:
                del _audit[old_g]


def pin(gid, color):
    """[2026-12-31] 봇이 이미 건 블록: 얼려 둔 종합 신호를 실제로 건 색으로 맞춘다 (성적·기록이 실제 채굴과 같게)."""
    global _dirty
    if not gid or color not in ('RED', 'BLACK'):
        return
    with _lock:
        row = _live.get(gid)
        if row is None or row.get('daily_mix') == color:
            return
        row['daily_mix'] = color
        _audit.setdefault(gid, {'close': None, 'changes': [], 'locked': None})['changes'].append([round(time.time(), 1), f'bet:{color}'])
        _dirty = True


def audit(n=30):
    """최근 n 회차: 종합 픽이 언제 어떻게 바뀌었고, 마감 예상·잠근 시각, 채점에 쓴 픽."""
    with _lock:
        gs = sorted(_audit)[-n:]
        return [{'gameID': g, 'close': _audit[g]['close'], 'locked': _audit[g]['locked'],
                 'changes': _audit[g]['changes'], 'used': (_live.get(g) or {}).get('daily_mix')} for g in gs]


def _runs(cells, mark):
    cur = mx = c3 = c4 = c5 = 0
    for x in list(cells) + [None]:
        if x == mark:
            cur += 1
            mx = max(mx, cur)
            continue
        c3 += cur >= 3
        c4 += cur >= 4
        c5 += cur >= 5
        cur = 0
    return {'max': mx, 'ge3': c3, 'ge4': c4, 'ge5': c5}


def _stats(cells):
    bets = [x for x in cells if x in ('O', 'X')]
    wins = bets.count('O')
    return {'total': len(cells), 'played': len(bets), 'wins': wins, 'losses': len(bets) - wins,
            'win': _runs(cells, 'O'), 'lose': _runs(cells, 'X'),
            'bet_win': _runs(bets, 'O'), 'bet_lose': _runs(bets, 'X')}


def apply(ox, recent=50):
    """ox_panels 의 오늘 조합 줄을 얼린 픽으로 다시 채점. 고친 칸 수를 ox['live_fixed'] 에 남긴다."""
    gids = ox.get('gids') or []
    acts = ox.get('acts') or ''
    hist = ox.get('history') or {}
    keys = [k for k in hist if k.startswith('daily')]
    fixed = 0
    since = ox.get('daily_since') or 0
    since_keys = ox.get('daily_since_keys') or {}
    with _lock:
        # 분석기를 바꾼 회차 전까지는 새 조합으로 다시 계산한 과거를 그대로 보여 준다
        live = {g: _live[g] for g in gids if g in _live and g >= since}
        has_since = bool(since)
        dirty = _dirty
    if dirty:
        with _lock:
            _save()
    if not has_since or len(acts) != len(gids):
        ox['live_fixed'] = 0
        return ox
    for k in keys:
        cells = list(hist[k]['cells'])
        off = len(cells) - len(gids)
        for i, g in enumerate(gids):
            if i + off < 0 or g < since or g < (since_keys.get(k) or 0):
                continue
            snap = live.get(g)
            # 바꾼 뒤인데 얼린 픽이 없으면(화면에 픽이 안 뜬 판) 빈칸
            c = snap.get(k) if snap else None
            a = 'RED' if acts[i] == 'R' else 'BLACK'
            cell = ('O' if c == a else 'X') if c in ('RED', 'BLACK') else ''
            if cells[i + off] != cell:
                cells[i + off] = cell
                fixed += 1
        hist[k] = dict(hist[k], cells=cells, stats=_stats(cells))
        ox[k] = cells[-recent:]
    ox['live_fixed'] = fixed
    return ox


def snapshots(gids, since=0):
    """since 회차부터 화면에 떴던(얼린) 픽 {회차: {키: 색}}. 얼린 게 없는 회차는 빠짐."""
    with _lock:
        return {g: dict(_live[g]) for g in gids if g and g >= since and g in _live}


def recv_shown(gids):
    """리시버 켠 채로 종합 칸에 실제로 떴던 픽 {회차: 'RED'|'BLACK'}."""
    with _lock:
        out = {}
        for g in gids:
            s = _live.get(g) or {}
            if s.get('daily_recv_on') and s.get('daily_mix') in ('RED', 'BLACK'):
                out[g] = s['daily_mix']
        return out


def recv_gids(gids):
    """그 회차에 리시버가 켜진 채로 픽을 보여 줬던 회차 번호 목록."""
    with _lock:
        return [g for g in gids if (_live.get(g) or {}).get('daily_recv_on')]


def last_bet(gids, acts, jokers=()):
    """직전에 실제로 떴던 종합 픽(daily_mix)의 결과: 'O' | 'X'(조커 포함) | None."""
    seq = list(zip(gids, acts)) + [(j, 'J') for j in (jokers or ()) if gids and j > gids[0]]
    seq.sort(key=lambda t: t[0])
    with _lock:
        for g, a in reversed(seq):
            m = (_live.get(g) or {}).get('daily_mix')
            if m in ('RED', 'BLACK'):
                return 'O' if (a == 'R' and m == 'RED') or (a == 'B' and m == 'BLACK') else 'X'
    return None
