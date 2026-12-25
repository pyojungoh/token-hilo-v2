"""배팅 한 줄 기록. 화면과 받는 파일은 여기서만 만든다."""
import json
import os
import threading
import time
from datetime import datetime, timedelta, timezone

from config import BET_LOG_FILE

_lock = threading.Lock()
_KEEP = 20000
_KST = timezone(timedelta(hours=9))
_dead_ready = False
_dead_seen = set()
_DEAD_NAMES = {
    'daily1': '오늘1',
    'daily2': '오늘2',
    'daily3': '오늘3',
    'daily4': '오늘4',
    'daily5': '오늘5',
}


_rc = {'key': None, 'rows': [], 'lose4': None}   # [2026-12-24] 읽은 내용을 기억 (파일이 2만 줄이라 신호 계산마다 다시 읽으면 픽이 늦어짐)


def _read():
    """파일이 안 바뀌었으면(수정 시각·크기 같으면) 기억해 둔 줄을 돌려준다 (줄마다 복사본)."""
    try:
        st = os.stat(BET_LOG_FILE)
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        return []
    if _rc['key'] != key:
        _rc['rows'] = _read_file()
        _rc['key'] = key
        _rc['lose4'] = None
    return [dict(r) for r in _rc['rows']]   # 부르는 쪽이 고쳐도 기억본은 그대로


def _cached():
    """읽기 전용 (고치지 말 것): 기억본 그대로."""
    _read_key()
    return _rc['rows']


def _read_key():
    try:
        st = os.stat(BET_LOG_FILE)
        key = (st.st_mtime_ns, st.st_size)
    except OSError:
        _rc['key'], _rc['rows'], _rc['lose4'] = None, [], None
        return
    if _rc['key'] != key:
        _rc['rows'] = _read_file()
        _rc['key'] = key
        _rc['lose4'] = None


