"""[2027-01-01 21:12 사용자 "2:1이 아닌데 계속 2대1이라서 안 들어갔다고 왜 나오는 거야?"] 종합 신호가 비어 쉴 때 실제 이유를 말한다."""
from services.prediction.service import mix_rest_why as W

R, B = 'RED', 'BLACK'
RULE2 = {'same': 1, 'diff': 2, 'skip21': True, 'pure': False, 'all_same': True}   # 지금 채굴기 조합의 규칙: 2개 이상 앞서야 검


def _cur(*v):
    return {f'daily{i + 1}': x for i, x in enumerate(v)}


def test_forward_reasons():
    ox = {'mix_rule': RULE2, 'daily_excluded': {}}
    assert W(_cur(None, None, None, None, None), ox) == '쉼 · 신호 낸 채굴기 없음'
    assert W(_cur(None, None, R, None, None), ox) == '쉼 · 신호 낸 채굴기 1개뿐 (2개 이상 앞서야 검)'     # 21시대에 2:1 로 읽혔던 자리
    assert W(_cur(R, B, R, None, None), ox) == '쉼 · 3개 중 2:1'
    assert W(_cur(R, B, R, B, None), ox) == '쉼 · 동점 2:2'
    assert W(_cur(R, R, R, R, R), ox) == '쉼 · 5개 전부 같은 색'
    assert W(_cur(R, R, R, B, B), ox) == '쉼 · 3:2 (2개 이상 앞서야 검)'
    assert '2:1' not in W(_cur(None, None, R, None, None), ox)


def test_excluded_rigs_are_not_counted_and_said():
    ox = {'mix_rule': RULE2, 'daily_excluded': {'daily1': '2연패 중', 'daily4': '사망'}}
    assert W(_cur(R, None, R, R, None), ox) == '쉼 · 신호 낸 채굴기 1개뿐 (2개 이상 앞서야 검) · 신호 냈지만 뺀 채굴기 2개(연패·다운)'
    assert W(_cur(R, None, None, B, None), ox) == '쉼 · 신호 낸 채굴기 없음 · 신호 냈지만 뺀 채굴기 2개(연패·다운)'


def test_reverse_and_fallbacks():
    ox = {'mix_rule': RULE2, 'daily_excluded': {'daily1': '2연패 중'}}
    assert W(_cur(None, None, None, None, None), ox, True) == '쉼 · 신호 낸 채굴기 없음'
    assert W(_cur(R, B, None, None, None), ox, True) == '쉼 · 동점 1:1'       # 역방향은 뺀 채굴기 없이 5개 그냥 다수결
    assert W(_cur(R, None, None, None, None), ox, True) == '쉼 · 5개 동점'    # 그 밖(드묾)은 예전 문구
    assert W({}, {}, False) == '쉼 · 종합 규칙(동점·2:1·전부 같음·제외)'      # 자료가 없으면 예전 문구
    assert W(_cur(R, None, None, None, None), {}, False) == '쉼 · 종합 규칙 (1:0)'   # 규칙을 모르면 기본(1개도 검)이라 다른 이유
