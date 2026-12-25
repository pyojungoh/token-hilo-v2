"""분석기 공용 입력: 예측 대상 회차 직전까지의 카드로 만든 흐름들 + 정/꺽 → 색 변환."""
from config import COMPARE_OFFSET
from services.analysis.flows import color_flow, match_flow

COLOR_TEXT = {'RED': '레드', 'BLACK': '블랙'}


def opposite(color):
    return {'RED': 'BLACK', 'BLACK': 'RED'}.get(color)


def flip_match(m):
    return '꺽' if m == '정' else '정'


class Context:
    """window_cards = 직전 PREDICT_WINDOW 회차, history_cards = 모양 사전용 더 긴 직전 기록 (없으면 window 사용)."""

    def __init__(self, target, window_cards, compare_card, history_cards=None, all_cards=None):
        self.target = target
        self._all_cards = all_cards   # [2026-12-25] 전환 그림 채굴기용 더 긴 기록 (참조만, 복사 안 함)
        self.cards = window_cards
        self.compare_color = compare_card.get('color') if compare_card else None
        self.color_flow = color_flow(window_cards)
        self.match_flow = match_flow(window_cards)
        self.last_color = self.color_flow[-1][1] if self.color_flow else None
        self._history_cards = history_cards if history_cards is not None else window_cards
        self._history_flows = None

    @property
    def history_cards(self):
        return self._history_cards

    def long_flow(self, n):
        """직전 n 회차 색 흐름 (all_cards 가 없으면 history_cards 에서)."""
        key = f'_long_{n}'
        if key not in self.__dict__:
            src = self._all_cards if self._all_cards is not None else self._history_cards
            if self._all_cards is not None:
                # all_cards 는 target 이후 카드도 들어 있을 수 있어 target 앞까지만 자른다
                import bisect
                gids = [c.get('gameID') or 0 for c in src]
                i = bisect.bisect_left(gids, self.target)
                src = src[max(0, i - n):i]
            else:
                src = src[-n:]
            self.__dict__[key] = color_flow(src)
        return self.__dict__[key]

    def history_flows(self):
        if self._history_flows is None:
            self._history_flows = (color_flow(self._history_cards), match_flow(self._history_cards))
        return self._history_flows

    def recent_flows(self, n):
        """직전 n 회차의 (색 흐름, 정/꺽 흐름)."""
        key = f'_recent_{n}'
        if key not in self.__dict__:
            cards = self._history_cards[-n:]
            self.__dict__[key] = (color_flow(cards), match_flow(cards))
        return self.__dict__[key]

    def match_to_color(self, m):
        if self.compare_color not in ('RED', 'BLACK'):
            return None
        return self.compare_color if m == '정' else opposite(self.compare_color)


def match_vote(ctx, m, why):
    color = ctx.match_to_color(m)
    if color is None:
        return None, f'{why} → {m}, 15회 전({ctx.target - COMPARE_OFFSET}) 색 없음'
    return color, f'{why} → {m} (15회 전 {COLOR_TEXT[ctx.compare_color]})'
