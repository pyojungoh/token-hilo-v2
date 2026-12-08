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

    def test_stays_in_research_until_done_then_test(self):
        streak_gate.on_streak(5, 200)
        self.assertTrue(streak_gate.on_streak(6, 201))  # 아직 연구 중이면 다시 열어 달라고 True
        streak_gate.on_research_done()
        self.assertEqual(streak_gate.status()['phase'], 'test')
        self.assertTrue(streak_gate.resting())
        self.assertFalse(streak_gate.needs_research())
        self.assertFalse(streak_gate.on_streak(7, 202))  # 시험 중엔 새 연구 안 염

    def test_paper_win_while_skipping_closes_gate(self):
        streak_gate.on_streak(4, 300)
        streak_gate.on_research_done()
        streak_gate.on_resolved(False, True)   # 시험 중 실패 → 계속 쉼
        self.assertEqual(streak_gate.status()['phase'], 'test')
        streak_gate.on_resolved(True, True)    # 시험 중 1승 → 문 닫음
        self.assertEqual(streak_gate.status()['phase'], 'idle')
        self.assertFalse(streak_gate.resting())

    def test_force_skip_while_resting(self):
        info, skip = streak_gate.force_skip({'skip': False, 'reasons': []})
        self.assertFalse(skip)
        streak_gate.on_streak(4, 400)
        info, skip = streak_gate.force_skip({'skip': False, 'reasons': []})
        self.assertTrue(skip)
        self.assertTrue(any('연패' in r for r in info['reasons']))

    def test_pictures_brief_left_is_newest(self):
        # 오름차순 카드: 끝 = 최신. 왼쪽=최신이면 길이 텍스트 앞이 최신 줄.
        cards = (
            [{'gameID': i, 'color': 'RED'} for i in range(1, 4)]
            + [{'gameID': i, 'color': 'BLACK'} for i in range(4, 6)]
            + [{'gameID': 6, 'color': 'RED'}]
        )
        brief = streak_gate.pictures_brief(cards, n=50, streak=4)
        self.assertIn('왼쪽=최신', brief)
        # 최신 쪽: 빨1 검2 빨3 → "1 2 3"
        self.assertIn('1 2 3', brief)
        self.assertIn('4연패', brief)


if __name__ == '__main__':
    unittest.main()
