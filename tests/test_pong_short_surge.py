"""실행: python tests/test_pong_short_surge.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.pong_short_surge import decide  # noqa: E402


def _card(gid, color):
    return {'gameID': gid, 'color': color, 'joker': False}


class PongShortSurgeTest(unittest.TestCase):
    def test_empty_is_none(self):
        self.assertIsNone(decide([]))

    def test_short_then_long_open_pong(self):
        # 끝난 짧은 퐁당들(2~3) 뒤에, 열린 긴 퐁당(6) → 지금 색으로 끊기
        cards = []
        gid = 1
        # 줄
        for _ in range(3):
            cards.append(_card(gid, 'RED')); gid += 1
        # 2퐁당
        cards.append(_card(gid, 'BLACK')); gid += 1
        cards.append(_card(gid, 'RED')); gid += 1
        # 줄
        for _ in range(2):
            cards.append(_card(gid, 'BLACK')); gid += 1
        # 3퐁당
        cards.append(_card(gid, 'RED')); gid += 1
        cards.append(_card(gid, 'BLACK')); gid += 1
        cards.append(_card(gid, 'RED')); gid += 1
        # 줄
        for _ in range(2):
            cards.append(_card(gid, 'BLACK')); gid += 1
        # 2퐁당
        cards.append(_card(gid, 'RED')); gid += 1
        cards.append(_card(gid, 'BLACK')); gid += 1
        # 줄
        for _ in range(2):
            cards.append(_card(gid, 'RED')); gid += 1
        # 열린 6퐁당 (맥스 3보다 +1 초과)
        for i, c in enumerate(['BLACK', 'RED', 'BLACK', 'RED', 'BLACK', 'RED']):
            cards.append(_card(gid, c)); gid += 1
        out = decide(cards)
        self.assertIsNotNone(out)
        self.assertEqual(out['pick'], 'RED')
        self.assertGreater(out['pong'], out['recent_max'] + 1)


if __name__ == '__main__':
    unittest.main()
