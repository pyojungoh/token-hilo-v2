import services.remote_desk as rd


def test_cashout_live_and_last(tmp_path, monkeypatch):
    monkeypatch.setattr(rd, '_save', lambda: None)
    monkeypatch.setattr(rd, '_load', lambda: None)
    st = rd._blank()
    monkeypatch.setattr(rd, '_state', st)
    # 판 없음 · 기록 없음
    assert rd.add_cashout(100000)[0] == 'ledger'
    assert rd.add_cashout(100000, True)[0] == 'none'
    # 진행 중인 판
    st.update(sessionStartedAt=1, sessionStart=1000000, tableMoney=700000, sessions=[])
    assert rd.add_cashout(300000)[0] == 'live'
    assert st['sessionCashout'] == 300000
    rd._finish_book(True)
    row = st['sessions'][-1]
    assert row['profit'] == 0 and row['cashout'] == 300000   # 70만 - 100만 + 환전 30만 = 0
    # 판 끝난 뒤 환전 → 마지막 판 손익에 더함
    st['sessionStartedAt'] = 0
    assert rd.add_cashout(50000)[0] == 'ledger'       # 판 사이 환전: 손익 안 건드림
    assert st['sessions'][-1]['profit'] == 0
    assert rd.add_cashout(50000, True)[0] == 'last'
    assert st['sessions'][-1]['profit'] == 50000 and st['sessions'][-1]['cashout'] == 350000
