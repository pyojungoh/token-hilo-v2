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


def test_apply_cash_by_time(tmp_path, monkeypatch):
    """[사용자 규칙] 입금·환전은 적은 시각이 든 판 손익에 반영"""
    monkeypatch.setattr(rd, '_save', lambda: None)
    monkeypatch.setattr(rd, '_load', lambda: None)
    st = rd._blank()
    monkeypatch.setattr(rd, '_state', st)
    st['sessions'] = [
        {'date': '2026-12-21', 'start': 1000000, 'end': 1200000, 'profit': 200000, 'startedAt': 1000, 'endedAt': 2000, 'open': False},
        {'date': '2026-12-22', 'start': 1200000, 'end': 900000, 'profit': -300000, 'startedAt': 3000, 'endedAt': 4000, 'open': False},
    ]
    # 21일 판 도중 입금 10만 → 그 판 이익에서 뺌
    assert rd.apply_cash('in', 100000, 1500) == ('session', '2026-12-21')
    assert st['sessions'][0]['profit'] == 100000 and st['sessions'][0]['deposit'] == 100000
    # 22일 판 도중 환전 20만 → 그 판 손익에 더함
    assert rd.apply_cash('out', 200000, 3500) == ('session', '2026-12-22')
    assert st['sessions'][1]['profit'] == -100000
    # 판 사이 → 장부만
    assert rd.apply_cash('in', 50000, 2500) == ('ledger', None)
    # 진행 중인 판 (시작 5000 이후)
    st['sessionStartedAt'] = 5000
    assert rd.apply_cash('in', 70000, 6000) == ('live', None) and st['sessionDeposit'] == 70000
    st.update(sessionStart=1000000, tableMoney=1170000)
    rd._finish_book(True)
    assert st['sessions'][-1]['profit'] == 100000   # 117만 - 100만 - 입금 7만 = 10만


def test_unapply_cash(monkeypatch):
    """[사용자 요청 2026-12-24] 입금·환전 고치기/지우기 = 같은 시각 기준으로 되돌림"""
    monkeypatch.setattr(rd, '_save', lambda: None)
    monkeypatch.setattr(rd, '_load', lambda: None)
    st = rd._blank()
    monkeypatch.setattr(rd, '_state', st)
    st['sessions'] = [{'date': '2026-12-21', 'start': 1000000, 'end': 1200000, 'profit': 200000, 'startedAt': 1000, 'endedAt': 2000, 'open': False}]
    rd.apply_cash('in', 500000, 1500)
    assert st['sessions'][0]['profit'] == -300000
    assert rd.unapply_cash('in', 500000, 1500) == 'session'
    assert st['sessions'][0]['profit'] == 200000 and st['sessions'][0]['deposit'] == 0
    rd.apply_cash('out', 1000000, 1500)
    assert rd.unapply_cash('out', 1000000, 1500) == 'session' and st['sessions'][0]['profit'] == 200000
    assert rd.unapply_cash('in', 1000, 2500) == 'ledger'
    st['sessionStartedAt'] = 5000
    rd.apply_cash('in', 70000, 6000)
    assert rd.unapply_cash('in', 70000, 6000) == 'live' and st['sessionDeposit'] == 0


def test_reset_clears_elapsed(monkeypatch):
    """[사용자 지적 2026-12-25] 초기화 뒤 봇이 옛 판 시작 시각을 보내도 진행 시간이 다시 살아나지 않음"""
    monkeypatch.setattr(rd, '_save', lambda: None)
    monkeypatch.setattr(rd, '_load', lambda: None)
    st = rd._blank()
    monkeypatch.setattr(rd, '_state', st)
    old = 1000
    st.update(sessionStartedAt=old, sessionStart=1000000, tableMoney=1100000)
    rd.command({'action': 'reset', 'saveBook': True})
    assert st['sessionStartedAt'] == 0
    rd.report({'sessionStartedAt': old, 'running': False})          # 봇이 늦게 옛 값을 보냄
    assert st['sessionStartedAt'] == 0
    rd.report({'sessionStartedAt': 0, 'running': False})
    assert st['sessionStartedAt'] == 0
    # 예전에 이미 옛 값이 다시 들어가 버린 상태도, 봇 보고가 오면 지워짐
    st['sessionStartedAt'] = old
    rd.report({'sessionStartedAt': old, 'running': False})
    assert st['sessionStartedAt'] == 0
    # 새 판은 그대로 받음
    import time
    new = int(time.time() * 1000) + 5
    rd.report({'sessionStartedAt': new, 'running': True})
    assert st['sessionStartedAt'] == new


def test_hl_share_excluded_from_color_book(monkeypatch):
    """[2026-12-29 사용자] 보유금은 색·HL 공용 → 색 판 손익(보유 − 시작)에서 HL 이 번/잃은 돈은 뺀다. HL 리셋해도 색 손익은 안 흔들림."""
    monkeypatch.setattr(rd, '_save', lambda: None)
    monkeypatch.setattr(rd, '_load', lambda: None)
    st = rd._blank()
    monkeypatch.setattr(rd, '_state', st)
    st.update(sessionStartedAt=1, sessionStart=1000000, tableMoney=1000000, sessions=[], hlProfit=20000, hlAtStart=20000, hlSince=100)
    rd.report({'hlProfit': 50000, 'hlSince': 100, 'tableMoney': 1030000})   # HL 이 +3만 → 보유 103만, 색은 0
    # 실전 카드 '금액 리셋' → 봇이 새 since 로 0부터 다시 셈: 기준점은 차이(+3만) 유지
    rd.report({'hlProfit': 0, 'hlSince': 200, 'tableMoney': 1030000})
    assert st['hlProfit'] == 0 and st['hlAtStart'] == -30000 and st['hlSince'] == 200
    rd.report({'hlProfit': -40000, 'hlSince': 200, 'tableMoney': 990000, 'sessionProfit': 0})   # HL 이 −4만 더 → 보유 99만
    rd._finish_book(True)
    assert st['sessions'][-1]['profit'] == 0   # 99만 − 100만 − (−4만 − (−1만)) = 0 → 색은 그대로 0
