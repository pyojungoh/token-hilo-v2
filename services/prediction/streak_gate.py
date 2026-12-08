"""4연패가 나면 연구를 한 번 열고, 연구하는 동안만 쉰다.

같은 연패에서는 연구를 다시 열지 않는다. 연구가 끝나거나 막히면 바로 다시 친다.
연패가 한 번 끊긴 뒤에야 다시 긴급 연구를 열 수 있다.
"""
import json
import os
import threading
import time

from config import (
    DATA_DIR, STREAK_RESEARCH_AT, STREAK_RESEARCH_MAX_SEC, STREAK_RESEARCH_PICTURES,
)
from services.analysis.flows import color_flow
from services.analysis.segments import segments

GATE_FILE = os.path.join(DATA_DIR, 'streak_gate.json')
_lock = threading.Lock()
_state = None


def _default():
    return {
        'phase': 'idle', 'at': 0, 'trigger_gid': None, 'streak': 0, 'why': '',
        'done_for_streak': False,
    }


def _load():
    global _state
    if _state is not None:
        return _state
    try:
        with open(GATE_FILE, encoding='utf-8') as f:
            raw = {**_default(), **json.load(f)}
        # 예전에 시험 단계·끝난 뒤에도 연구로 남던 상태는 참여로 되돌린다.
        if raw.get('phase') in ('test',):
            raw = _default()
            _state = raw
            try:
                _save()
            except OSError:
                pass
        else:
            _state = raw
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
    """실제로 연구 문을 연 동안에만 쉰다."""
    return _load().get('phase') == 'research'


def needs_research():
    return _load().get('phase') == 'research'


def note():
    s = _load()
    if s.get('phase') == 'research':
        return s.get('why') or '4연패라 AI가 그림을 다시 연구하는 중. 그동안 쉼'
    return ''


def on_streak(streak, gid):
    """연패가 STREAK_RESEARCH_AT 이상이면, 이번 연패에서 아직 안 열었을 때만 연구 문을 연다.
    → 지금 연구를 시작해야 하면 True."""
    with _lock:
        s = _load()
        if (streak or 0) < STREAK_RESEARCH_AT:
            if s.get('phase') != 'idle' or s.get('done_for_streak'):
                s.update(**_default())
                _save()
            return False
        # 이번 연패에서 이미 연구를 돌렸으면 다시 열지 않는다 → 배팅 계속
        if s.get('done_for_streak'):
            return False
        if s.get('phase') == 'research':
            return True
        s.update(phase='research', at=time.time(), trigger_gid=gid, streak=streak,
                 done_for_streak=False,
                 why=f'{streak}연패라 최근 그림을 다시 연구함. 연구 중에만 쉼')
        _save()
        return True


def on_research_done():
    """연구 세션이 끝나면 문을 닫고, 같은 연패에서는 다시 열지 않는다."""
    with _lock:
        s = _load()
        if s.get('phase') != 'research' and not s.get('done_for_streak'):
            # 이미 idle 이어도 이번 연패 처리 완료로 표시
            pass
        s.update(phase='idle', at=time.time(), why='', done_for_streak=True,
                 trigger_gid=s.get('trigger_gid'), streak=s.get('streak') or 0)
        _save()


def abandon_research(why=''):
    """연구를 시작 못 했거나 멈춘 것으로 보고 바로 참여로 돌린다."""
    with _lock:
        s = _load()
        s.update(phase='idle', at=time.time(), done_for_streak=True,
                 why='', trigger_gid=s.get('trigger_gid'), streak=s.get('streak') or 0)
        _save()


def tick(busy=False):
    """연구 문이 너무 오래 열려 있으면 멈춘 것으로 보고 참여 재개. → 풀렸으면 True."""
    with _lock:
        s = _load()
        if s.get('phase') != 'research':
            return False
        age = time.time() - (s.get('at') or 0)
        # 바쁘지 않은데 문이 남아 있거나, 최대 시간을 넘기면 닫는다.
        if (not busy and age >= 15) or age >= STREAK_RESEARCH_MAX_SEC:
            s.update(phase='idle', at=time.time(), done_for_streak=True, why='')
            _save()
            return True
        return False


def on_resolved(hit, skipped):
    return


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
        f'이번 연패에서 연구 한 번. 연구 중에만 쉼. 끝나면 다시 참여.'
    )


def force_skip(skip_info):
    """연구 중일 때만 쉼으로 덮는다."""
    if not resting():
        return skip_info, bool((skip_info or {}).get('skip'))
    info = dict(skip_info or {})
    reasons = list(info.get('reasons') or [])
    msg = note()
    if msg and msg not in reasons:
        reasons = [msg] + reasons
    info.update(skip=True, reasons=reasons, note=msg or info.get('note') or '')
    return info, True
