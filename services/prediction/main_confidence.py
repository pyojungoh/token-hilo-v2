"""메인 픽 확신 (픽 근거).
픽이 지금 색을 따르고, 그 픽을 낸 방식이 최근에도 잘 맞으면 높음. 아니면 낮음.
past 항목: pick_method, hit (대상 회차 이전)."""
from config import CONF_METHOD_MIN_N, CONF_METHOD_RATE, CONF_METHOD_WINDOW


def grade(pick, method, last_color, past):
    follow = last_color in ('RED', 'BLACK') and pick == last_color
    hits = []
    for p in reversed(past or ()):
        if p.get('pick_method') != method or p.get('hit') is None:
            continue
        hits.append(1 if p['hit'] else 0)
        if len(hits) >= CONF_METHOD_WINDOW:
            break
    n = len(hits)
    rate = round(sum(hits) / n, 4) if n >= CONF_METHOD_MIN_N else None
    high = bool(follow and rate is not None and rate >= CONF_METHOD_RATE)
    return {
        'grade': '높음' if high else '낮음',
        'score': rate,
        'top': None,
        'signals': {
            'follow': int(bool(follow)),
            'method': method or '?',
            'method_rate': rate,
            'method_n': n,
        },
    }
