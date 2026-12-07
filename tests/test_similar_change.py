"""실행: python tests/test_similar_change.py"""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.analysis.similar_change import judge  # noqa: E402

KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 12, 7, 16, 0, tzinfo=KST)


def _cards(colors, end=None):
    end = end or NOW
    end_ts = end.timestamp()
    n = len(colors)
    cards = []
    for i, color in enumerate(colors):
        cards.append({'gameID': 10000 + i, 'color': color, 'at': end_ts - (n - 1 - i) * 21.03})
    return cards, end_ts


class SimilarChangeTest(unittest.TestCase):
    def test_continue_when_the_similar_picture_rose(self):
        # 왼쪽 1칸 빨강. 같은 15장이 오늘 오후에 한 번 더 빨강으로 이어졌다.
        past = ['BLACK'] * 14 + ['RED', 'RED']
        current = ['BLACK'] * 14 + ['RED']
        cards, now = _cards(past + current)
        hit = judge(cards, now)
        self.assertEqual(hit['pick'], 'RED')
        self.assertIn('올림', hit['why'])

    def test_stop_when_the_similar_picture_broke(self):
        past = ['BLACK'] * 14 + ['RED', 'BLACK']
        current = ['BLACK'] * 14 + ['RED']
        cards, now = _cards(past + current)
        hit = judge(cards, now)
        self.assertEqual(hit['pick'], 'BLACK')
        self.assertIn('멈춤', hit['why'])

    def test_quiet_when_the_open_run_is_longer_than_one(self):
        cards, now = _cards(['BLACK'] * 14 + ['RED', 'RED'])
        self.assertIsNone(judge(cards, now))

    def test_today_same_half_outweighs_an_older_opposite(self):
        # 10일 전 오전에는 멈췄고, 오늘 오후 같은 그림은 올렸다. 오늘은 더 무겁다.
        old_end = NOW - timedelta(days=10)
        old = _cards(['BLACK'] * 14 + ['RED', 'BLACK'], old_end)[0]
        today = _cards(['BLACK'] * 14 + ['RED', 'RED'] + ['BLACK'] * 14 + ['RED'], NOW)[0]
        # gameID 가 겹치지 않게 오늘 쪽을 뒤로 민다.
        for i, card in enumerate(today):
            card['gameID'] = 20000 + i
        hit = judge(old + today, NOW.timestamp())
        self.assertEqual(hit['pick'], 'RED')


if __name__ == '__main__':
    unittest.main()
