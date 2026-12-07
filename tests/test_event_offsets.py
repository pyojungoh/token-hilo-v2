"""실행: python tests/test_event_offsets.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from services.timing.event_offsets import EventCalibration, with_events  # noqa: E402

TIMING = {'period': 21.0, 'last_result_at': 1000.0, 'next_result_at': 1021.0, 'arrival_lag': 0.5, 'samples': 5,
          'precision': 0.2}


def test_bet_start_defaults_after_card_open_and_before_close():
    info = EventCalibration().info(TIMING)
    assert info['card_open']['source'] == 'auto'
    assert info['bet_start']['lead'] < info['card_open']['lead']
    assert info['bet_close']['lead'] > info['card_open']['lead']
    timed = with_events(TIMING, EventCalibration())
    assert timed['next_bet_start_at'] > timed['next_card_open_at']
    assert timed['next_bet_close_at'] < timed['next_result_at']


def test_click_after_card_open_is_kept():
    cal = EventCalibration()
    # 카드(결과) 8초 뒤 클릭 → 가장 가까운 결과는 방금 결과, lead 는 음수
    sample = cal.add_click('bet_start', TIMING['last_result_at'] + 8, TIMING)
    assert sample is not None and sample < 0
    assert cal.info(TIMING)['bet_start']['source'] == 'manual'


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn()
            print('통과', name)
