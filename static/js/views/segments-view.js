// 줄·덩어리·퐁당 구간 (서버 계산). 맨 왼쪽이 최신 구간.
const VALUE_CLASS = { RED: 'v-red', BLACK: 'v-black', '정': 'v-jung', '꺽': 'v-kkeok' };
const VALUE_TEXT = { RED: 'R', BLACK: 'B', '정': '정', '꺽': '꺽' };

function runsHtml(seg) {
    // 묶음은 오래된 것→최신 순서로 들어 있으므로 최신이 왼쪽에 오게 뒤집는다
    return seg.values.map((v, i) => ({ v, n: seg.lengths[i] })).reverse()
        .map(({ v, n }) => `<span class="seg-run ${VALUE_CLASS[v] || ''}">${VALUE_TEXT[v] || v}${n > 1 ? n : ''}</span>`)
        .join('');
}

function segHtml(seg) {
    const lengths = seg.kind === 'pong' ? '' : ` <span class="seg-len">[${[...seg.lengths].reverse().join(',')}]</span>`;
    const cls = ['segment', `k-${seg.kind}`, seg.open ? 'open' : '', seg.cut ? 'cut' : ''].join(' ');
    const title = `${seg.start}~${seg.end}회차${seg.cut ? ' (분석 범위 시작에서 잘림)' : ''}`;
    return `<div class="${cls}" title="${title}">
        <div class="seg-label">${seg.label}${lengths}</div>
        <div class="seg-runs">${runsHtml(seg)}</div>
    </div>`;
}

function render(id, segs) {
    document.getElementById(id).innerHTML = segs?.length
        ? segs.map(segHtml).join('')
        : '<p class="muted">데이터 모으는 중</p>';
}

export function renderSegments(state) {
    render('segments-color', state.segments?.color);
    render('segments-match', state.segments?.match);
}
