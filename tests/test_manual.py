from services.prediction import manual


def test_manual(tmp_path, monkeypatch):
    monkeypatch.setattr(manual, 'FILE', str(tmp_path / 'm.json'))
    manual.set_on(False)
    assert manual.pick_for(10) == (False, None)
    manual.choose(10, 'RED')                    # 꺼져 있으면 무시
    assert manual.pick_for(10) == (False, None)
    manual.set_on(True)
    assert manual.pick_for(10) == (True, None)  # 안 누르면 비움
    manual.choose(10, 'BLACK')
    assert manual.pick_for(10) == (True, 'BLACK')
    assert manual.pick_for(11) == (True, None)  # 다음 회차엔 다시 비움
    manual.choose(11, None)
    assert manual.pick_for(11) == (True, None)
    manual.set_on(False)
