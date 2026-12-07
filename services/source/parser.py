"""원본 데이터 → 표준 카드 dict 변환."""
import json

from services.cards import card_color, is_truthy_flag, parse_result_code, split_result_code


def _to_round(val):
    try:
        return int(str(val).strip(), 10)
    except (TypeError, ValueError):
        return None


def normalize_result_item(item):
    """result.json 항목 1개 → 표준 카드. gameID가 없으면 None."""
    if not isinstance(item, dict):
        return None
    game_id = _to_round(item.get('gameID'))
    if game_id is None:
        return None
    detail = item.get('json') or {}
    if isinstance(detail, str):
        try:
            detail = json.loads(detail)
        except ValueError:
            detail = {}
    code = item.get('result', '')
    suit, label, _ = parse_result_code(code)
    suit_code, number = split_result_code(code)
    card = {
        'gameID': game_id,
        'result': code,
        'suit_code': suit_code,
        'number': number,
        'suit': suit,
        'label': label,
        'hi': is_truthy_flag(detail.get('hi')),
        'lo': is_truthy_flag(detail.get('lo')),
        'red': is_truthy_flag(detail.get('red', item.get('red'))),
        'black': is_truthy_flag(detail.get('black', item.get('black'))),
        'jqka': is_truthy_flag(detail.get('jqka')),
        'mid': is_truthy_flag(detail.get('29')),
        'joker': is_truthy_flag(detail.get('joker')),
        'rate': detail.get('rate') if isinstance(detail.get('rate'), dict) else None,
        'hash': item.get('hash', ''),
        'salt': item.get('salt', ''),
        # 원본 항목 전체 (json 문자열은 풀어서). 분석기에서 원본 그대로 다시 볼 수 있게 보관
        'raw': {**item, 'json': detail},
    }
    card['color'] = card_color(card)
    return card


def parse_result_json(data):
    """result.json 전체 → 표준 카드 리스트 (순서는 호출부에서 정렬)."""
    if not isinstance(data, list):
        return []
    return [c for c in (normalize_result_item(x) for x in data) if c]


def summarize_totals(data):
    """원본 'total' 이벤트(슬롯별 배팅자 배열) → 슬롯별 인원·금액 합계."""
    out = {}
    if not isinstance(data, dict):
        return out
    for slot, rows in data.items():
        if not isinstance(rows, list):
            continue
        cash = 0
        for r in rows:
            try:
                cash += int((r or {}).get('cash') or 0)
            except (TypeError, ValueError, AttributeError):
                pass
        out[str(slot)] = {'count': len(rows), 'cash': cash}
    return out


def normalize_status(data):
    """원본 'status' 이벤트 → 진행 상태. round는 현재 배팅 중인 회차."""
    if not isinstance(data, dict):
        return None
    return {
        'round': _to_round(data.get('round')),
        'phase': data.get('status'),
        'elapsed': data.get('elapsed'),
        'seed': data.get('seed'),
    }
