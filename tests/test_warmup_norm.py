"""[사용자 규칙] 정상 분석기로 바뀐 직후 N판 쉼 — 기본값"""
from services.prediction import rules


def test_warmup_norm_defaults():
    assert rules.SPEC['c_warmup_norm'][0] is True
    spec = rules.NUM_SPEC['c_warmup_norm_n']
    assert spec[0] == 15 and spec[1] <= 15 <= spec[2] and spec[7] == 'c_warmup_norm'
