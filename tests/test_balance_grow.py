"""실행: python tests/test_balance_grow.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.balance_grow import decide  # noqa: E402


class BalanceGrowTest(unittest.TestCase):
    def test_needs_keep_and_run_on_grow(self):
        # 기록이 짧으면 말이 없음
        self.assertIsNone(decide(['RED'] * 5))

    def test_returns_dict_or_none(self):
        # 임의 긴 수열이라도 깨지지 않음
        colors = (['RED', 'RED', 'BLACK'] * 40) + ['BLACK'] * 6
        out = decide(colors)
        self.assertTrue(out is None or out['pick'] in ('RED', 'BLACK'))


if __name__ == '__main__':
    unittest.main()
