"""실행: python tests/test_balance_opp_line.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.prediction.balance_opp_line import decide  # noqa: E402


class BalanceOppLineTest(unittest.TestCase):
    def test_short_history_is_none(self):
        self.assertIsNone(decide(['RED'] * 10))

    def test_safe_on_long_series(self):
        # 검정 줄이 자주 끼고, 끝에 검정 1장으로 바뀐 형태를 흉내
        colors = []
        for _ in range(40):
            colors.extend(['RED'] * 3)
            colors.extend(['BLACK'] * 3)
        colors.append('BLACK')
        out = decide(colors)
        self.assertTrue(out is None or out['pick'] in ('RED', 'BLACK'))


if __name__ == '__main__':
    unittest.main()
