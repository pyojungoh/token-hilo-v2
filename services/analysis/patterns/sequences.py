"""분석별 기호 줄 만들기: 회차 오름차순 카드 → {이름: [(회차, 기호)]}.
줄 길이·구간·모양처럼 끝나야 정해지는 기호는 완료된 것만 넣는다 (회차 = 그 줄이 끝난 회차)."""
from services.analysis.flows import color_flow, match_flow
from services.analysis.post_pong import post_pong_symbols
from services.analysis.run_impact import color_runs, pattern_type
from services.analysis.segments import runs, segments

COLOR_SYMBOL = {'RED': 'R', 'BLACK': 'B'}
SEGMENT_SYMBOL = {'line': '줄', 'chunk': '덩어리', 'pong': '퐁당'}

SEQUENCES = (
    ('color', '카드 색'),
    ('match', '정/꺽'),
    ('color_len', '색 줄 길이'),
    ('match_len', '정/꺽 줄 길이'),
    ('color_seg', '색 줄·덩어리·퐁당 순서'),
    ('match_seg', '정/꺽 줄·덩어리·퐁당 순서'),
    ('impact_type', '색 줄 안 정/꺽 모양'),
    ('color_post_pong', '퐁당 다음 줄 2개 꺾임/3+ (색)'),
    ('match_post_pong', '퐁당 다음 줄 2개 꺾임/3+ (정/꺽)'),
)


def _len_symbol(n, cap):
    return f'{cap}+' if n >= cap else str(n)


def _done_lengths(flow, cap):
    rs = runs(flow)[:-1]
    return [(r['end'], _len_symbol(r['length'], cap)) for r in rs]


def _done_segments(flow):
    rs = runs(flow)
    if len(rs) < 2:
        return []
    last_done_end = rs[-2]['end']
    done_flow = [(g, v) for g, v in flow if g <= last_done_end]
    return [(s['end'], SEGMENT_SYMBOL[s['kind']]) for s in segments(done_flow)[:-1]]


def _impact_types(cards_asc):
    out = []
    for r in color_runs(cards_asc)[:-1]:
        t = pattern_type(r['pattern'])
        if t not in ('단일', '미확인'):
            out.append((r['end'], t))
    return out


def build_sequences(cards_asc, length_cap):
    cflow, mflow = color_flow(cards_asc), match_flow(cards_asc)
    return {
        'color': [(g, COLOR_SYMBOL[v]) for g, v in cflow],
        'match': mflow,
        'color_len': _done_lengths(cflow, length_cap),
        'match_len': _done_lengths(mflow, length_cap),
        'color_seg': _done_segments(cflow),
        'match_seg': _done_segments(mflow),
        'impact_type': _impact_types(cards_asc),
        'color_post_pong': post_pong_symbols(cflow),
        'match_post_pong': post_pong_symbols(mflow),
    }
