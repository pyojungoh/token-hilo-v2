"""[사용자 규칙] 메뉴 > 규칙: 픽을 쉬게 하거나 바꾸는 규칙을 켜고 끈다 (1차: 켜기/끄기만).
기본값 = 지금까지의 동작 그대로. 서버 파일에 저장해서 폰·PC·배팅 컴퓨터가 같은 규칙을 쓴다.
바꾸면 다음 계산(다음 픽)부터 바로 적용된다."""
import json
import os
import threading

from config import DATA_DIR

FILE = os.path.join(DATA_DIR, 'rules.json')

# 키: (기본값, 섹션, 이름, 설명)
SPEC = {
    'n_skip21': (True, 'normal', '2:1이면 쉼', '픽이 3개만 나오고 2:1로 갈리면 쉼'),
    'n_all_same': (True, 'normal', '5개 전부 같으면 쉼', '조합 5개가 전부 같은 색이면 쉼'),
    'n_cold': (True, 'normal', '2연패 조합 빼기', '자기 픽 기준 2연패 중인 조합은 종합에서 뺌 (이기면 다시 넣음)'),
    'n_dead': (True, 'normal', '사망 조합 빼기', '고른 뒤 자기 최고 연패를 넘긴 조합은 종합에서 뺌'),
    'n_regime': (True, 'normal', '2장 줄 구간 꼴찌≤39 빼기', '2장 줄이 반복되는 구간엔 꼴찌≤39가 든 조합을 뺌'),
    'r_bet21': (True, 'recv', '2:1에도 걸기', '끄면 픽 3개가 2:1로 갈릴 때 리시버도 쉼'),
    'r_bet_all_same': (True, 'recv', '5개 전부 같아도 걸기', '끄면 5개가 전부 같은 색일 때 리시버도 쉼'),
    'r_pong_rest': (True, 'recv', '긴 퐁당(4장 번갈아) 쉼', '리시버 ON 중 직전 4장이 번갈아 나오면 쉼'),
    'r_off_reset': (True, 'recv', '리시버 끄면 사망·연패 초기화', '리시버를 끈 다음 판부터 조합 사망·연패를 0에서 다시 셈'),
    'c_warmup': (True, 'common', '연패 교체 직후 10번 쉼', '연패 분석기로 바꾼 직후 처음 10번은 쉼'),
    'c_pong_only': (True, 'common', '퐁당 분석기는 퐁당일 때만', '퐁당 분석기일 때 직전 3장이 번갈아 나온 판만 픽'),
}
_lock = threading.Lock()
_st = {}


def _load():
    try:
        with open(FILE, encoding='utf-8') as f:
            d = json.load(f)
        if isinstance(d, dict):
            for k, v in d.items():
                if k in SPEC and isinstance(v, bool):
                    _st[k] = v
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
        print(f'[rules] 저장 실패: {e}')


def get():
    """지금 규칙 {키: True/False} (안 바꾼 것은 기본값)."""
    with _lock:
        return {k: _st.get(k, spec[0]) for k, spec in SPEC.items()}


def on(key):
    return get().get(key, True)


def set_rules(patch):
    """{키: True/False} 중 아는 키만 반영. 바뀐 것 목록을 돌려준다 [(키, 새 값)]."""
    changed = []
    with _lock:
        for k, v in (patch or {}).items():
            if k in SPEC and isinstance(v, bool):
                old = _st.get(k, SPEC[k][0])
                if old != v:
                    changed.append((k, v))
                _st[k] = v
        _save()
    return changed


def reset(section=None):
    """기본값으로 (section 이 있으면 그 섹션만)."""
    changed = []
    with _lock:
        for k, spec in SPEC.items():
            if section and spec[1] != section:
                continue
            if _st.get(k, spec[0]) != spec[0]:
                changed.append((k, spec[0]))
            _st.pop(k, None)
        _save()
    return changed


def public():
    """화면용: 섹션·이름·설명·지금 값·기본값."""
    cur = get()
    return [{'key': k, 'section': s[1], 'name': s[2], 'desc': s[3], 'on': cur[k], 'default': s[0]}
            for k, s in SPEC.items()]
