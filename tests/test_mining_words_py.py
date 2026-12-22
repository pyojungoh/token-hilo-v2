"""[사용자 요청] 텔레그램 글 채굴 말투 (파이썬판)"""
from services.mining_words import convert as c


def test_convert_and_idempotent():
    cases = {
        '지금 5연패': '지금 5연속 실패',
        '4연패라서 멈췄습니다.': '4연속 실패라서 멈췄습니다.',
        '목표 금액을 채워서 멈췄습니다.': '목표 채굴량을 채워서 멈췄습니다.',
        '픽이 RED': '신호가 RUBY',
        '정상 분석기 · 리시버 고정': '기본형 채굴기 · 역방향 고정',
        '다음 판을 지면 손해 한도': '다음 블록을 실패하면 소모 한도',
        '패턴 판단': '패턴 판단',
    }
    for a, b in cases.items():
        assert c(a) == b
        assert c(b) == b
