"""실행: python tests/test_streak_gate.py"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.prediction import streak_gate  # noqa: E402


class StreakGateTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        streak_gate.GATE_FILE = os.path.join(self._tmp.name, 'streak_gate.json')
        streak_gate._state = None
        streak_gate.force_idle()

    def tearDown(self):
        streak_gate.force_idle()
        self._tmp.cleanup()

    def test_opens_research_at_four_losses(self):
        self.assertFalse(streak_gate.on_streak(3, 100))
        self.assertTrue(streak_gate.on_streak(4, 101))
        self.assertEqual(streak_gate.status()['phase'], 'research')
        self.assertTrue(streak_gate.resting())
        self.assertTrue(streak_gate.needs_research())

    def test_research_done_resumes_immediately(self):
        streak_gate.on_streak(5, 200)
        self.assertTrue(streak_gate.on_streak(6, 201))
        streak_gate.on_research_done()
        self.assertEqual(streak_gate.status()['phase'], 'idle')
        self.assertFalse(streak_gate.resting())
        self.assertFalse(streak_gate.needs_research())

    def test_legacy_test_phase_clears_on_load(self):
        import json
        with open(streak_gate.GATE_FILE, 'w', encoding='utf-8') as f:
            json.dump({'phase': 'test', 'why': 'old'}, f)
        streak_gate._state = None
        self.assertEqual(streak_gate.status()['phase'], 'idle')
        self.assertFalse(streak_gate.resting())

    def test_force_skip_while_resting(self):
        info, skip = streak_gate.force_skip({'skip': False, 'reasons': []})
        self.assertFalse(skip)
        streak_gate.on_streak(4, 400)
        info, skip = streak_gate.force_skip({'skip': False, 'reasons': []})
        self.assertTrue(skip)
        self.assertTrue(any('연패' in r for r in info['reasons']))
        streak_gate.on_research_done()
        info, skip = streak_gate.force_skip({'skip': False, 'reasons': []})
        self.assertFalse(skip)

    def test_pictures_brief_left_is_newest(self):
        cards = (
            [{'gameID': i, 'color': 'RED'} for i in range(1, 4)]
            + [{'gameID': i, 'color': 'BLACK'} for i in range(4, 6)]
            + [{'gameID': 6, 'color': 'RED'}]
        )
        brief = streak_gate.pictures_brief(cards, n=50, streak=4)
        self.assertIn('왼쪽=최신', brief)
        self.assertIn('1 2 3', brief)
        self.assertIn('4연패', brief)


if __name__ == '__main__':
    unittest.main()
