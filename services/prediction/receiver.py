"""리시버 모드: 켜면 종합 픽을 '오늘 조합 5개 전부(멈춤·사망도 다시 살려) 다수결'의 반대로 낸다.
상태는 서버 파일에 저장해서 폰·PC·배팅 컴퓨터가 같은 픽을 받는다."""
import json
import os
import threading
import time

from config import DATA_DIR

FILE = os.path.join(DATA_DIR, 'receiver.json')
_lock = threading.Lock()
_st = {'on': False, 'at': 0.0, 'gid': None}


def _load():
    try:
        with open(FILE, encoding='utf-8') as f:
            d = json.load(f)
        if isinstance(d, dict):
            _st.update({k: d[k] for k in _st if k in d})
    except (OSError, ValueError):
        pass


_load()


def get():
    with _lock:
        return dict(_st)


def set_on(on, gid=None):
    with _lock:
        _st.update(on=bool(on), at=time.time(), gid=gid)
        try:
            os.makedirs(os.path.dirname(FILE), exist_ok=True)
            tmp = FILE + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(_st, f)
            os.replace(tmp, FILE)
        except OSError as e:
            print(f'[receiver] 저장 실패: {e}')
        return dict(_st)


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
