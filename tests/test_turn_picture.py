"""[사용자 요청 2026-12-25] 전환 그림 (덩어리↔퐁당) 채굴기."""
from services.analysis.turn_picture import predict
from services.prediction.analyzers import ANALYZERS, LABELS, run_all
from services.prediction.context import Context


def _flow(s):
    return [(i + 1, 'RED' if ch == 'R' else 'BLACK') for i, ch in enumerate(s)]


def test_short_flow_no_pick():
    a = predict(_flow('RRB'), k=2, min_n=1)
    assert a['pick'] is None


def test_pick_follows_history():
    # 그림 [1-1·2장째] 가 과거에 늘 '꺾임'(새 줄이 딱 2장에서 끝남)이면 꺾임 신호
    unit = 'RBRR'          # R, B 퐁당 2개 뒤 R R(2장) 끝 → 다음은 B
    s = (unit + 'B') * 8   # … RR 다음 B 로 꺾임이 반복
    flow = _flow(s + 'RBRR')   # 지금: 1-1 뒤 R 2장째
    a = predict(flow, k=2, cap=5, window=80, min_n=3, min_rate=0.6)
    assert a['pick'] == 'flip', a
    assert a['flip'] > a['same']


def test_cap_groups_long_runs():
    s = 'RRRRRRBRBRRRRRRRBRB' * 5 + 'RRRRRRR'   # 덩어리 7장째 진행 중
    a = predict(_flow(s), k=2, cap=5, window=80, min_n=3, min_rate=0.5)
    assert '5+' in a['text'] or '7장째' in a['text']


def test_registered_and_runs():
    assert 'turn_picture' in LABELS
    cards = [{'gameID': i + 1, 'color': 'RED' if (i // 3) % 2 == 0 else 'BLACK', 'number': 5} for i in range(400)]
    ctx = Context(401, cards[-100:], cards[-2], cards[-3000:], all_cards=cards)
    out = run_all(ctx, ['turn_picture'])
    assert out and out[0]['name'] == 'turn_picture'
    assert out[0]['color'] in ('RED', 'BLACK', None)
