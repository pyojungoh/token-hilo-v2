// 퐁당 다음 줄 (서버 계산). 최근 목록은 왼쪽 = 최신.
const VALUE_TEXT = { RED: '레드', BLACK: '블랙', '정': '정', '꺽': '꺽' };
const VALUE_CLASS = { RED: 'v-red', BLACK: 'v-black', '정': 'v-jung', '꺽': 'v-kkeok' };
const pct = (r) => (r == null ? '-' : `${Math.round(r * 100)}%`);

function pickText(a) {
    const v = a.current.value;
    if (!a.pick) return '<span class="pd-color none">보류</span>';
    const flipped = { RED: 'BLACK', BLACK: 'RED', '정': '꺽', '꺽': '정' }[v];
    const next = a.pick === 'same' ? v : flipped;
    const word = a.pick === 'same' ? '이어짐' : '바뀜';
    return `<span class="pp-pick ${VALUE_CLASS[next]}">${VALUE_TEXT[next]}</span> <span class="muted">(${word})</span>`;
}

function distHtml(a) {
    const total = a.samples || 1;
    const rows = [['2', '2개에서 꺾임'], ['3', '3개'], ['4+', '4개 이상']].map(([k, label]) => {
        const n = a.dist[k];
        return `<div class="ri-dist-row"><span class="pp-key">${label}</span>
            <span class="ri-dist-bar"><span style="width:${Math.round((n / total) * 100)}%"></span></span>
            <span class="ri-dist-num">${n}번 ${pct(n / total)}</span></div>`;
    }).join('');
    return rows;
}

function recentHtml(a) {
    if (!a.recent.length) return '<span class="muted">아직 없음</span>';
    return a.recent.map((x) => `<span class="pp-rec ${x.length === 2 ? 'brk' : 'line'}" title="${x.start}~${x.end}회차">
        <small>퐁${x.pong}→</small><span class="pt-s ${VALUE_CLASS[x.value]}">${VALUE_TEXT[x.value]}</span>${x.length}</span>`).join('');
}

function hazardHtml(a) {
    if (!a.pong_hazard.length) return '';
    return `<div class="pp-hazard">${a.pong_hazard.map((h) =>
        `<span class="h-chip">퐁당 ${h.pong}개 뒤: 줄 ${h.to_line} · 퐁당 계속 ${h.keep}</span>`).join('')}</div>`;
}

function blockHtml(title, a) {
    if (!a) return `<div class="pp-block"><h3>${title}</h3><p class="muted">데이터 모으는 중</p></div>`;
    const repeatText = a.recent.length
        ? `최근 ${a.recent_repeat}번 연속 ${a.recent[0].length === 2 ? '2개에서 꺾임' : '3개 이상 줄'}` : '';
    return `<div class="pp-block">
        <h3>${title} <small>퐁당 뒤 줄 ${a.samples}번</small></h3>
        <div class="pp-now">지금: <span class="pt-s ${VALUE_CLASS[a.current.value]}">${VALUE_TEXT[a.current.value]}</span>
            ${a.current.label} → 다음 ${pickText(a)}</div>
        <div class="muted small">${a.why}</div>
        <div class="pp-cols">
            <div><div class="caption">퐁당 뒤 줄 길이 · 2개 꺾임 ${pct(a.break2_ratio)}</div>${distHtml(a)}</div>
            <div><div class="caption">퐁당이 몇 개에서 줄로 넘어갔나</div>${hazardHtml(a)}</div>
        </div>
        <div class="caption">최근 퐁당 뒤 줄 (왼쪽 = 최신) · ${repeatText}</div>
        <div class="pp-recent">${recentHtml(a)}</div>
    </div>`;
}

export function renderPostPong(state) {
    const el = document.getElementById('post-pong');
    const p = state.post_pong;
    if (!p) {
        el.innerHTML = '<p class="muted">데이터 모으는 중</p>';
        return;
    }
    el.innerHTML = `<div class="ri-grid">${blockHtml('카드 색', p.color)}${blockHtml('정/꺽', p.match)}</div>`;
}
