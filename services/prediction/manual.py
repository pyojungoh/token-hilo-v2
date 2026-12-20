"""[사용자 규칙] 수동 모드: 켜면 분석 픽이 나와도 종합 픽(배팅 컴퓨터가 거는 칸)을 비워 둔다.
사용자가 그 회차에 RED/BLACK 버튼을 누른 경우에만 그 색이 종합 픽이 된다.
금액은 배팅 컴퓨터의 원래 금액(마틴 단계) 그대로 — 서버는 색만 정한다.
마감 3초 전부터는 기존 규칙대로 픽이 잠겨서 바꿀 수 없다 (daily_live.freeze)."""
import json
import os
import threading

from config import DATA_DIR

FILE = os.path.join(DATA_DIR, 'manual.json')
_lock = threading.Lock()
_st = {'on': False, 'gid': 0, 'color': None}


def _load():
    try:
        with open(FILE, encoding='utf-8') as f:
            d = json.load(f)
        if isinstance(d, dict):
            _st.update({k: d[k] for k in _st if k in d})
    except (OSError, ValueError):
        pass


_load()


def _save():
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        tmp = FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(_st, f)
        os.replace(tmp, FILE)
    except OSError as e:
        print(f'[manual] 저장 실패: {e}')


def get():
    with _lock:
        return dict(_st)


def set_on(on):
    with _lock:
        _st.update(on=bool(on), gid=0, color=None)
        _save()
        return dict(_st)


def choose(gid, color):
    """이번 회차(gid)에 걸 색. color=None 이면 취소."""
    with _lock:
        if not _st['on']:
            return dict(_st)
        _st.update(gid=int(gid or 0), color=color if color in ('RED', 'BLACK') else None)
        _save()
        return dict(_st)


def pick_for(gid):
    """수동 모드면 (True, 이 회차에 고른 색 또는 None), 아니면 (False, None)."""
    with _lock:
        if not _st['on']:
            return False, None
        return True, (_st['color'] if _st.get('gid') == gid else None)
