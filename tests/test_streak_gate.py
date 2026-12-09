"""실행: python tests/test_streak_gate.py"""
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.prediction import streak_gate  # noqa: E402


class StreakGateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        streak_gate.GATE_FILE = os.path.join(self._tmp.name, 'streak_gate.json')
        streak_gate._state = None
        # 실서비스는 긴급 연구를 꺼 두었으므로(STREAK_RESEARCH_AT=99), 문 로직만 4로 시험한다.
        self._at = mock.patch.object(streak_gate, 'STREAK_RESEARCH_AT', 4)
        self._at.start()
        streak_gate.force_idle()

    def tearDown(self):
        streak_gate.force_idle()
        self._at.stop()
        self._tmp.cleanup()

    def test_opens_research_at_four_losses(self):
        self.assertFalse(streak_gate.on_streak(3, 100))
        self.assertTrue(streak_gate.on_streak(4, 101))
        self.assertEqual(streak_gate.status()['phase'], 'research')
        self.assertTrue(streak_gate.resting())

    def test_research_done_does_not_reopen_same_streak(self):
        streak_gate.on_streak(5, 200)
        streak_gate.on_research_done()
        self.assertEqual(streak_gate.status()['phase'], 'idle')
        self.assertFalse(streak_gate.resting())
        self.assertFalse(streak_gate.on_streak(6, 201))  # 같은 연패면 다시 안 염
        self.assertFalse(streak_gate.resting())

    def test_after_win_can_open_again(self):
        streak_gate.on_streak(4, 300)
        streak_gate.on_research_done()
        self.assertFalse(streak_gate.on_streak(5, 301))
        # 연패가 끊기면 리셋
        self.assertFalse(streak_gate.on_streak(0, 302))
        self.assertTrue(streak_gate.on_streak(4, 303))
        self.assertTrue(streak_gate.resting())

    def test_abandon_resumes_betting(self):
        streak_gate.on_streak(4, 400)
        streak_gate.abandon_research()
        self.assertFalse(streak_gate.resting())
        self.assertFalse(streak_gate.on_streak(5, 401))

    def test_tick_closes_stuck_research(self):
        streak_gate.on_streak(4, 500)
        streak_gate._state['at'] = time.time() - 30
        self.assertTrue(streak_gate.tick(busy=False))
        self.assertFalse(streak_gate.resting())
        self.assertTrue(streak_gate.status()['done_for_streak'])

    def test_force_skip_only_while_research(self):
        info, skip = streak_gate.force_skip({'skip': False, 'reasons': []})
        self.assertFalse(skip)
        streak_gate.on_streak(4, 600)
        info, skip = streak_gate.force_skip({'skip': False, 'reasons': []})
        self.assertTrue(skip)
        streak_gate.on_research_done()
        info, skip = streak_gate.force_skip({'skip': False, 'reasons': []})
        self.assertFalse(skip)


if __name__ == '__main__':
    unittest.main()
