// 줄·덩어리 흐름 예측 (서버 계산). 묶음 = 퐁당 사이 줄들, 왼쪽 = 최신.
const VALUE_NAME = { RED: '레드', BLACK: '블랙', '정': '정', '꺽': '꺽' };
const VALUE_CLASS = { RED: 'v-red', BLACK: 'v-black', '정': 'v-jung', '꺽': 'v-kkeok' };
const FLIP = { RED: 'BLACK', BLACK: 'RED', '정': '꺽', '꺽': '정' };

function kindsHtml(recent) {
    if (!recent.length) return '<span class="muted">-</span>';
    return recent.map((g) => `<span class="gf-kind ${g.kind === '줄' ? 'k-line' : 'k-chunk'}" title="${g.start}~${g.end}회차 · 줄 높이 ${[...g.heights].reverse().join(',')}">
        ${g.kind === '줄' ? '줄' : `덩어리${g.heights.length}`}</span><span class="gf-pong">퐁</span>`).join('');
}

function streakText(s) {
    if (!s) return '';
    if (s.alternating) return `줄·덩어리 번갈아 ${s.alternating}번`;
    return `${s.kind} ${s.same}번 연속`;
}

function outlookText(o) {
    if (!o) return '';
    const ctx = o.context.length ? `[${[...o.context].reverse().join(' ')}]` : '전체';
    return `직전 묶음 ${ctx}(왼쪽 = 최신) 다음 묶음: 줄 ${o.line} · 덩어리 ${o.chunk}`;
}

function pickHtml(a) {
    if (!a.pick) return '<span class="pd-color none">보류</span>';
    const next = a.pick === 'same' ? a.current.value : FLIP[a.current.value];
    const word = a.pick === 'same' ? '줄 하나 더 → 덩어리' : '묶음 끝 → 퐁당';
    return `<span class="pp-pick ${VALUE_CLASS[next]}">${VALUE_NAME[next]}</span> <span class="muted">(${word})</span>`;
}

function blockHtml(title, a) {
    if (!a) return `<div class="pp-block"><h3>${title}</h3><p class="muted">데이터 모으는 중</p></div>`;
    const cur = a.current;
    const now = cur.lines
        ? `지금 묶음: 줄 ${cur.lines}개 완료 + ${VALUE_NAME[cur.value]} ${cur.length}개째`
        : `지금: ${cur.length >= 2 ? '첫 줄 진행 중' : '퐁당 중'}`;
    return `<div class="pp-block">
        <h3>${title} <small>묶음 ${a.groups}개 · ${streakText(a.streak)}</small></h3>
        <div class="caption">최근 묶음 (왼쪽 = 최신)</div>
        <div class="sh-row">${kindsHtml(a.recent)}</div>
        <div class="muted small">${outlookText(a.outlook)}</div>
        <div class="pp-now">${now} → 다음 ${pickHtml(a)}</div>
        <div class="muted small">${a.why}</div>
    </div>`;
}

export function renderGroupFlow(state) {
    const el = document.getElementById('group-flow');
    const g = state.groups;
    if (!g) {
        el.innerHTML = '';
        return;
    }
    el.innerHTML = `<div class="ri-grid">${blockHtml('카드 색 묶음', g.color)}${blockHtml('정/꺽 묶음', g.match)}</div>`;
}
