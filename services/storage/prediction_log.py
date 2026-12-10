"""예측 기록 영구 보관 (JSON Lines, 같은 회차는 뒤 줄이 앞 줄을 대신).
- predictions.jsonl: 메인 예측 픽만 (회차, 최종 색, 투표 수, 실제 색, 적중, 시뮬레이션 여부)
- analyzer_votes.jsonl: 분석기별 투표 (분석기 승률 계산용). late = 분석기 추가 후 나중에 채운 투표 (당시 최종 픽에 불참)
서버 시작 시 load()가 gameID별 마지막 줄만 남기고 파일을 다시 쓴다(compaction)."""
import json
import os
import threading

from config import ANALYZER_VOTES_FILE, PREDICTION_LOG_FILE

_lock = threading.Lock()


def _read_last_by_gid(path):
    """같은 gameID는 뒤 줄이 이긴다. → {gid: rec}, 줄 수."""
    out = {}
    n = 0
    if not os.path.exists(path):
        return out, 0
    with open(path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            n += 1
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            if isinstance(rec.get('gameID'), int):
                out[rec['gameID']] = rec
    return out, n


def _rewrite(path, by_gid):
    """회차당 1줄로 다시 쓴다. 회차 순."""
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for gid in sorted(by_gid):
            f.write(json.dumps(by_gid[gid], ensure_ascii=False, separators=(',', ':')) + '\n')
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _append(path, recs):
    if not recs:
        return
    lines = ''.join(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n' for r in recs)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    with open(path, 'a', encoding='utf-8') as f:
        f.write(lines)
        f.flush()
        os.fsync(f.fileno())


def pick_record(rec):
    out = {k: rec.get(k) for k in ('gameID', 'pick', 'method', 'grade', 'prob', 'state', 'tally', 'actual', 'hit',
                                   'skip', 'sim', 'tiebreak', 'at')}
    if rec.get('pong20') is not None:
        out['pong20'] = rec.get('pong20')
    pw = rec.get('pong_watch') or {}
    if pw.get('alt') is not None:
        out['pong_alt'] = pw.get('alt')
        out['pong_pick'] = pw.get('pick')
    fw = rec.get('flow_watch_sim') or {}
    if fw.get('fp'):
        out['flow_fp'] = fw.get('fp')
        out['flow_n'] = fw.get('n')
        out['flow_share'] = fw.get('share')
        out['flow_pick'] = fw.get('pick')
    cs = rec.get('copy_section') or {}
    if cs.get('key'):
        out['copy_key'] = cs.get('key')
        out['copy_n'] = cs.get('n')
        out['copy_share'] = cs.get('share')
        out['copy_pick'] = cs.get('pick')
    hs = rec.get('height_seq') or {}
    if hs.get('seq'):
        out['hseq'] = hs.get('seq')
        out['hseq_exp'] = hs.get('exp')
        out['hseq_cur'] = hs.get('cur')
        out['hseq_pick'] = hs.get('pick')
    sr = rec.get('shape_read') or {}
    if sr.get('label'):
        out['shape_label'] = sr.get('label')
        out['shape_fp'] = sr.get('fp')
        out['shape_n'] = sr.get('n')
        out['shape_same'] = sr.get('same')
        out['shape_flip'] = sr.get('flip')
        out['shape_total'] = sr.get('total')
        out['shape_recent'] = sr.get('recent_list')
    props = rec.get('proposals') or []
    if props:
        out['proposals'] = [{'name': p.get('name'), 'pick': p.get('pick')}
                            for p in props if p.get('name') and p.get('pick') in ('RED', 'BLACK')]
    gi = rec.get('grade_info') or {}
    if gi.get('key') is not None:
        out['grade_key'] = gi.get('key')
    if gi.get('rate') is not None:
        out['grade_rate'] = gi.get('rate')
    if gi.get('n') is not None:
        out['grade_n'] = gi.get('n')
    jr = rec.get('joker_risk') or {}
    if jr.get('level'):
        # 조커 등급이 실제 조커율과 맞는지 나중에 검증하려고 남긴다 (화면에는 안 쓴다)
        out['joker_level'] = jr.get('level')
        out['joker_rate'] = jr.get('rate')
    return out


def vote_record(rec):
    """분석기 투표만 {이름: 색}. why·큰 계산 덩어리는 파일에 넣지 않는다."""
    votes = rec.get('votes', [])
    out = {
        'gameID': rec['gameID'],
        'actual': rec.get('actual'),
        'votes': {v['name']: v['color'] for v in votes if v.get('name')},
        'late': [v['name'] for v in votes if v.get('late')],
        'calc': rec.get('calc'),
        'last_color': rec.get('last_color'),
    }
    # 복구용 최소 후보 픽 (이름→색만)
    cands = rec.get('candidates')
    if isinstance(cands, dict):
        slim = {k: (v.get('pick') if isinstance(v, dict) else v) for k, v in cands.items()}
        out['candidates'] = {k: v for k, v in slim.items() if v in ('RED', 'BLACK', None)}
    fin = rec.get('final')
    if isinstance(fin, dict) and fin.get('pick') in ('RED', 'BLACK'):
        out['final'] = {'pick': fin.get('pick'), 'method': fin.get('method')}
    props = rec.get('proposals') or []
    if props:
        out['proposals'] = [{'name': p.get('name'), 'pick': p.get('pick')}
                            for p in props if p.get('name') and p.get('pick') in ('RED', 'BLACK')]
    # 종합(adaptive)·다수결(majority)도 저장 → 재시작 후에도 히스토리에서 안 끊기게
    if rec.get('majority') in ('RED', 'BLACK'):
        out['majority'] = rec.get('majority')
    ada = rec.get('adaptive')
    if isinstance(ada, dict) and ada.get('pick') in ('RED', 'BLACK'):
        out['adaptive'] = {'pick': ada.get('pick'), 'grade': ada.get('grade')}
    return out


# 예전 파일에 남아 있을 수 있는 키 (읽기 호환)
EXTRA_KEYS = ('majority', 'adaptive', 'best_single', 'candidates', 'final', 'calc', 'last_color', 'ml', 'llm',
              'skip_info', 'confidence', 'shape', 'intervene', 'ride', 'tail', 'recency', 'orchestra',
              'similar', 'flow_watch', 'wide_flow', 'color_line', 'joker_risk', 'wave', 'exact', 'flow_exit', 'line_hold',
              'balance_grow', 'balance_opp_line', 'pong_short_surge', 'streak_hot', 'picture_note', 'proposals',
              'final_vote')


def load():
    """{회차: 레코드} — 메인 픽과 분석기 투표를 합친다. 중복 줄은 한 번 읽어 파일을 압축한다."""
    with _lock:
        picks, pick_lines = _read_last_by_gid(PREDICTION_LOG_FILE)
        votes, vote_lines = _read_last_by_gid(ANALYZER_VOTES_FILE)
        # compaction은 중복 줄만 제거하고 레코드 내용은 그대로 둔다.
        # 슬림 저장은 새로 append 하는 줄(vote_record)에만 적용한다.
        if pick_lines > len(picks) and picks:
            _rewrite(PREDICTION_LOG_FILE, picks)
        if vote_lines > len(votes) and votes:
            _rewrite(ANALYZER_VOTES_FILE, votes)
    out = {}
    for gid, p in picks.items():
        vr = votes.get(gid, {})
        late = set(vr.get('late', []))
        out[gid] = {**{k: v for k, v in p.items() if v is not None},
                    **{k: vr.get(k) for k in EXTRA_KEYS if vr.get(k) is not None},
                    'votes': [{'name': n, 'color': c, 'why': None, 'late': n in late}
                              for n, c in (vr.get('votes') or {}).items()]}
        for k in ('actual', 'hit', 'pick'):
            out[gid].setdefault(k, None)
        if p.get('proposals') and not out[gid].get('proposals'):
            out[gid]['proposals'] = p['proposals']
    return out


def save(recs):
    with _lock:
        _append(PREDICTION_LOG_FILE, [pick_record(r) for r in recs])
        _append(ANALYZER_VOTES_FILE, [vote_record(r) for r in recs])
