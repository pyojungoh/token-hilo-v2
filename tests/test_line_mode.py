from services.prediction import line_mode, receiver


def test_line_mode_states():
    assert line_mode.state('RB' * 15)[0] is False                      # 퐁당뿐
    s = 'RRRRR' + 'BBBBB' + 'RRRR' + 'BB' + 'RRRRRR' + 'BBBB' + 'RR' + 'B' + 'RR'   # 30장, 긴 줄 많음
    on, ratio, why = line_mode.state(s)
    assert on is True and ratio >= 0.4
    assert line_mode.state(s + 'BR')[0] is False                       # 끝 3장 R B R → 퐁당 나옴
    assert '퐁당' in line_mode.state(s + 'BR')[2]
    assert line_mode.state(s + 'BRRBBRRBB' + 'RRB' + 'BBRR', recent=15)[0] is False   # 최근 15장 긴 줄 없음
    assert line_mode.state('RR')[0] is False


def test_flip_step_line_forces_off(tmp_path, monkeypatch):
    monkeypatch.setattr(receiver, 'FILE', str(tmp_path / 'r.json'))
    receiver.set_on(True, 1)
    ev = receiver.flip_step(5, 0.30, 0.45, 0.52, line='긴 줄 많음 (30장 중 50%)')
    assert ev[0] == 'off' and receiver.get()['on'] is False
    assert receiver.flip_step(6, 0.30, 0.45, 0.52, line='긴 줄') is None   # 이미 꺼짐: 켜지 않음
    assert receiver.get()['on'] is False
    assert receiver.flip_step(7, 0.30, 0.45, 0.52)[0] == 'on'              # 긴 줄 해제 → 조합 % 기준
    receiver.pop_events()
