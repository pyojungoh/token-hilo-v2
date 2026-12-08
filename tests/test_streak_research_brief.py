"""실행: python tests/test_streak_research_brief.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.streak_research_brief import build  # noqa: E402


def _cards():
    out = []
    gid = 1
    # 빨강3 검정1 반복 + match
    for i in range(20):
        for color, n in (('RED', 3), ('BLACK', 1)):
            for _ in range(n):
                prev = out[-15]['color'] if len(out) >= 15 else None
                match = None if prev is None else (prev == color)
                out.append({'gameID': gid, 'color': color, 'match': match})
                gid += 1
    return out


def test_brief_has_graphs_and_tasks():
    text = build(_cards(), streak=4)
    assert '긴급: 4연패' in text
    assert '카드 색 30칸' in text
    assert '정/꺽 30칸' in text
    assert '지금 흐름 숫자' in text
    assert '평균 줄 길이' in text
    assert '줄↔퐁당 간격' in text
    assert '지금 켜져 있는 연구 규칙' in text
    assert '지금 지휘가 앉힌 분석기' in text
    assert 'seats' in text
    assert '왼쪽=가장 최근' in text
    assert '서버가 지금 그림·최근 성적으로 자리를 다시 걸러' in text


if __name__ == '__main__':
    test_brief_has_graphs_and_tasks()
    print('ok')
