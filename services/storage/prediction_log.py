"""예측 기록 영구 보관 (JSON Lines, 같은 회차는 뒤 줄이 앞 줄을 대신).
- predictions.jsonl: 메인 예측 픽만 (회차, 최종 색, 투표 수, 실제 색, 적중, 시뮬레이션 여부)
- analyzer_votes.jsonl: 분석기별 투표 (분석기 승률 계산용). late = 분석기 추가 후 나중에 채운 투표 (당시 최종 픽에 불참)"""
import json
import os
import threading

from config import ANALYZER_VOTES_FILE, PREDICTION_LOG_FILE

_lock = threading.Lock()


def _read(path):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec.get('gameID'), int):
                out[rec['gameID']] = rec
    return out


def _append(path, recs):
    if not recs:
        return
    lines = ''.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in recs)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'a', encoding='utf-8') as f:
        f.write(lines)
        f.flush()
        os.fsync(f.fileno())


def pick_record(rec):
    return {k: rec.get(k) for k in ('gameID', 'pick', 'method', 'grade', 'prob', 'state', 'tally', 'actual', 'hit',
                                    'skip', 'sim', 'tiebreak', 'at')}


def vote_record(rec):
    """분석기 투표 + 후보 방식별 픽 + 종합 픽·방식 전환 계산 내역."""
    votes = rec.get('votes', [])
    return {'gameID': rec['gameID'], 'actual': rec.get('actual'),
            'votes': {v['name']: v['color'] for v in votes},
            'late': [v['name'] for v in votes if v.get('late')],
            **{k: rec.get(k) for k in EXTRA_KEYS}}


EXTRA_KEYS = ('majority', 'adaptive', 'best_single', 'candidates', 'final', 'calc', 'last_color', 'ml', 'llm',
              'skip_info', 'confidence', 'shape', 'intervene', 'ride', 'tail', 'recency', 'orchestra',
              'similar', 'flow_watch', 'wide_flow', 'color_line', 'joker_risk', 'wave', 'exact', 'flow_exit', 'line_hold',
              'balance_grow', 'balance_opp_line', 'pong_short_surge', 'streak_hot', 'picture_note')


def load():
    """{회차: 레코드} — 메인 픽과 분석기 투표를 합친다."""
    with _lock:
        picks, votes = _read(PREDICTION_LOG_FILE), _read(ANALYZER_VOTES_FILE)
    out = {}
    for gid, p in picks.items():
        vr = votes.get(gid, {})
        late = set(vr.get('late', []))
        out[gid] = {**{k: v for k, v in p.items() if v is not None},
                    **{k: vr.get(k) for k in EXTRA_KEYS},
                    'votes': [{'name': n, 'color': c, 'why': None, 'late': n in late}
                              for n, c in vr.get('votes', {}).items()]}
        for k in ('actual', 'hit', 'pick'):
            out[gid].setdefault(k, None)
    return out


def save(recs):
    with _lock:
        _append(PREDICTION_LOG_FILE, [pick_record(r) for r in recs])
        _append(ANALYZER_VOTES_FILE, [vote_record(r) for r in recs])
