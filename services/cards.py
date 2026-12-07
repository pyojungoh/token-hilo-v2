"""카드 1장 해석: 색·문양·표시 숫자. 기존 분석기와 같은 규칙."""

_SUITS = {
    'H': ('♥', 'RED'),
    'D': ('♦', 'RED'),
    'S': ('♠', 'BLACK'),
    'C': ('♣', 'BLACK'),
}


def is_truthy_flag(val):
    """원본이 'false' 문자열로 보내도 True로 오인하지 않는다."""
    if val is True:
        return True
    if val is None or val is False:
        return False
    if isinstance(val, str):
        return val.strip().lower() in ('true', '1', 'yes')
    return bool(val)


def number_label(raw):
    """1=A, 10·11=J, 12=Q, 13=K."""
    s = str(raw).strip()
    try:
        n = int(s)
    except ValueError:
        return s
    return {1: 'A', 10: 'J', 11: 'J', 12: 'Q', 13: 'K'}.get(n, s)


def split_result_code(code):
    """'C11' → ('C', 11). 문양·숫자를 모르면 해당 값은 None."""
    s = str(code or '').strip()
    suit = s[0].upper() if s and s[0].upper() in _SUITS else None
    digits = s[1:] if suit else s
    try:
        number = int(digits)
    except ValueError:
        number = None
    return suit, number


def parse_result_code(code):
    """'C11' → ('♣', 'J', 'BLACK'). 문양을 모르면 (None, 숫자, None)."""
    s = str(code or '').strip()
    if not s:
        return None, '', None
    suit = _SUITS.get(s[0].upper())
    if suit:
        return suit[0], number_label(s[1:]), suit[1]
    return None, number_label(s), None


def card_color(card):
    """'RED' | 'BLACK' | None. 조커는 None. 원본 red/black 값 우선, 없으면 결과 코드 문양."""
    if not card or card.get('joker'):
        return None
    red, black = card.get('red'), card.get('black')
    if red and not black:
        return 'RED'
    if black and not red:
        return 'BLACK'
    return parse_result_code(card.get('result'))[2]
