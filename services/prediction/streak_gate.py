"""4연패가 나면 연구를 바로 열고, 시험 1승 전까지 쉰다.

30분 간격·하루 횟수와 상관없이 연패를 막기 위한 문이다.
승률이 낮아도 연다. 시험 중에는 픽은 만들되 참여하지 않는다.
시험에서 1승(맞은 픽)이 나오면 다음 판부터 다시 친다.
"""
import json
import os
import threading
import time

from config import DATA_DIR, STREAK_RESEARCH_AT, STREAK_RESEARCH_PICTURES
from services.analysis.flows import color_flow
from services.analysis.segments import segments

GATE_FILE = os.path.join(DATA_DIR, 'streak_gate.json')
_lock = threading.Lock()
_state = None


def _default():
    return {'phase': 'idle', 'at': 0, 'trigger_gid': None, 'streak': 0, 'why': ''}


def _load():
    global _state
    if _state is not None:
        return _state
    try:
        with open(GATE_FILE, encoding='utf-8') as f:
            _state = {**_default(), **json.load(f)}
    except (OSError, ValueError, TypeError):
        _state = _default()
    return _state


def _save():
    os.makedirs(os.path.dirname(GATE_FILE), exist_ok=True)
    tmp = GATE_FILE + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(_state, f, ensure_ascii=False)
    os.replace(tmp, GATE_FILE)


def status():
    with _lock:
        return dict(_load())


def resting():
    """연구 중이거나 시험 중이면 쉬어야 한다."""
    return _load().get('phase') in ('research', 'test')


def needs_research():
    return _load().get('phase') == 'research'


def note():
    s = _load()
    if s.get('phase') == 'research':
        return s.get('why') or '4연패라 AI가 그림을 다시 연구하는 중. 그동안 쉼'
    if s.get('phase') == 'test':
        return s.get('why') or '새 연구를 시험하는 중. 1승이 나면 다시 참여'
    return ''


def on_streak(streak, gid):
    """연패가 STREAK_RESEARCH_AT 이상이면 연구 문으로 연다. → 지금 연구를 시작해야 하면 True."""
    with _lock:
        s = _load()
        if (streak or 0) < STREAK_RESEARCH_AT:
            return False
        if s.get('phase') in ('research', 'test'):
            return s.get('phase') == 'research'
        s.update(phase='research', at=time.time(), trigger_gid=gid, streak=streak,
                 why=f'{streak}연패라 최근 그림을 다시 연구함. 시험 1승 전까지 쉼')
        _save()
        return True


def on_research_done():
    """연구 세션이 끝나면 시험으로 넘어간다."""
    with _lock:
        s = _load()
        if s.get('phase') != 'research':
            return
        s.update(phase='test', at=time.time(),
                 why='연구를 마쳐 시험 중. 맞은 픽이 한 번 나오면 다시 참여')
        _save()


def on_resolved(hit, skipped):
    """시험 중 쉰 판이 맞았으면 문을 닫는다. 다음 판부터 참여."""
    with _lock:
        s = _load()
        if s.get('phase') != 'test':
            return
        if skipped and hit is True:
            s.update(**_default())
            _save()


def force_idle():
    with _lock:
        global _state
        _state = _default()
        _save()


def _length_text(colors):
    runs = []
    for v in colors:
        if runs and runs[-1][0] == v:
            runs[-1][1] += 1
        else:
            runs.append([v, 1])
    return ' '.join(str(k) for _, k in reversed(runs))


def pictures_brief(cards_asc, n=None, streak=None):
    """최근 n장 그림·흐름을 연구 프롬프트 앞에 붙일 짧은 글."""
    n = n or STREAK_RESEARCH_PICTURES
    colored = [c for c in (cards_asc or []) if c.get('color') in ('RED', 'BLACK')][-n:]
    colors = [c['color'] for c in colored]
    lengths = _length_text(colors) if colors else '-'
    segs = segments(color_flow(colored)) if colored else []
    flow = ' → '.join(
        f"{s['label']}{' (진행)' if s.get('open') else ''}" for s in reversed(segs[-12:])
    ) or '-'
    n_streak = streak if streak is not None else (_load().get('streak') or STREAK_RESEARCH_AT)
    return (
        f'긴급: {n_streak}연패. 30분·하루 한도 무시. 승률과 무관. 연패를 끊을 규칙을 찾아라.\n'
        f'최근 {len(colored)}장 색 구간(왼쪽=최신): {lengths}\n'
        f'흐름: {flow}\n'
        f'시험 1승 전까지 쉼.'
    )


def force_skip(skip_info):
    """연구·시험 중이면 쉼으로 덮는다."""
    if not resting():
        return skip_info, bool((skip_info or {}).get('skip'))
    info = dict(skip_info or {})
    reasons = list(info.get('reasons') or [])
    msg = note()
    if msg and msg not in reasons:
        reasons = [msg] + reasons
    info.update(skip=True, reasons=reasons, note=msg or info.get('note') or '')
    return info, True