"""실행: python tests/test_cash_ledger.py"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import services.cash_ledger as cl  # noqa: E402


class CashLedgerTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        cl.CASH_LEDGER_FILE = os.path.join(self._tmp.name, 'cash.jsonl')

    def tearDown(self):
        self._tmp.cleanup()

    def test_add_deposit_and_withdraw(self):
        a = cl.add('in', '100000', '충전')
        self.assertTrue(a['ok'])
        b = cl.add('출금', 30000, '')
        self.assertTrue(b['ok'])
        self.assertEqual(b['deposit'], 100000)
        self.assertEqual(b['withdraw'], 30000)
        self.assertEqual(b['net'], 70000)
        self.assertEqual(len(b['rows']), 2)

    def test_remove_row(self):
        a = cl.add('in', 5000)
        rid = a['row']['id']
        out = cl.remove(rid)
        self.assertTrue(out['ok'])
        self.assertEqual(out['n'], 0)


if __name__ == '__main__':
    unittest.main()
