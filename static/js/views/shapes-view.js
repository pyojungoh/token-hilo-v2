// 줄 높이 모양 (서버 계산). 모든 모양은 왼쪽 = 최신, 퐁당에서 리셋.
const VALUE_TEXT = { RED: '레', BLACK: '블', '정': '정', '꺽': '꺽' };
const VALUE_NAME = { RED: '레드', BLACK: '블랙', '정': '정', '꺽': '꺽' };
const VALUE_CLASS = { RED: 'v-red', BLACK: 'v-black', '정': 'v-jung', '꺽': 'v-kkeok' };
const FLIP = { RED: 'BLACK', BLACK: 'RED', '정': '꺽', '꺽': '정' };

function heightsHtml(heights) {
    if (!heights.length) return '<span class="muted">-</span>';
    return [...heights].reverse().map((h) => `<span class="sh-h">${h}</span>`).join('');
}

function currentHtml(cur) {
    // 진행 중 줄 → 직전 줄들 순서(최신이 왼쪽). 줄 색은 진행 중 값부터 번갈아 간다.
    let v = cur.value;
    const parts = [`<span class="sh-run open ${VALUE_CLASS[v]}">${VALUE_TEXT[v]}${cur.length}<small>진행</small></span>`];
    [...cur.heights].reverse().forEach((h) => {
        v = FLIP[v];
        parts.push(`<span class="sh-run ${VALUE_CLASS[v]}">${VALUE_TEXT[v]}${h}</span>`);
    });
    parts.push('<span class="sh-reset">퐁당</span>');
    return parts.join('');
}

function pickHtml(a) {
    if (!a.pick) return '<span class="pd-color none">보류</span>';
    const next = a.pick === 'same' ? a.current.value : FLIP[a.current.value];
    return `<span class="pp-pick ${VALUE_CLASS[next]}">${VALUE_NAME[next]}</span>
        <span class="muted">(${a.pick === 'same' ? '줄 이어짐' : '여기서 꺾임'})</span>`;
}

function distHtml(m) {
    return m.next_dist.map((d) => `<span class="h-chip">${d.key === '퐁당' ? '퐁당(리셋)' : `${d.key}개`} ${d.count}번</span>`).join('');
}

function shapeListHtml(list, extra) {
    if (!list.length) return '<span class="muted">-</span>';
    return list.map((s) => `<span class="sh-shape" title="${s.start ? `${s.start}~${s.end}회차` : ''}">
        ${heightsHtml(s.heights)}${extra ? extra(s) : ''}</span>`).join('');
}

function blockHtml(title, a) {
    if (!a) return `<div class="pp-block"><h3>${title}</h3><p class="muted">데이터 모으는 중</p></div>`;
    const m = a.match;
    const matchHtml = m ? `
        <div class="caption">${m.mode === 'prefix' ? '처음부터 같은 모양' : '최근 줄 높이가 같은 곳'} ${m.samples}번 → 다음 줄 높이</div>
        <div class="sh-row">${distHtml(m)}</div>
        ${m.final_shapes.length ? `<div class="caption">이렇게 시작한 과거 모양의 완성형</div>
            <div class="sh-row">${shapeListHtml(m.final_shapes, (s) => `<small>×${s.count}</small>`)}</div>` : ''}
        <div class="caption">같은 모양 최근 예시 (다음 줄 높이)</div>
        <div class="sh-row">${shapeListHtml(m.examples, (s) => `<small>→${s.next === 1 ? '퐁당' : s.next}</small>`)}</div>` : '';
    return `<div class="pp-block">
        <h3>${title} <small>끝난 모양 ${a.closed_count}개</small></h3>
        <div class="caption">지금 모양 (왼쪽 = 최신)</div>
        <div class="sh-row">${a.current.in_shape ? currentHtml(a.current) : '<span class="muted">퐁당 중 (모양 밖)</span>'}</div>
        <div class="pp-now">다음 → ${pickHtml(a)}</div>
        <div class="muted small">${a.why}</div>
        ${matchHtml}
        <div class="caption">자주 나온 모양</div>
        <div class="sh-row">${shapeListHtml(a.library, (s) => `<small>×${s.count}</small>`)}</div>
    </div>`;
}

export function renderShapes(state) {
    const el = document.getElementById('shapes');
    const s = state.shapes;
    if (!s) {
        el.innerHTML = '<p class="muted">데이터 모으는 중</p>';
        return;
    }
    el.innerHTML = `<div class="ri-grid">${blockHtml('카드 색', s.color)}${blockHtml('정/꺽', s.match)}</div>`;
}
