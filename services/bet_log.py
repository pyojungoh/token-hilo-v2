"""배팅 한 줄 기록. 화면과 받는 파일은 여기서만 만든다."""
import json
import os
import threading
from datetime import datetime, timedelta, timezone

from config import BET_LOG_FILE

_lock = threading.Lock()
_KEEP = 20000
_KST = timezone(timedelta(hours=9))


def _read():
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


def line_text(row):
    color = {'RED': '🔴', 'BLACK': '⚫'}.get(row.get('color'), '⬜')
    amount = _money(row.get('amount') or 0)
    when = when_text(row)
    if row.get('sent') is False:
        return f'{when} ❌ {color} {amount} 안 들어감'
    result = row.get('result') or ''
    if not result:
        return f'{when} ✅ {color} {amount} 걸림'
    mark = {'RED': '🔴', 'BLACK': '⚫', 'JOKER': '🃏'}.get(result, '⬜')
    delta = int(row.get('delta') or 0)
    sign = f'+{delta:,}' if delta > 0 else f'{delta:,}'
    return f'{when} ✅ {color} {amount} → {mark} {sign}원'


def add(data):
    """한 줄을 넣고 저장본을 돌려준다. 같은 번호가 있으면 넣지 않는다."""
    data = data if isinstance(data, dict) else {}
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


def remove(row_id):
    row_id = str(row_id or '').strip()
    with _lock:
        rows = [row for row in _read() if row.get('id') != row_id]
        _write(rows)
    return {'ok': True}


def _show(rows):
    for row in rows:
        row['line'] = line_text(row)
    return rows


def all_rows():
    """저장된 줄을 빠짐없이, 최신이 위로."""
    return _show(list(reversed(_read())))


def recent(limit=80):
    limit = max(1, min(int(limit or 80), 400))
    rows = _read()
    return _show(list(reversed(rows[-limit:])))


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
