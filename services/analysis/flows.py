"""분석용 흐름 추출: 회차 오름차순 카드 → [(회차, 값)]. 조커·미확인은 건너뛴다."""


def color_flow(cards_asc):
    """카드 색 흐름: 'RED' | 'BLACK'."""
    return [(c['gameID'], c['color']) for c in cards_asc if c.get('color') in ('RED', 'BLACK')]


def match_flow(cards_asc):
    """정/꺽 흐름: '정' | '꺽'."""
    out = []
    for c in cards_asc:
        m = c.get('match')
        if m is True:
            out.append((c['gameID'], '정'))
        elif m is False:
            out.append((c['gameID'], '꺽'))
    return out
