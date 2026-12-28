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

    def test_phone_saves_timer_and_named_martin(self):
        told = desk.command({
            'stopTimerOn': True,
            'stopTimerMin': 15,
            'martinCustom': True,
            'martinBookId': 'm-1',
            'martinPlan': [5000, 10000],
            'martinBooks': [{'id': 'm-1', 'name': '짧게', 'plan': [5000, 10000, 1]}],
        })
        self.assertTrue(told['stopTimerOn'])
        self.assertEqual(told['stopTimerMin'], 15)
        self.assertTrue(told['martinBooksSet'])
        self.assertEqual(told['martinBooks'][0]['name'], '짧게')
        self.assertEqual(told['martinBooks'][0]['plan'][0], 5000)
        self.assertEqual(told['martinBooks'][0]['plan'][2], 0)
        self.assertEqual(len(told['martinBooks'][0]['plan']), 10)
        kept = desk.command({'betAmount': 10000})
        self.assertEqual(kept['martinBooks'][0]['name'], '짧게')
        self.assertTrue(kept['stopTimerOn'])

    def test_phone_keeps_sessions_and_telegram(self):
        told = desk.command({
            'sessions': [{'date': '2026-12-17', 'start': 10000, 'profit': -5000, 'wagered': 15000, 'open': True}],
            'telegramToken': '123:abc',
            'telegramChat': '42',
            'telegramGoal': False,
        })
        self.assertTrue(told['sessionsSet'])
        self.assertEqual(told['sessions'][0]['profit'], -5000)
        self.assertEqual(told['sessions'][0]['end'], 5000)
        self.assertEqual(told['sessions'][0]['hit50'], 0)
        self.assertEqual(told['telegramToken'], '123:abc')
        self.assertFalse(told['telegramGoal'])
        kept = desk.command({'betAmount': 10000})
        self.assertEqual(kept['sessions'][0]['start'], 10000)
        self.assertEqual(kept['telegramChat'], '42')
        told = desk.report({'memos': [{'title': '쪽지', 'body': '안녕', 'at': ''}]})
        self.assertEqual(told['memos'][0]['body'], '안녕')
        self.assertEqual(told['telegramToken'], '123:abc')

    def test_session_keeps_time_and_sum(self):
        told = desk.command({
            'sessions': [{
                'date': '2026-12-17',
                'start': 1000000,
                'profit': 50000,
                'wagered': 80000,
                'end': 1050000,
                'elapsed': 3600000,
                'hit50': 1200000,
                'hit100': 0,
                'open': False,
            }],
        })
        row = told['sessions'][0]
        self.assertEqual(row['end'], 1050000)
        self.assertEqual(row['elapsed'], 3600000)
        self.assertEqual(row['hit50'], 1200000)
        self.assertEqual(row['hit100'], 0)
        self.assertFalse(row['open'])

    def test_begin_uses_balance_not_deposit(self):
        desk.report({'tableMoney': 3456789})
        told = desk.command({'bookStart': 2000000, 'action': 'begin'})
        self.assertEqual(told['bookStart'], 2000000)
        self.assertEqual(told['sessionStart'], 3456789)
        kept = desk.command({'sessionStart': None, 'sessionStartedAt': 5000, 'running': True, 'deskActionId': told['actionId']})
        self.assertEqual(kept['sessionStart'], 3456789)
        cleared = desk.command({'action': 'reset'})
        self.assertIsNone(cleared['sessionStart'])
        self.assertEqual(cleared['bookStart'], 2000000)
        self.assertEqual(cleared['sessionStartedAt'], 0)

    def test_reset_saves_balance_not_deposit(self):
        desk.report({'tableMoney': 1500000, 'sessionStartedAt': 1000, 'sessionProfit': 10, 'sessionWagered': 5000})
        desk.command({'bookStart': 2000000, 'action': 'begin'})
        desk.report({'tableMoney': 1530000, 'sessionStartedAt': 1000, 'sessionProfit': 10})
        saved = desk.command({'action': 'reset', 'saveBook': True})
        self.assertEqual(saved['bookStart'], 2000000)
        self.assertEqual(saved['sessions'][-1]['start'], 1500000)
        self.assertEqual(saved['sessions'][-1]['end'], 1530000)
        self.assertEqual(saved['sessions'][-1]['profit'], 30000)
        desk.report({'tableMoney': 1530000, 'sessionStartedAt': 2000})
        desk.command({'action': 'begin'})
        dropped = desk.command({'action': 'reset', 'saveBook': False})
        self.assertEqual(len(dropped['sessions']), 1)

    def test_reset_does_not_invent_start_from_end_balance(self):
        desk.command({'bookStart': 2000000, 'action': 'begin'})
        desk.report({'tableMoney': 1530000, 'sessionStartedAt': 1000, 'sessionProfit': 10, 'sessionWagered': 5000})
        saved = desk.command({'action': 'reset', 'saveBook': True})
        self.assertEqual(saved['sessions'], [])

    def test_first_balance_before_a_bet_becomes_the_start(self):
        desk.command({'action': 'begin'})
        self.assertIsNone(desk.public()['sessionStart'])
        told = desk.report({'tableMoney': 1400000, 'sessionWagered': 0, 'sessionProfit': 0, 'bettingNow': False})
        self.assertEqual(told['sessionStart'], 1400000)
        desk.report({'tableMoney': 1410000, 'sessionWagered': 5000, 'sessionProfit': 10000})
        saved = desk.command({'action': 'reset', 'saveBook': True})
        self.assertEqual(saved['sessions'][-1]['start'], 1400000)
        self.assertEqual(saved['sessions'][-1]['end'], 1410000)
        self.assertEqual(saved['sessions'][-1]['profit'], 10000)

    def test_later_balance_does_not_replace_the_start(self):
        desk.report({'tableMoney': 1400000})
        desk.command({'action': 'begin'})
        kept = desk.command({'sessionStart': 0, 'sessionStartedAt': 1000, 'running': True, 'deskActionId': 1})
        self.assertEqual(kept['sessionStart'], 1400000)
        desk.report({'tableMoney': 1390000, 'sessionStartedAt': 1000, 'sessionWagered': 5000, 'sessionProfit': -10000})
        saved = desk.command({'action': 'reset', 'saveBook': True})
        self.assertEqual(saved['sessions'][-1]['start'], 1400000)
        self.assertEqual(saved['sessions'][-1]['end'], 1390000)
        self.assertEqual(saved['sessions'][-1]['profit'], -10000)

    def test_old_books_do_not_replace_the_saved_close(self):
        desk.report({'tableMoney': 1400000})
        desk.command({'action': 'begin'})
        desk.report({'tableMoney': 1450000, 'sessionStartedAt': 1000})
        saved = desk.command({'action': 'reset', 'saveBook': True})
        self.assertEqual(saved['sessions'][-1]['profit'], 50000)
        pushed = desk.command({
            'deskActionId': saved['actionId'],
            'sessions': [{'date': saved['sessions'][-1]['date'], 'start': 2000000, 'profit': 0, 'end': 1450000, 'open': False}],
        })
        self.assertEqual(pushed['sessions'][-1]['start'], 1400000)
        self.assertEqual(pushed['sessions'][-1]['profit'], 50000)

    def test_old_snapshot_does_not_stop_a_newer_start(self):
        started = desk.command({'action': 'begin'})
        self.assertTrue(started['running'])
        kept = desk.command({'running': False, 'paused': False, 'deskActionId': 0})
        self.assertTrue(kept['running'])
        self.assertFalse(kept['paused'])
        stopped = desk.command({
            'running': False,
            'paused': True,
            'deskActionId': started['actionId'],
        })
        self.assertFalse(stopped['running'])
        self.assertTrue(stopped['paused'])

    def test_win_stop_waits_without_pausing(self):
        desk.command({'action': 'begin', 'betMode': 'martin'})
        told = desk.command({'action': 'winStop', 'stopAfterWin': True})
        self.assertTrue(told['running'])
        self.assertFalse(told['paused'])
        self.assertTrue(told['stopAfterWin'])
        self.assertEqual(told['action'], 'winStop')
        kept = desk.command({'running': False, 'stopAfterWin': False, 'deskActionId': 0})
        self.assertTrue(kept['running'])
        self.assertTrue(kept['stopAfterWin'])
        stopped = desk.command({'action': 'pause'})
        self.assertFalse(stopped['running'])
        self.assertFalse(stopped['stopAfterWin'])

    def test_pause_keeps_the_frozen_clock(self):
        desk.command({'action': 'begin'})
        told = desk.report({'sessionStartedAt': 1000, 'sessionPausedAt': 46000, 'betState': '일시정지'})
        self.assertEqual(told['sessionPausedAt'], 46000)
        kept = desk.report({'betState': '대기'})
        self.assertEqual(kept['sessionPausedAt'], 46000)
        again = desk.report({'sessionPausedAt': 0, 'sessionStartedAt': 5000})
        self.assertEqual(again['sessionPausedAt'], 0)
        self.assertEqual(again['sessionStartedAt'], 5000)

    def test_martin_reset_returns_to_first_amount(self):
        desk.report({'martinStep': 3})
        told = desk.command({'action': 'martinReset'})
        self.assertEqual(told['martinStep'], 0)
        self.assertEqual(told['action'], 'martinReset')
        self.assertEqual(told['actionId'], 1)
        again = desk.command({'betAmount': 10000})
        self.assertEqual(again['martinStep'], 0)
        self.assertEqual(again['actionId'], 1)

    def test_report_does_not_start(self):
        desk.command({'action': 'pause'})
        told = desk.report({'betState': '배팅 중', 'sessionProfit': 5000, 'bettingNow': True, 'color': 'RED'})
        self.assertFalse(told['running'])
        self.assertEqual(told['betState'], '배팅 중')
        self.assertEqual(told['color'], 'RED')
        self.assertTrue(told['computerAt'] > 0)


