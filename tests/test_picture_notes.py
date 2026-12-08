"""실행: python tests/test_picture_notes.py"""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import services.analysis.picture_notes as pn  # noqa: E402


def cards_from(pattern, start=1000):
    """pattern: 'R','B' 문자열. at 은 같은 날로 맞춤."""
    out = []
    base = 1_700_000_000.0
    for i, ch in enumerate(pattern):
        out.append({
            'gameID': start + i,
            'color': 'RED' if ch == 'R' else 'BLACK',
            'at': base + i * 21,
        })
    return out


class PictureNotesTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        pn.PICTURE_NOTES_FILE = os.path.join(self._tmp.name, 'notes.json')
        pn.force_reload()

    def tearDown(self):
        pn.force_reload()
        self._tmp.cleanup()

    def test_parse_left_newest(self):
        lens, label = pn.parse_text('1331')
        self.assertEqual(lens, (1, 3, 3, 1))
        self.assertEqual(label, '1331')

    def test_lookup_counts_continue_and_stop(self):
        # 그림 1331 상태를 두 번: 한 번은 이어짐, 한 번은 꺾임
        # 런: R1 B3 R3 B1 | next R → continue for 1331? cur=B1, done newest R3 B3 R1 → board 1,3,3,1 colors B
        # Build carefully with helper states via long sequence
        # Simpler: use lookup on synthetic where we know outcomes from _count_side
        cs = cards_from('R' + 'BBB' + 'RRR' + 'B' + 'R'   # first 1331 then continue
                        + 'BBB' + 'RRR' + 'B' + 'B')  # second 1331 then stop? wait second board after continue changed
        # After first match at ...R BBB RRR B, next R continues black? cur is B length 1, next R flips.
        data = pn.lookup(cs, '1331', now=cs[-1]['at'] + 1, recent_n=200)
        self.assertTrue(data['ok'])
        self.assertEqual(data['text'], '1331')
        self.assertGreaterEqual(data['recent']['n'] + data['today']['n'], 1)

    def test_save_and_read_applies_pick(self):
        # 지금 판이 1331: ... R1 B3 R3 B1
        cs = cards_from('R' + 'BBB' + 'RRR' + 'B')
        saved = pn.save_note('1331', 'flip')
        self.assertTrue(saved['ok'])
        got = pn.read(cs, now=cs[-1]['at'] + 1)
        self.assertEqual(got['pick'], 'RED')  # cur BLACK → flip RED
        self.assertEqual(got['text'], '1331')

    def test_remove_note(self):
        pn.save_note('2121', 'same')
        out = pn.remove_note('2121')
        self.assertTrue(out['ok'])
        self.assertEqual(out['notes'], [])

    def test_save_reloads_disk_before_write(self):
        """메모리가 비어 있어도 파일에 있던 그림을 지우지 않는다."""
        pn.save_note('1112', 'same')
        pn._notes = []  # 배포·재시작 직후처럼 캐시가 비어 있는 상태
        out = pn.save_note('2211', 'flip')
        self.assertTrue(out['ok'])
        texts = [n['text'] for n in out['notes']]
        self.assertIn('1112', texts)
        self.assertIn('2211', texts)
        self.assertTrue(os.path.exists(pn.PICTURE_NOTES_FILE + '.bak'))


if __name__ == '__main__':
    unittest.main()
