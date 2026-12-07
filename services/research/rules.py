"""AI 가 내는 규칙 형식 (코드 실행 없이 정해진 조건만 허용). 색 구분 없이 모양만 본다.
{"name", "idea", "when": {조건...}, "predict": "same"|"flip"|"jung"|"kkeok"}
조건 (모두 만족해야 적용):
- 범위 [최소, 최대] (null = 제한 없음): cur_run, pong_len, chunk_lines, match_run
- 앞부분 일치 문자열: last_rel ("XXY" = 마지막 두 장 같은 색, 그 전 반대), run_types ("LLP"), match_last ("JJK")
- 앞부분 일치 목록 (null = 아무거나): prev_runs, groups (숫자 또는 [최소, 최대]), phases (조각 이름)
- 목록 중 하나: state
레드/블랙 자체를 조건·예측으로 쓰는 규칙(cur_color, red15, RED, BLACK)은 받지 않는다."""
from services.prediction.context import opposite

RANGE_KEYS = ('cur_run', 'pong_len', 'chunk_lines', 'match_run')
PREFIX_KEYS = {'last_rel': 'XY', 'run_types': 'LP', 'match_last': 'JK'}
LIST_KEYS = ('prev_runs', 'groups')
COLOR_KEYS = ('cur_color', 'red15', 'red15_change')
PHASES = ('P_long', 'P_short', 'L_short', 'L_long')
STATES = ('pong', 'line_end', 'line_2', 'line_3p')
PREDICTS = ('same', 'flip', 'jung', 'kkeok')
OLD_RANGE_KEYS = ('red15', 'red15_change')
MAX_PREFIX = 10

PREDICT_TEXT = {'same': '직전 색 이어짐', 'flip': '직전 색과 반대', 'RED': '레드', 'BLACK': '블랙',
                'jung': '정 (15회 전과 같은 색)', 'kkeok': '꺽 (15회 전과 반대 색)'}
PHASE_TEXT = {'P_long': '긴 퐁당', 'P_short': '짧은 퐁당', 'L_short': '짧은 줄', 'L_long': '긴 줄'}
STATE_TEXT = {'pong': '퐁당 중', 'line_end': '줄 끝난 뒤 1개째', 'line_2': '줄 2개째', 'line_3p': '줄 3개 이상'}
KEY_TEXT = {'cur_run': '지금 색 구간 길이', 'pong_len': '퐁당 연속', 'chunk_lines': '지금 묶음 줄 수',
            'match_run': '지금 정/꺽 구간 길이', 'red15': '최근 15장 빨강 수', 'red15_change': '빨강 수 변화(5장 전 대비)'}


def _range(v, key):
    if isinstance(v, int) and not isinstance(v, bool):
        return [v, v]
    if not (isinstance(v, list) and len(v) == 2 and all(x is None or isinstance(x, int) for x in v)):
        raise ValueError(f'{key}: [최소, 최대] 형식이어야 함')
    if v[0] is None and v[1] is None:
        raise ValueError(f'{key}: 범위가 비었음')
    return v


