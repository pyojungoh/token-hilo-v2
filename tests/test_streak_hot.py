"""실행: python tests/test_streak_hot.py"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.prediction.streak_hot import decide  # noqa: E402


def past_hits(name, hits):
    """hits = [True, False, ...] → past entries where that analyzer voted RED/BLACK."""
    out = []
    for h in hits:
        out.append({
            'actual': 'RED' if h else 'BLACK',
            'votes': {name: 'RED'},
        })
    return out


class StreakHotTest(unittest.TestCase):
    def test_ignored_below_three(self):
        self.assertIsNone(decide(2, [{'name': 'a', 'color': 'RED'}], past_hits('a', [True] * 20)))

    def test_picks_hottest(self):
        past = past_hits('good', [True] * 16) + past_hits('bad', [False] * 16)
        # interleave so both have history; rebuild properly
        past = []
        for i in range(20):
            past.append({
                'actual': 'RED',
                'votes': {'good': 'RED', 'bad': 'BLACK'},
            })
        votes = [{'name': 'good', 'color': 'BLACK'}, {'name': 'bad', 'color': 'RED'}]
        got = decide(3, votes, past, {'good': '좋은애', 'bad': '나쁜애'})
        self.assertEqual(got['pick'], 'BLACK')
        self.assertEqual(got['name'], 'good')
        self.assertIn('연패', got['why'])


if __name__ == '__main__':
    unittest.main()
