"""Cursor AI 호출 기록 (JSON Lines, 한 줄 = 호출 하나). 화면의 'Cursor AI 활동 기록'용."""
import json
import os
import threading

_lock = threading.Lock()


def load(path, limit):
    if not os.path.exists(path):
        return []
    out = []
    with _lock, open(path, encoding='utf-8') as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out[-limit:]


def append(path, entry):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with _lock, open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(entry, ensure_ascii=False, separators=(',', ':')) + '\n')