if __name__ == '__main__':
    unittest.main()


class ActiveComputerTest(unittest.TestCase):
    """[사용자 요청 2026-12-28] 한 번에 한 컴퓨터만 채굴 · 이어받기."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        desk.DESK_FILE = os.path.join(self._tmp.name, 'desk.json')
        desk.force_reload()

    def tearDown(self):
        self._tmp.cleanup()
        desk.force_reload()   # 다음 테스트에 부스트 단계·running 이 남지 않게

    def test_first_reporter_becomes_active_and_others_are_ignored(self):
        a = desk.report({'computer': 'pc-a', 'computerName': '사무실', 'martinStep': 3})
        self.assertEqual(a['activeComputer'], 'pc-a')
        self.assertEqual(a['martinStep'], 3)
        b = desk.report({'computer': 'pc-b', 'computerName': '집', 'martinStep': 0})
        self.assertEqual(b['activeComputer'], 'pc-a')
        self.assertEqual(b['martinStep'], 3)   # 대기 컴퓨터는 상태를 못 덮는다

    def test_takeover_switches_active_and_keeps_progress(self):
        desk.command({'action': 'begin'})
        desk.report({'computer': 'pc-a', 'computerName': '사무실', 'martinStep': 4, 'sessionProfit': -50000})
        out = desk.command({'takeover': {'id': 'pc-b', 'name': '집'}})
        self.assertEqual(out['activeComputer'], 'pc-b')
        self.assertEqual(out['action'], 'takeover')
        self.assertEqual(out['martinStep'], 4)
        self.assertTrue(out['running'])
        later = desk.report({'computer': 'pc-a', 'martinStep': 0})
        self.assertEqual(later['martinStep'], 4)   # 이전 컴퓨터는 이제 대기

    def test_stale_active_is_replaced(self):
        desk.report({'computer': 'pc-a', 'martinStep': 2})
        with desk._lock:
            desk._state['activeAt'] = 0
        out = desk.report({'computer': 'pc-b', 'computerName': '집', 'martinStep': 1})
        self.assertEqual(out['activeComputer'], 'pc-b')
