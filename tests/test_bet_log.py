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
        text = bet_log.as_text()
        self.assertIn('5,000원', text)
        self.assertIn('→', text)
        self.assertIn('❌', bet_log.add({
            'id': 'c', 'gameID': 11, 'color': 'BLACK', 'amount': 5000,
            'result': '', 'sent': False, 'delta': None, 'profit': -6000, 'date': '2026-12-17',
        })['line'])
        again = bet_log.add({
            'id': 'b', 'gameID': 10, 'color': 'RED', 'amount': 5000,
            'result': 'BLACK', 'delta': -5000, 'profit': -6000, 'date': '2026-12-17',
        })
        self.assertEqual(again['id'], 'b')
        self.assertEqual(len(bet_log.recent(10)), 3)
        self.assertEqual(bet_log.day_sum('2026-12-17'), -5000)
        months = bet_log.months()
        self.assertEqual(months[0]['key'], '2026-12')
        self.assertEqual(months[0]['profit'], -5000)
        bet_log.remove('b')
        self.assertEqual(bet_log.day_sum('2026-12-17'), 0)

    def test_seconds_from_saved_time(self):
        row = bet_log.add({
            'id': 'd', 'gameID': 12, 'color': 'RED', 'amount': 5000,
            'result': 'RED', 'delta': 5000, 'profit': 0, 'at': 1765900923000,
        })
        self.assertIn('01:02:03', row['line'])
        self.assertEqual(len(bet_log.all_rows()), 1)


if __name__ == '__main__':
    unittest.main()
