"""실행: python tests/test_recency.py"""
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.prediction.recency import judge, pull, stamp_ultra  # noqa: E402

KST = timezone(timedelta(hours=9))
NOW = datetime(2026, 12, 5, 16, 0, tzinfo=KST)


def _cards(colors, end=None, step=21.03, start_gid=10000):
    end = end or NOW
    end_ts = end.timestamp()
    n = len(colors)
    cards = []
    for i, color in enumerate(colors):
        cards.append({
            'gameID': start_gid + i,
            'color': color,
            'at': end_ts - (n - 1 - i) * step,
        })
    return cards, end_ts


def _match_cards(symbols, compare_color):
    """정/꺽만 있는 카드. 15회 전 비교 카드만 색이 있다."""
    cards, now = _cards(['RED'] * len(symbols))
    for c, sym in zip(cards, symbols):
        c['color'] = None
        c['match'] = sym
    want = cards[-1]['gameID'] + 1 - 15
    for c in cards:
        if c['gameID'] == want:
            c['color'] = compare_color
    return cards, now


def _at(hour, minute=0, day=5):
    return datetime(2026, 12, day, hour, minute, tzinfo=KST).timestamp()


class RecencyTests(unittest.TestCase):
    def test_recent_50_outweighs_older_opposite(self):
        # 오래된 구간은 R 다음이 B. 최근 40장은 R이 이어진다.
        colors = ['R', 'B'] * 150
        colors = ['RED' if c == 'R' else 'BLACK' for c in colors] + ['RED'] * 40
        cards, now = _cards(colors)
        got = judge(cards, now)
        self.assertIsNotNone(got)
        self.assertEqual(got['pick'], 'RED')
        self.assertIn('최근 50회', got['why'])

    def test_recent_50_beats_earlier_same_afternoon(self):
        # 오후 초반은 R 다음 R 이 많고, 최근 50회만 R 다음 B.
        early = []
        for i in range(80):
            early.append({'gameID': 20000 + i, 'color': 'RED' if i % 2 == 0 else 'RED',
                          'at': _at(13, 0) + i * 21.03})
        # 짝만 R→R 가 되게: 전부 RED 면 R 다음 R.
        recent = []
        base = _at(15, 40)
        for i in range(50):
            recent.append({'gameID': 21000 + i, 'color': 'RED' if i % 2 == 0 else 'BLACK', 'at': base + i * 21.03})
        # 최근은 R B 반복 → R 다음은 B. 끝 카드가 R 이도록 51장.
        if recent[-1]['color'] != 'RED':
            recent.append({'gameID': 21000 + len(recent), 'color': 'RED', 'at': base + len(recent) * 21.03})
        cards = early + recent
        got = judge(cards, recent[-1]['at'])
        self.assertEqual(got['pick'], 'BLACK')

    def test_afternoon_outweighs_morning_when_recent_agrees(self):
        cards = []
        gid = 30000
        # 오전: R 다음 B 40번
        t = _at(9, 0)
        for _ in range(40):
            cards.append({'gameID': gid, 'color': 'RED', 'at': t})
            gid += 1
            t += 30
            cards.append({'gameID': gid, 'color': 'BLACK', 'at': t})
            gid += 1
            t += 30
        # 오후, 최근 포함: R 다음 R 40장
        t = _at(15, 0)
        for i in range(40):
            cards.append({'gameID': gid, 'color': 'RED', 'at': t + i * 21.03})
            gid += 1
        got = judge(cards, cards[-1]['at'])
        self.assertEqual(got['pick'], 'RED')
        self.assertIn('오후', got['why'])

    def test_today_outweighs_yesterday(self):
        cards = []
        gid = 40000
        t = _at(15, 0, day=4)
        for _ in range(100):
            cards.append({'gameID': gid, 'color': 'RED', 'at': t})
            gid += 1
            t += 20
            cards.append({'gameID': gid, 'color': 'BLACK', 'at': t})
            gid += 1
            t += 20
        t = _at(15, 0, day=5)
        for i in range(40):
            cards.append({'gameID': gid, 'color': 'RED', 'at': t + i * 21.03})
            gid += 1
        got = judge(cards, cards[-1]['at'])
        self.assertEqual(got['pick'], 'RED')

    def test_day_long_repeat_is_ultra(self):
        cards = []
        gid = 50000
        # 9시부터 16시까지 R 이 이어지는 표본을 시간대에 흩뿌리고, 최근 50회도 R.
        hours = [9, 10, 11, 13, 14, 15]
        for h in hours:
            t = _at(h, 10)
            for i in range(8):
                cards.append({'gameID': gid, 'color': 'RED', 'at': t + i})
                gid += 1
        t = _at(15, 50)
        for i in range(30):
            cards.append({'gameID': gid, 'color': 'RED', 'at': t + i * 21.03})
            gid += 1
        got = judge(cards, cards[-1]['at'])
        self.assertEqual(got['pick'], 'RED')
        self.assertTrue(got['ultra'])
        self.assertIn('초강', got['why'])

    def test_one_hour_burst_is_not_ultra(self):
        colors = ['BLACK', 'RED'] * 80 + ['RED'] * 40
        cards, now = _cards(colors)
        got = judge(cards, now)
        self.assertEqual(got['pick'], 'RED')
        self.assertFalse(got['ultra'])

    def test_thin_history_returns_none(self):
        cards, now = _cards(['RED', 'BLACK'] * 5)
        self.assertIsNone(judge(cards, now))

    def test_jung_line_follows_the_card_fifteen_back(self):
        cards, now = _match_cards('꺽' * 120 + '정' * 40, 'RED')
        got = judge(cards, now)
        self.assertEqual(got['pick'], 'RED')
        self.assertIn('정/꺽', got['why'])
        self.assertIn('15회 전', got['why'])

    def test_kkeok_line_takes_the_opposite_color(self):
        cards, now = _match_cards('정' * 120 + '꺽' * 40, 'RED')
        got = judge(cards, now)
        self.assertEqual(got['pick'], 'BLACK')
        self.assertIn('꺽', got['why'])

    def test_pull_and_ultra_stamp(self):
        info = {'pick': 'BLACK', 'ultra': True}
        self.assertEqual(pull('RED', 'switch', info), ('BLACK', 'recent'))
        self.assertEqual(pull('BLACK', 'switch', info), ('BLACK', 'switch'))
        self.assertEqual(stamp_ultra('BLACK', 'recent', info), ('BLACK', 'day', True))
        self.assertEqual(stamp_ultra('BLACK', 'ride', info), ('BLACK', 'ride', True))
        self.assertEqual(stamp_ultra('RED', 'ride', info), ('RED', 'ride', False))


if __name__ == '__main__':
    unittest.main()
