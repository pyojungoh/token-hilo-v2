"""실행: python tests/test_bet_log.py"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import services.bet_log as bet_log  # noqa: E402


class BetLogTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        bet_log.BET_LOG_FILE = os.path.join(self._tmp.name, 'bet_log.jsonl')

    def tearDown(self):
        self._tmp.cleanup()

    def test_win_and_loss_lines(self):
        bet_log.add({
            'id': 'a', 'gameID': 10, 'color': 'RED', 'amount': 5000,
            'result': '', 'delta': None, 'profit': -1000, 'date': '2026-12-17', 'when': '12월 17일 01:00',
        })
        bet_log.add({
            'id': 'b', 'gameID': 10, 'color': 'RED', 'amount': 5000,
            'result': 'BLACK', 'delta': -5000, 'profit': -6000, 'date': '2026-12-17', 'when': '12월 17일 01:01',
        })
        self.assertIsNone(bet_log.add({
            'id': 'b', 'gameID': 10, 'color': 'RED', 'amount': 5000,
            'result': 'BLACK', 'delta': -5000, 'profit': -6000, 'date': '2026-12-17',
        }))
        text = bet_log.as_text()
        self.assertIn('5000원', text.replace(',', ''))
        self.assertIn('짐', text)
        self.assertEqual(bet_log.day_sum('2026-12-17'), -5000)
        months = bet_log.months()
        self.assertEqual(months[0]['key'], '2026-12')
        self.assertEqual(months[0]['profit'], -5000)
        bet_log.remove('b')
        self.assertEqual(bet_log.day_sum('2026-12-17'), 0)


if __name__ == '__main__':
    unittest.main()