def normalize(raw):
    """AI 답의 규칙 하나를 검사·정리. 잘못되면 ValueError."""
    if not isinstance(raw, dict):
        raise ValueError('규칙이 객체가 아님')
    when = raw.get('when')
    if not isinstance(when, dict) or not when:
        raise ValueError('조건(when)이 없음')
    out = {}
    for key, v in when.items():
        if key in COLOR_KEYS:
            raise ValueError(f'{key}: 색 자체를 보는 조건은 쓰지 않음 (모양만)')
        if key in RANGE_KEYS:
            out[key] = _range(v, key)
        elif key in PREFIX_KEYS:
            if not isinstance(v, str) or not v or len(v) > MAX_PREFIX or set(v) - set(PREFIX_KEYS[key]):
                raise ValueError(f'{key}: {PREFIX_KEYS[key]} 로만 된 {MAX_PREFIX}자 이하 문자열')
            out[key] = v
        elif key in LIST_KEYS:
            if not isinstance(v, list) or not v or len(v) > 6:
                raise ValueError(f'{key}: 1~6개 목록')
            out[key] = [None if x is None else _range(x, key) for x in v]
        elif key == 'phases':
            if not isinstance(v, list) or not v or len(v) > 6 or any(x is not None and x not in PHASES for x in v):
                raise ValueError(f'phases: {PHASES} 또는 null 목록')
            out[key] = v
        elif key == 'state':
            v = [v] if isinstance(v, str) else v
            if not isinstance(v, list) or not v or any(x not in STATES for x in v):
                raise ValueError(f'state: {STATES} 중에서')
            out[key] = v
        else:
            raise ValueError(f'모르는 조건: {key}')
    predict = raw.get('predict')
    if predict not in PREDICTS:
        raise ValueError(f'predict: {PREDICTS} 중에서 (레드/블랙 고정 예측은 받지 않음)')
    name = str(raw.get('name') or '이름 없음')[:60]
    return {'name': name, 'idea': str(raw.get('idea') or '')[:300], 'when': out, 'predict': predict}


def _in(x, r):
    return (r[0] is None or x >= r[0]) and (r[1] is None or x <= r[1])


def matches(rule, f):
    for key, v in rule['when'].items():
        if key in RANGE_KEYS or key in OLD_RANGE_KEYS:
            if not _in(f[key], v):
                return False
        elif key in PREFIX_KEYS:
            if not f[key].startswith(v):
                return False
        elif key in LIST_KEYS:
            if len(f[key]) < len(v) or any(r is not None and not _in(x, r) for x, r in zip(f[key], v)):
                return False
        elif key == 'phases':
            if len(f['phases']) < len(v) or any(p is not None and p != x for x, p in zip(f['phases'], v)):
                return False
        elif key == 'state':
            if f['state'] not in v:
                return False
        elif key == 'cur_color':
            if f['cur_color'] != v:
                return False
    return True


def predict(rule, f, compare_color):
    p = rule['predict']
    if p == 'same':
        return f['cur_color']
    if p == 'flip':
        return opposite(f['cur_color'])
    if p in ('RED', 'BLACK'):
        return p
    if compare_color not in ('RED', 'BLACK'):
        return None
    return compare_color if p == 'jung' else opposite(compare_color)


def _range_text(r):
    lo, hi = r
    if lo == hi:
        return f'{lo}'
    if hi is None:
        return f'{lo} 이상'
    if lo is None:
        return f'{hi} 이하'
    return f'{lo}~{hi}'


def describe(rule):
    """사람이 읽는 조건 설명."""
    parts = []
    for key, v in rule['when'].items():
        if key in RANGE_KEYS or key in OLD_RANGE_KEYS:
            parts.append(f'{KEY_TEXT[key]} {_range_text(v)}')
        elif key == 'last_rel':
            parts.append(f'최근 색 {v} (최신 먼저, X=마지막 색)')
        elif key == 'run_types':
            parts.append(f"직전 구간 모양 {v.replace('L', '줄 ').replace('P', '1개 ').strip()} (최신 먼저)")
        elif key == 'groups':
            parts.append('직전 묶음 줄 수 ' + ', '.join('?' if r is None else _range_text(r) for r in v) + ' (최신 먼저)')
        elif key == 'match_last':
            parts.append(f"최근 정/꺽 {v.replace('J', '정').replace('K', '꺽')} (최신 먼저)")
        elif key == 'prev_runs':
            parts.append('직전 구간 길이 ' + ', '.join('?' if r is None else _range_text(r) for r in v) + ' (최신 먼저)')
        elif key == 'phases':
            parts.append('직전 조각 ' + ' ← '.join('?' if p is None else PHASE_TEXT[p] for p in v) + ' (최신 먼저)')
        elif key == 'state':
            parts.append('상황 ' + '/'.join(STATE_TEXT[s] for s in v))
        elif key == 'cur_color':
            parts.append(f"마지막 색 {'레드' if v == 'RED' else '블랙'}")
    return ' · '.join(parts) + f" → {PREDICT_TEXT[rule['predict']]}"
