"""[사용자 요청 2026-12-31 "정밀하게"] 서버를 다시 켜도(푸시·재배포) 진행 중이던 쉼 상태가 안 날아가게 작은 파일로 남긴다.
긴 교차 쉼(몇 블록까지) · 엇박자 쉼(최근 방향 기록) · 부스트 대기(몇 블록까지·가상 성공 수).
전엔 재시작하면 전부 0에서 다시 시작해서 쉬던 구간에 바로 신호가 나가거나, 끝난 쉼이 다시 걸렸다(12-31 12:27).
테스트 중에는 파일을 건드리지 않는다."""
import json
import os
import threading

from config import DATA_DIR

_lock = threading.Lock()


def _off():
    return bool(os.environ.get('PYTEST_CURRENT_TEST'))


def _path(name):
    return os.path.join(DATA_DIR, f'keep_{name}.json')


def load(name, default=None):
    if _off():
        return default
    try:
        with open(_path(name), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(name, data):
    if _off():
        return
    try:
        with _lock:
            os.makedirs(DATA_DIR, exist_ok=True)
            tmp = _path(name) + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(data, f)
            os.replace(tmp, _path(name))
    except (OSError, TypeError, ValueError) as e:
        print(f'[keep] {name} 저장 실패: {e}')
