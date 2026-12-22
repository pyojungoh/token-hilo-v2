"""입금·출금 장부. 화면에서 금액만 적고 합을 본다."""
import json
import os
import threading
import time
import uuid

from config import CASH_LEDGER_FILE

_lock = threading.Lock()


def _read_all():
    rows = []
    try:
        with open(CASH_LEDGER_FILE, encoding='utf-8') as f:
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


def _append(row):
    os.makedirs(os.path.dirname(CASH_LEDGER_FILE), exist_ok=True)
    with open(CASH_LEDGER_FILE, 'a', encoding='utf-8') as f:
        f.write(json.dumps(row, ensure_ascii=False) + '\n')


def _rewrite(rows):
    os.makedirs(os.path.dirname(CASH_LEDGER_FILE), exist_ok=True)
    tmp = CASH_LEDGER_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
    os.replace(tmp, CASH_LEDGER_FILE)


def _summary(rows):
    deposit = sum(int(r.get('amount') or 0) for r in rows if r.get('kind') == 'in')
    withdraw = sum(int(r.get('amount') or 0) for r in rows if r.get('kind') == 'out')
    return {
        'rows': list(reversed(rows)),  # 최신 먼저
        'deposit': deposit,
        'withdraw': withdraw,
        'net': deposit - withdraw,
        'n': len(rows),
    }


def report():
    with _lock:
        return _summary(_read_all())


def add(kind, amount, memo='', at=None):
    kind = 'in' if kind in ('in', '입금', 'deposit') else 'out' if kind in ('out', '출금', 'withdraw') else None
    if kind is None:
        return {'ok': False, 'error': '입금 또는 출금을 골라 주세요'}
    try:
        amount = int(str(amount).replace(',', '').strip())
    except (TypeError, ValueError):
        return {'ok': False, 'error': '금액을 숫자로 적어 주세요'}
    if amount <= 0:
        return {'ok': False, 'error': '금액은 0보다 커야 합니다'}
    row = {
        'id': uuid.uuid4().hex[:12],
        'kind': kind,
        'amount': amount,
        'memo': str(memo or '').strip()[:80],
        'at': float(at) if at else time.time(),   # [사용자 규칙] 적은 날짜·시간 (안 적으면 지금)
    }
    with _lock:
        _append(row)
        return {'ok': True, 'row': row, **_summary(_read_all())}


def remove(row_id):
    with _lock:
        rows = _read_all()
        kept = [r for r in rows if r.get('id') != row_id]
        if len(kept) == len(rows):
            return {'ok': False, 'error': '그 줄이 없습니다', **_summary(rows)}
        _rewrite(kept)
        return {'ok': True, **_summary(kept)}
