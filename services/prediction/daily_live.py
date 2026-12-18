"""오늘의 조합 OX 를 '화면에 실제로 떴던 픽' 기준으로 채점한다.

회차 결과가 나오기 전에 마지막으로 보낸 오늘1~6·종합 픽을 회차별로 얼려 두고,
결과가 나온 뒤 OX 줄은 다시 계산한 픽이 아니라 이 얼린 픽으로 O/X/빈칸을 정한다.
(픽이 쉼이었으면 결과가 어떻게 나와도 빈칸)
분석기를 바꾸면 바꾼 회차 전 칸은 새 6개로 다시 계산한 과거 기록을 보여 준다."""
import json
import os
import threading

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


def freeze(gid, current, keys, closed=False):
    """아직 결과 안 난 다음 회차(gid)의 지금 픽을 덮어써 둔다 (마지막 것이 남음).
    closed=True(배팅 마감 지남)면 덮어쓰지 않는다. 마감 전까지 픽이 한 번도 안 왔으면 '쉼'으로 남긴다."""
    global _dirty
    if not gid:
        return
    snap = {k: (current or {}).get(k) for k in keys}
    if closed:
        with _lock:
            if gid not in _live:
                _live[gid] = {k: None for k in keys}
                _dirty = True
        return
    with _lock:
        if _live.get(gid) != snap:
            _live[gid] = snap
            _dirty = True
            if len(_live) > KEEP:
                for old in sorted(_live)[:len(_live) - KEEP]:
                    del _live[old]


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
