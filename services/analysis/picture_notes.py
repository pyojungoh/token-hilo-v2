"""내가 적은 그림 메모.

왼쪽 = 최신 길이. 예: 1331 → 지금 1장, 직전 줄 3·3·1.
오늘과 최근 N장에서 같은 그림 뒤 이어짐/꺾임을 센다.
저장한 메모만 픽에 반영한다 (전부 자동 덮어쓰지 않음).
"""
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

from config import (
    DEFAULT_ROUND_SEC, KST_OFFSET_HOURS, PICTURE_NOTE_RECENT, PICTURE_NOTES_FILE,
)
from services.analysis.flows import color_flow

KST = timezone(timedelta(hours=KST_OFFSET_HOURS))
KO = {'RED': '빨강', 'BLACK': '검정'}
_lock = threading.Lock()
_notes = None


def _default_notes():
    return []


def _load(force=False):
    """force=True 이면 메모리 캐시를 버리고 파일에서 다시 읽는다."""
    global _notes
    if _notes is not None and not force:
        return _notes
    try:
        with open(PICTURE_NOTES_FILE, encoding='utf-8') as f:
            data = json.load(f)
        raw = data.get('notes') if isinstance(data, dict) else data
        _notes = list(raw) if isinstance(raw, list) else _default_notes()
    except (OSError, ValueError, TypeError):
        _notes = _default_notes()
    return _notes


