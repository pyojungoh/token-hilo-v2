"""[사용자 요청 2026-12-22] 쪽지 보관함.

게임 컴퓨터가 상태를 알릴 때 같이 보낸 쪽지(memos: [{title, body, at}])를 받은 순서대로 모아 둔다.
배팅 상태(remote_desk)의 memos 는 최근 5개만 덮어쓰지만, 여기엔 지우지 않고 쌓인다.
같은 쪽지(제목·시각·내용 앞부분이 같음)는 한 번만 남긴다. 사진은 받지 않는다(글자만).
"""
import json
import os
import threading
import time

from config import DATA_DIR

FILE = os.path.join(DATA_DIR, 'memos.jsonl')
_lock = threading.Lock()
_seen = None


def _key(m):
    return f"{m.get('title') or ''}|{m.get('at') or ''}|{(m.get('body') or '')[:80]}"


def _load_seen():
    global _seen
    if _seen is not None:
        return
    _seen = set()
    try:
        with open(FILE, encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        _seen.add(_key(json.loads(line)))
                    except ValueError:
                        continue
    except OSError:
        pass


def save(memos):
    """새 쪽지만 저장하고 저장한 개수를 돌려준다."""
    if not isinstance(memos, list):
        return 0
    added = 0
    with _lock:
        _load_seen()
        rows = []
        for m in memos:
            if not isinstance(m, dict):
                continue
            row = {'title': str(m.get('title') or '쪽지')[:40], 'body': str(m.get('body') or '')[:400],
                   'at': str(m.get('at') or '')[:40]}
            if m.get('kind'):
                row['kind'] = str(m.get('kind'))[:20]
            k = _key(row)
            if k in _seen or not (row['body'] or row['title']):
                continue
            _seen.add(k)
            row['got'] = round(time.time(), 1)
            rows.append(row)
        if rows:
            try:
                os.makedirs(os.path.dirname(FILE), exist_ok=True)
                with open(FILE, 'a', encoding='utf-8') as f:
                    for r in rows:
                        f.write(json.dumps(r, ensure_ascii=False) + '\n')
                added = len(rows)
            except OSError as e:
                print(f'[memo_log] 저장 오류: {e}')
    return added


def recent(n=50):
    """최근 쪽지 n개 (최신 먼저)."""
    rows = []
    try:
        with open(FILE, encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except ValueError:
                        continue
    except OSError:
        pass
    return list(reversed(rows[-max(1, min(int(n or 50), 500)):]))