def _read_file():
    rows = []
    try:
        with open(BET_LOG_FILE, encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    continue
    except OSError:
        pass
    return rows


def _write(rows):
    os.makedirs(os.path.dirname(BET_LOG_FILE), exist_ok=True)
    tmp = BET_LOG_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for row in rows[-_KEEP:]:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    os.replace(tmp, BET_LOG_FILE)


def _money(n):
    return f'{int(n):,}원'


def when_text(row):
    """저장 시각을 시·분·초로 보여 준다. 시각이 없으면 적어 둔 문장을 그대로 쓴다."""
    try:
        at = int(row.get('at') or 0)
    except (TypeError, ValueError):
        at = 0
    if at > 0:
        ms = at if at > 10 ** 11 else at * 1000
        dt = datetime.fromtimestamp(ms / 1000, _KST)
        return f'{dt.month}월 {dt.day}일 {dt:%H:%M:%S}'
    return str(row.get('when') or '')


def round_text(row):
    """회차 번호의 뒤 3자리. 회차가 없으면 빈 글자."""
    try:
        game_id = int(row.get('gameID') or 0)
    except (TypeError, ValueError):
        game_id = 0
    if game_id <= 0:
        return ''
    return str(game_id)[-3:]


def _head(row):
    when = when_text(row)
    tag = round_text(row)
    return f'{when} {tag}'.strip()


def line_text(row):
    if row.get('note'):
        return str(row.get('note'))
    head = _head(row)
    if row.get('kind') == 'event':
        text = str(row.get('text') or '기록')
        return f'{head} {text}'.strip()
    color = {'RED': '🔴', 'BLACK': '⚫'}.get(row.get('color'), '⬜')
    amount = _money(row.get('amount') or 0)
    if row.get('sent') is False:
        return f'{head} ❌ {color} {amount} 안 들어감'
    result = row.get('result') or ''
    if not result:
        return f'{head} ✅ {color} {amount} 걸림'
    mark = {'RED': '🔴', 'BLACK': '⚫', 'JOKER': '🃏'}.get(result, '⬜')
    delta = int(row.get('delta') or 0)
    sign = f'+{delta:,}' if delta > 0 else f'{delta:,}'
    return f'{head} ✅ {color} {amount} → {mark} {sign}원'


def add_event(text, game_id=0):
    """멈춤이나 사망처럼 배팅이 아닌 한 줄을 남긴다."""
    text = str(text or '').strip()[:120]
    if not text:
        return None
    at = int(time.time() * 1000)
    day = datetime.fromtimestamp(at / 1000, _KST)
    return add({
        'id': f'e-{at}-{game_id or 0}',
        'kind': 'event',
        'text': text,
        'at': at,
        'date': day.strftime('%Y-%m-%d'),
        'when': f'{day.month}월 {day.day}일 {day:%H:%M:%S}',
        'gameID': int(game_id or 0),
    })


_dead_logged = {}


def note_deaths(excluded, game_id=0):
    """오늘 조합이 처음 사망으로 바뀐 때만 기록한다. 처음 본 상태는 적지 않는다."""
    global _dead_ready
    now = {key for key, why in (excluded or {}).items() if why == '사망' and key in _DEAD_NAMES}
    if not _dead_ready:
        _dead_seen.clear()
        _dead_seen.update(now)
        _dead_ready = True
        return
    import time as _t
    for key in sorted(now - _dead_seen):
        # 같은 조합 사망이 여러 번 찍히던 문제(계산이 겹칠 때 상태가 깜빡임): 10분 안에는 한 번만
        if _t.time() - _dead_logged.get(key, 0) < 600:
            continue
        _dead_logged[key] = _t.time()
        add_event(f'{_DEAD_NAMES[key]} 사망', game_id)
    _dead_seen.clear()
    _dead_seen.update(now)


_placed = {}   # 회차 → 실제로 건 색 (자동배팅이 이미 건 회차는 픽을 더 안 바꾸려고)


def placed(game_id):
    """[점검 2026-12-21] 이 회차에 이미 실제로 건 색 (없으면 None)."""
    try:
        return _placed.get(int(game_id or 0))
    except (TypeError, ValueError):
        return None


def add(data):
    """한 줄을 넣고 저장본을 돌려준다. 같은 번호가 있으면 넣지 않는다."""
    data = data if isinstance(data, dict) else {}
    if data.get('kind') == 'event':
        return _add_event(data)
    row_id = str(data.get('id') or '').strip()[:80]
    try:
        game_id = int(data.get('gameID'))
        amount = int(data.get('amount'))
    except (TypeError, ValueError):
        return None
    color = data.get('color')
    if not row_id or game_id <= 0 or amount <= 0 or color not in ('RED', 'BLACK'):
        return None
    result = data.get('result') if data.get('result') in ('RED', 'BLACK', 'JOKER', '') else ''
    try:
        delta = None if data.get('delta') is None else int(data.get('delta'))
        profit = int(data.get('profit') or 0)
        step = int(data.get('step') or 0)
        at = int(data.get('at') or 0)
    except (TypeError, ValueError):
        return None
    row = {
        'id': row_id,
        'at': at,
        'date': str(data.get('date') or '')[:10],
        'when': str(data.get('when') or '')[:40],
        'gameID': game_id,
        'color': color,
        'amount': amount,
        'result': result,
        'delta': delta,
        'profit': profit,
        'step': step,
        'sent': data.get('sent') is not False,
    }
    row['line'] = line_text(row)
    _placed[game_id] = color
    if len(_placed) > 60:
        for g in sorted(_placed)[:len(_placed) - 60]:
            del _placed[g]
    with _lock:
        rows = _read()
        for i, old in enumerate(rows):
            if old.get('id') != row_id:
                continue
            if old.get('result') and not row.get('result'):
                return old
            rows[i] = row
            _write(rows)
            return row
        rows.append(row)
        _write(rows)
    return row


def _add_event(data):
    row_id = str(data.get('id') or '').strip()[:80]
    text = str(data.get('text') or '').strip()[:120]
    if not row_id or not text:
        return None
    try:
        at = int(data.get('at') or 0)
        game_id = int(data.get('gameID') or 0)
    except (TypeError, ValueError):
        return None
    row = {
        'id': row_id,
        'kind': 'event',
        'text': text,
        'at': at,
        'date': str(data.get('date') or '')[:10],
        'when': str(data.get('when') or '')[:40],
        'gameID': game_id,
        'note': str(data.get('note') or '')[:120],
    }
    if not row['note']:
        row.pop('note')
    row['line'] = line_text(row)
    with _lock:
        rows = _read()
        if any(old.get('id') == row_id for old in rows):
            return next(old for old in rows if old.get('id') == row_id)
        rows.append(row)
        _write(rows)
    return row


def edit(row_id, data):
    """적어 둔 줄을 고친다. 고친 문장이 있으면 그 문장을 보여 준다."""
    row_id = str(row_id or '').strip()
    data = data if isinstance(data, dict) else {}
    note = str(data.get('note') or data.get('line') or '').strip()[:120]
    if not row_id or not note:
        return None
    with _lock:
        rows = _read()
        for row in rows:
            if row.get('id') != row_id:
                continue
            row['note'] = note
            row['line'] = line_text(row)
            _write(rows)
            return row
    return None


def remove(row_id):
    row_id = str(row_id or '').strip()
    with _lock:
        rows = [row for row in _read() if row.get('id') != row_id]
        _write(rows)
    return {'ok': True}


def _lose4_ids():
    """진 판이 네 번 이어진 지점부터, 다시 맞기 전까지 표시한다."""
    _read_key()
    if _rc.get('lose4') is not None:
        return _rc['lose4']
    marked = set()
    streak = 0
    for row in _rc['rows']:
        if row.get('kind') == 'event':
            if '연패' in str(row.get('text') or row.get('note') or ''):
                marked.add(row.get('id'))
            continue
        result = row.get('result')
        if result not in ('RED', 'BLACK', 'JOKER'):
            continue
        won = result == row.get('color') and result != 'JOKER'
        if won:
            streak = 0
            continue
        streak += 1
        if streak >= 4:
            marked.add(row.get('id'))
    _rc['lose4'] = marked
    return marked


def _show(rows):
    marked = _lose4_ids()
    for row in rows:
        row['line'] = line_text(row)
        row['lose4'] = row.get('id') in marked
    return rows


def all_rows():
    """저장된 줄을 빠짐없이, 최신이 위로."""
    return _show(list(reversed(_read())))


def recent(limit=80):
    limit = max(1, min(int(limit or 80), 400))
    rows = _cached()[-limit:]
    return _show([dict(r) for r in reversed(rows)])


def day(date):
    return _show([row for row in reversed(_read()) if row.get('date') == date])


def day_sum(date):
    total = 0
    for row in _read():
        if row.get('date') == date and isinstance(row.get('delta'), int):
            total += row['delta']
    return total


def months():
    buckets = {}
    for row in _read():
        date = row.get('date') or ''
        if len(date) < 7:
            continue
        key = date[:7]
        bucket = buckets.setdefault(key, {'key': key, 'profit': 0, 'days': {}})
        if isinstance(row.get('delta'), int):
            bucket['profit'] += row['delta']
            day_bucket = bucket['days'].setdefault(date, 0)
            bucket['days'][date] = day_bucket + row['delta']
    out = []
    for key in sorted(buckets, reverse=True):
        bucket = buckets[key]
        days = [{'date': date, 'profit': bucket['days'][date]} for date in sorted(bucket['days'], reverse=True)]
        out.append({'key': key, 'profit': bucket['profit'], 'days': days})
    return out


def as_text():
    rows = _read()
    if not rows:
        return '아직 배팅 기록이 없습니다.\n'
    return '\n'.join(line_text(row) for row in rows) + '\n'