def _save():
    os.makedirs(os.path.dirname(PICTURE_NOTES_FILE), exist_ok=True)
    payload = {'notes': _notes}
    tmp = PICTURE_NOTES_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    os.replace(tmp, PICTURE_NOTES_FILE)
    try:
        with open(PICTURE_NOTES_FILE + '.bak', 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def list_notes():
    with _lock:
        return [dict(n) for n in _load(force=True)]


def _runs(flow):
    out = []
    for gid, color in flow:
        if out and out[-1]['color'] == color:
            out[-1]['length'] += 1
            out[-1]['end'] = gid
            out[-1]['gids'].append(gid)
        else:
            out.append({'color': color, 'length': 1, 'start': gid, 'end': gid, 'gids': [gid]})
    return out


def _stamp(cards, now):
    if not cards:
        return {}
    last = cards[-1]['gameID']
    return {c['gameID']: c.get('at') or now - (last - c['gameID']) * DEFAULT_ROUND_SEC for c in cards}


def parse_text(text):
    """왼쪽=최신 숫자열 → (길이 튜플, 표시 글). 실패하면 None."""
    raw = ''.join(ch for ch in str(text or '') if ch.isdigit() or ch == '-')
    if not raw:
        return None
    if '-' in raw:
        parts = [p for p in raw.split('-') if p]
        try:
            nums = [int(p) for p in parts]
        except ValueError:
            return None
    else:
        nums = [int(ch) for ch in raw]
    if len(nums) < 2 or any(n < 1 for n in nums):
        return None
    label = '-'.join(str(n) for n in nums) if any(n >= 10 for n in nums) else ''.join(str(n) for n in nums)
    return tuple(nums), label


def _board_picture(rs):
    """진행 중 줄 포함, 왼쪽=최신 길이 튜플. 끝난 줄이 없으면 None."""
    if len(rs) < 2:
        return None
    done, cur = rs[:-1], rs[-1]
    # 메모는 보통 4자리(지금+끝난 3). 저장 길이에 맞춰 비교하므로 여기서는 전체 가능 길이를 만든다.
    nums = [cur['length']] + [r['length'] for r in reversed(done)]
    return tuple(nums), cur


def _match_lens(board, note_lens):
    if len(board) < len(note_lens):
        return False
    return board[:len(note_lens)] == note_lens


def _count_side(cards, note_lens, now, recent_n):
    """같은 그림 상태에서 다음 카드가 이어졌는지 센다."""
    flow = color_flow(cards or [])
    if len(flow) < len(note_lens) + 1:
        return {'today': _empty_side(), 'recent': _empty_side()}
    stamps = _stamp(cards, now)
    now_dt = datetime.fromtimestamp(now, KST)
    today = now_dt.date()
    # 카드 인덱스별 누적 런으로 상태 검사
    colors = [c for _, c in flow]
    gids = [g for g, _ in flow]
    today_cont = today_stop = 0
    recent_cont = recent_stop = 0
    recent_start = max(0, len(colors) - recent_n)

    rs = []
    for i, color in enumerate(colors[:-1]):
        if rs and rs[-1]['color'] == color:
            rs[-1]['length'] += 1
            rs[-1]['gids'].append(gids[i])
        else:
            rs.append({'color': color, 'length': 1, 'gids': [gids[i]]})
        board = _board_picture(rs)
        if not board:
            continue
        lens, cur = board
        if not _match_lens(lens, note_lens):
            continue
        nxt = colors[i + 1]
        cont = nxt == cur['color']
        # 오늘: 지금 길이째 카드 시각
        pos = note_lens[0] - 1
        if 0 <= pos < len(cur['gids']):
            ts = stamps.get(cur['gids'][pos], now)
        else:
            ts = stamps.get(gids[i], now)
        if datetime.fromtimestamp(ts, KST).date() == today:
            if cont:
                today_cont += 1
            else:
                today_stop += 1
        if i >= recent_start:
            if cont:
                recent_cont += 1
            else:
                recent_stop += 1

    return {
        'today': _pack_side(today_cont, today_stop),
        'recent': _pack_side(recent_cont, recent_stop),
    }


def _empty_side():
    return {'continue': 0, 'stop': 0, 'n': 0, 'suggest': None}


def _pack_side(cont, stop):
    n = cont + stop
    suggest = None
    if n and cont != stop:
        suggest = 'same' if cont > stop else 'flip'
    return {'continue': cont, 'stop': stop, 'n': n, 'suggest': suggest}


def lookup(cards, text, now=None, recent_n=None):
    """그림 검색 → 오늘·최근 이어짐/꺾임과 추천 쪽."""
    parsed = parse_text(text)
    if not parsed:
        return {'ok': False, 'error': '숫자로 그림을 적어 주세요. 예: 1331 (왼쪽=최신)'}
    note_lens, label = parsed
    now = time.time() if now is None else now
    recent_n = recent_n or PICTURE_NOTE_RECENT
    sides = _count_side(cards, note_lens, now, recent_n)
    # 반영 추천: 오늘 표본이 있으면 오늘, 없으면 최근
    prefer = sides['today'] if sides['today']['n'] else sides['recent']
    return {
        'ok': True,
        'text': label,
        'lens': list(note_lens),
        'today': sides['today'],
        'recent': sides['recent'],
        'suggest': prefer.get('suggest'),
        'recent_n': recent_n,
    }


def save_note(text, side, why=''):
    """side = 'same'|'flip'. 같은 글이 있으면 덮어쓴다."""
    global _notes
    parsed = parse_text(text)
    if not parsed:
        return {'ok': False, 'error': '숫자로 그림을 적어 주세요'}
    if side not in ('same', 'flip'):
        return {'ok': False, 'error': '이어짐 또는 꺾임을 골라 주세요'}
    note_lens, label = parsed
    entry = {
        'text': label,
        'lens': list(note_lens),
        'side': side,
        'why': why or '',
        'at': time.time(),
    }
    with _lock:
        notes = [n for n in _load(force=True) if n.get('text') != label]
        notes.insert(0, entry)
        _notes = notes
        _save()
        return {'ok': True, 'note': dict(entry), 'notes': [dict(n) for n in notes]}


def remove_note(text):
    global _notes
    parsed = parse_text(text)
    label = parsed[1] if parsed else str(text or '').strip()
    with _lock:
        notes = _load(force=True)
        kept = [n for n in notes if n.get('text') != label]
        if len(kept) == len(notes):
            return {'ok': False, 'error': '그 그림 메모가 없습니다', 'notes': [dict(n) for n in notes]}
        _notes = kept
        _save()
        return {'ok': True, 'notes': [dict(n) for n in kept]}

def read(cards, now=None):
    """저장한 메모 중 지금 판과 맞는 것이 있으면 {pick, why, text, side}."""
    with _lock:
        notes = list(_load())
    if not notes:
        return {'pick': None, 'why': '', 'text': '', 'side': None}
    flow = color_flow(cards or [])
    rs = _runs(flow)
    board = _board_picture(rs)
    if not board:
        return {'pick': None, 'why': '', 'text': '', 'side': None}
    lens, cur = board
    now = time.time() if now is None else now
    for n in notes:
        note_lens = tuple(n.get('lens') or ())
        if not note_lens or not _match_lens(lens, note_lens):
            continue
        side = n.get('side')
        if side == 'same':
            pick = cur['color']
            word = '이어짐'
        elif side == 'flip':
            pick = 'BLACK' if cur['color'] == 'RED' else 'RED'
            word = '꺾임'
        else:
            continue
        why = n.get('why') or f"메모 그림 {n.get('text')} → {word} → {KO[pick]}"
        return {'pick': pick, 'why': why, 'text': n.get('text') or '', 'side': side, 'ultra': False}
    return {'pick': None, 'why': '', 'text': '', 'side': None}


def force_reload():
    global _notes
    with _lock:
        _notes = None
