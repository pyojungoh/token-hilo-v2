"""긴 퐁당 감시 (시험용, 메인 픽에는 쓰지 않는다).
끝에서부터 색이 한 장씩 번갈아 나온 횟수(alt)를 세고, PONG_WATCH_MIN 이상이면 '꺾기'(직전 반대 색)를 적어 둔다.
기록만 쌓아 두고, 나중에 실제 적중률을 따로 센다."""
from config import PONG_WATCH_MIN

OPP = {'RED': 'BLACK', 'BLACK': 'RED'}


def read(color_flow):
    """color_flow: [(회차, 'RED'|'BLACK')] 오래된 → 최신. → {'alt': 번갈아 나온 횟수, 'pick': 색|None}."""
    colors = [c for _, c in (color_flow or [])]
    alt = 0
    for i in range(len(colors) - 1, 0, -1):
        if colors[i] == colors[i - 1]:
            break
        alt += 1
    pick = OPP.get(colors[-1]) if colors and alt >= PONG_WATCH_MIN else None
    return {'alt': alt, 'pick': pick}
