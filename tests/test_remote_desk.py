"""실행: python tests/test_remote_desk.py"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import services.remote_desk as desk  # noqa: E402


class RemoteDeskTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        desk.DESK_FILE = os.path.join(self._tmp.name, 'desk.json')
        desk.force_reload()

    def tearDown(self):
        self._tmp.cleanup()

    def test_begin_raises_action_once(self):
        first = desk.command({'betAmount': 10000, 'action': 'begin'})
        self.assertTrue(first['running'])
        self.assertFalse(first['paused'])
        self.assertEqual(first['actionId'], 1)
        second = desk.command({'betAmount': 20000})
        self.assertEqual(second['actionId'], 1)
        self.assertEqual(second['betAmount'], 20000)
        self.assertTrue(second['running'])

    def test_bad_amount_is_ignored(self):
        desk.command({'betAmount': 10000})
        kept = desk.command({'betAmount': 1})
        self.assertEqual(kept['betAmount'], 10000)

    def test_report_does_not_start(self):
        desk.command({'action': 'pause'})
        told = desk.report({'betState': '배팅 중', 'sessionProfit': 5000, 'bettingNow': True, 'color': 'RED'})
        self.assertFalse(told['running'])
        self.assertEqual(told['betState'], '배팅 중')
        self.assertEqual(told['color'], 'RED')
        self.assertTrue(told['computerAt'] > 0)


if __name__ == '__main__':
    unittest.main()
