"""실행: python tests/test_joker_loss.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.review.memory import lose_streak  # noqa: E402


class JokerLossTest(unittest.TestCase):
    def test_joker_extends_lose_streak(self):
        past = [
            {'pick': 'RED', 'actual': 'BLACK', 'hit': False, 'skip': False},
            {'pick': 'RED', 'actual': 'JOKER', 'hit': None, 'skip': False},
        ]
        self.assertEqual(lose_streak(past), 2)

    def test_skip_still_ignored(self):
        past = [
            {'pick': 'RED', 'actual': 'BLACK', 'hit': False, 'skip': False},
            {'pick': 'RED', 'actual': 'JOKER', 'hit': False, 'skip': True},
        ]
        self.assertEqual(lose_streak(past), 1)


if __name__ == '__main__':
    unittest.main()
