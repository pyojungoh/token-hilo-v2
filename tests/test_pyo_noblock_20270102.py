"""[2027-01-02 01:28 사용자 "연패 중에 뭔가 막는 게 있으면 다 꺼"]
01:14~01:21 다운(−49.5C)에서 정방향이 맞은 블록을 표마왕 규칙의 '연패 중 3퐁당 진행' 대기로 쉬었다.
서버 옵션 pyo_pong_run 을 끄면 연속 실패 중(1번 이상)에는 퐁당 대기를 하지 않는다. 기본(켬)은 예전과 같다."""
from services import pyo_rule as P
from services import practice_engine2 as E2


def _pr(seq):
    c = {'R': 'RED', 'B': 'BLACK'}
    return [{'gid': 1000 + i, 'actual': c[x], 'combo_w': 0.5, 'combo_100r': 0.5, 'since': 1, 'jk': 0, 'normal': 'RED', 'recv': 'BLACK'} for i, x in enumerate(seq)]


SEQ = 'RBRBRR' + 'BRBRBB' + 'RBRBRR' + 'BRBR' + 'R'      # 4퐁당 이상이 세 번 지나간 뒤 다시 번갈아 나오는 중 · 마지막 한 장은 판단할 블록


def test_default_keeps_old_pong_rest():
    st = P.State(_pr(SEQ), {}); i = len(SEQ) - 1
    assert st._alt(i) >= 3 and st._long_pong(i)
    assert '연패 중' in (st.peek(i, 2)[0] or '')            # 2연속 실패 중 + 퐁당 진행 → 쉼 (예전 그대로)
    assert '긴 퐁당 구간' in (st.peek(i, 1)[0] or '')        # 1번 틀린 상태 + 긴 퐁당 구간 → 쉼 (예전 그대로)
    assert '긴 퐁당 구간' in (st.peek(i, 0)[0] or '')


def test_no_pong_rest_while_losing_when_switched_off():
    st = P.State(_pr(SEQ), {'pong_in_run': False}); i = len(SEQ) - 1
    assert st.peek(i, 2)[0] is None and st.peek(i, 1)[0] is None and st.peek(i, 5)[0] is None      # 연속 실패 중엔 퐁당으로 안 막음
    assert '긴 퐁당 구간' in (st.peek(i, 0)[0] or '')        # 새로 시작하는 판의 긴 퐁당 구간 대기는 그대로


def test_server_option_reaches_the_rule():
    from services.prediction import rules
    assert rules.SPEC['pyo_pong_run'][0] is True and rules.SPEC['pyo_pong_run'][1] == 'recv'      # 기본은 켬(예전과 같음)
    assert E2.base_cfg({}, False)['pyo_base'] == {'pong_in_run': True}
    assert E2.base_cfg({'pyo_pong_run': False}, False)['pyo_base'] == {'pong_in_run': False}
    PR = E2.prep([dict(r, t=1_798_000_000 + k * 20, mode='normal', pick=None, why='', chop=False) for k, r in enumerate(_pr(SEQ * 3))])
    cfg = E2.base_cfg({'r_arrow': True, 'arrow_pct': 15, 'pyo_pong_run': False}, False)
    aux = {}; E2.picks(PR, dict(cfg, pyo={}), aux=aux)
    assert aux['py'].o['pong_in_run'] is False               # 서버 옵션 → 규칙
    aux2 = {}; E2.picks(PR, dict(cfg, pyo={'pong_in_run': True}), aux=aux2)
    assert aux2['py'].o['pong_in_run'] is True               # 방식이 직접 준 값이 먼저 (같은 키가 겹쳐도 오류 없음)
