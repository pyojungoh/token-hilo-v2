"""회차 기록 영구 보관 (JSON Lines: 한 줄 = 회차 하나, 새 회차는 뒤에 덧붙임, 삭제 없음).
시간 정보를 뺀 모든 값 저장: 원본 항목 전체 + 회차·카드 색·문양·숫자·하이로우·정/꺽.
같은 회차가 다시 기록되면(원본 수정) 뒤 줄이 앞 줄을 대신한다."""
import json
import os
import threading

from config import LEGACY_RESULTS_FILE, ROUND_LOG_FILE
from services.cards import split_result_code

_lock = threading.Lock()


def to_record(card):
    """화면용 카드 → 저장 레코드 (분석기 입력 형식)."""
    m = card.get('match')
    return {
        'gameID': card['gameID'],
        'result': card.get('result'),
        'suit_code': card.get('suit_code'),
        'suit': card.get('suit'),
        'number': card.get('number'),
        'label': card.get('label'),
        'color': card.get('color'),
        'hi': card.get('hi'),
        'lo': card.get('lo'),
        'red': card.get('red'),
        'black': card.get('black'),
        'jqka': card.get('jqka'),
        'mid': card.get('mid'),
        'joker': card.get('joker'),
        'rate': card.get('rate'),
        'hash': card.get('hash'),
        'salt': card.get('salt'),
        'match': '정' if m is True else ('꺽' if m is False else None),
        'compare_gameID': card.get('compare_gameID'),
        'raw': card.get('raw'),
    }


def from_record(rec):
    """저장 레코드 → 화면용 카드 (match는 다시 계산하므로 뺀다)."""
    return {k: v for k, v in rec.items() if k not in ('match', 'compare_gameID')}


def _read_lines(path):
    out = {}
    with open(path, encoding='utf-8') as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                print(f'[round_log] {n}번째 줄 손상, 건너뜀')
                continue
            if isinstance(rec.get('gameID'), int):
                out[rec['gameID']] = rec
    return out


def _enrich_legacy(card):
    """예전 형식에 없던 문양 코드·숫자·원본 항목을 남아 있는 값으로 채운다."""
    suit_code, number = split_result_code(card.get('result'))
    raw = {
        'gameID': card['gameID'], 'result': card.get('result'),
        'hash': card.get('hash'), 'salt': card.get('salt'),
        'json': {'29': card.get('mid'), 'hi': card.get('hi'), 'lo': card.get('lo'),
                 'red': card.get('red'), 'black': card.get('black'), 'jqka': card.get('jqka'),
                 'joker': card.get('joker'), 'rate': card.get('rate')},
    }
    return {**card, 'suit_code': suit_code, 'number': number, 'raw': raw}


def _migrate_legacy():
    """예전 results.json(전체 덮어쓰기 방식) 기록을 옮겨 담는다."""
    try:
        with open(LEGACY_RESULTS_FILE, encoding='utf-8') as f:
            cards = json.load(f).get('cards', [])
    except (OSError, ValueError):
        return
    cards = [_enrich_legacy(c) for c in cards if isinstance(c, dict) and isinstance(c.get('gameID'), int)]
    append_cards(sorted(cards, key=lambda c: c['gameID']))
    os.replace(LEGACY_RESULTS_FILE, LEGACY_RESULTS_FILE + '.migrated')
    print(f'[round_log] 예전 results.json {len(cards)}회차를 옮김')


def load_records():
    """전체 기록 {gameID: 레코드}."""
    if not os.path.exists(ROUND_LOG_FILE) and os.path.exists(LEGACY_RESULTS_FILE):
        _migrate_legacy()
    if not os.path.exists(ROUND_LOG_FILE):
        return {}
    with _lock:
        recs = _read_lines(ROUND_LOG_FILE)
    print(f'[round_log] {len(recs)}회차 기록 불러옴: {ROUND_LOG_FILE}')
    return recs


def restore(state):
    """기록을 불러와 상태를 채우고, 다시 계산한 정/꺽이 저장값과 다른 회차는 고친 줄을 덧붙인다."""
    recs = load_records()
    state.load_history([from_record(recs[g]) for g in sorted(recs)])
    fixes = [c for c in state.cards_ascending() if c['gameID'] in recs
             and to_record(c)['match'] != recs[c['gameID']].get('match')]
    if fixes:
        append_cards(fixes)
        print(f'[round_log] 정/꺽 보정 {len(fixes)}회차')


def append_cards(cards):
    if not cards:
        return
    lines = ''.join(json.dumps(to_record(c), ensure_ascii=False, separators=(',', ':')) + '\n' for c in cards)
    with _lock:
        os.makedirs(os.path.dirname(ROUND_LOG_FILE), exist_ok=True)
        with open(ROUND_LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(lines)
            f.flush()
            os.fsync(f.fileno())


def attach(state):
    """새로 들어오거나 바뀐 회차를 기록 파일 끝에 덧붙인다."""
    def on_change(event, payload):
        if event != 'cards_changed':
            return
        try:
            append_cards(payload)
        except OSError as e:
            print(f'[round_log] 저장 실패: {e}')

    state.subscribe(on_change)
