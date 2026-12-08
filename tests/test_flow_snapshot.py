"""실행: python tests/test_flow_snapshot.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.research.flow_snapshot import filter_seats, snapshot, text  # noqa: E402


def _line_heavy():
    """줄이 많이 나오는 판 (빨강3·검정3 반복)."""
    out, gid = [], 1
    for _ in range(15):
        for color, n in (('RED', 3), ('BLACK', 3)):
            for _i in range(n):
                out.append({'gameID': gid, 'color': color})
                gid += 1
    return out


def _pong_heavy():
    out, gid = [], 1
    for i in range(40):
        out.append({'gameID': gid, 'color': 'RED' if i % 2 == 0 else 'BLACK'})
        gid += 1
    return out


def test_line_mood_and_text():
    snap = snapshot(_line_heavy())
    assert snap['line_n'] > snap['pong_n']
    assert snap['mood'] == 'line'
    assert snap['avg_line'] >= 2
    body = text(snap)
    assert '평균 줄 길이' in body
    assert '줄↔퐁당 간격' in body
    assert '줄 우세' in body


def test_pong_mood():
    snap = snapshot(_pong_heavy())
    assert snap['pong_n'] > snap['line_n']
    assert snap['mood'] == 'pong'


def test_filter_rejects_bad_rate():
    # color_run 최근 전부 틀림 → 바닥 아래면 거절·교체 시도
    past = []
    for i in range(20):
        past.append({
            'votes': {'color_run': 'RED', 'height_phase': 'BLACK', 'balance_color': 'RED',
                      'match_run': 'RED', 'picture_color': 'RED', 'ai_research': 'RED'},
            'actual': 'BLACK',
            'hit': False,
            'skip': False,
        })
    snap = {'mood': 'line'}
    kept, notes = filter_seats(
        {'color': 'color_run', 'balance': 'balance_color', 'research': 'ai_research'},
        past, snap,
    )
    assert 'color' not in kept or kept.get('color') != 'color_run'
    assert any('거절' in n for n in notes)


def test_filter_keeps_fitting_name_without_past():
    kept, notes = filter_seats(
        {'color': 'color_run', 'match': 'match_run', 'research': 'ai_research'},
        [], {'mood': 'line'},
    )
    assert kept.get('color') == 'color_run'
    assert kept.get('match') == 'match_run'
    assert any('유지' in n for n in notes)


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
