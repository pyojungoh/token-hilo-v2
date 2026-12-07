"""실행: python tests/test_flow_watch.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.analysis.flow_watch import decide, watch  # noqa: E402


def _colors(spec):
    """'B4' 처럼 색과 길이를 15장이 되게 편다. R/B."""
    colors = []
    for token in spec.split():
        color = 'RED' if token[0] == 'R' else 'BLACK'
        colors.extend([color] * int(token[1:]))
    return colors


class FlowWatchTest(unittest.TestCase):
    def test_long_run_still_growing_is_attach(self):
        hit = watch(_colors('R2 B2 R2 B4 R5'))
        self.assertEqual(hit['kind'], 'long_attach')

    def test_long_run_just_cut_is_drop(self):
        hit = watch(_colors('B3 R2 B1 R2 B6 R1'))
        self.assertEqual(hit['kind'], 'long_drop')

    def test_pong_then_line_repeats(self):
        hit = watch(_colors('B5 R1 B2 R1 B3 R1 B2'))
        self.assertEqual(hit['kind'], 'pong_line')

    def test_short_runs_in_a_row_are_low(self):
        hit = watch(_colors('B4 R4 B1 R2 B2 R1 B1'))
        self.assertEqual(hit['kind'], 'low_chain')

    def test_drop_uses_the_color_run_vote(self):
        info = watch(_colors('B3 R2 B1 R2 B6 R1'))
        hit = decide(info, [{'name': 'color_run', 'color': 'BLACK'}], {'color_run': '색 줄 이어짐'})
        self.assertTrue(hit['use'])
        self.assertEqual(hit['pick'], 'BLACK')
        self.assertEqual(hit['analyzer'], 'color_run')

    def test_attach_keeps_the_current_pick(self):
        info = watch(_colors('R2 B2 R2 B4 R5'))
        hit = decide(info, [{'name': 'situation', 'color': 'RED'}])
        self.assertFalse(hit['use'])
        self.assertIsNone(hit['pick'])

    def test_drop_without_a_vote_does_not_force_a_pick(self):
        info = watch(_colors('B3 R2 B1 R2 B6 R1'))
        hit = decide(info, [], {'color_run': '색 줄 이어짐'})
        self.assertFalse(hit['use'])
        self.assertIn('말을 아껴', hit['why'])


if __name__ == '__main__':
    unittest.main()
