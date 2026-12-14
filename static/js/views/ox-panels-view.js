// 카드그래프 밑 최근 50판 OX 패널 5종. 기존 .br-cells/.br-cell 디자인 재사용. 왼쪽 = 최신.
// 각 줄에 '지금 가리키는 픽'을 색칩으로 표시.
const PANELS = [
    { key: 'pred', label: '예측픽' },
    { key: 'leader_streak', label: '1순위 (연승)' },
    { key: 'leader_rate', label: '1순위 (승률)' },
    { key: 'agree_streak', label: '예측 = 1순위(연승)' },
    { key: 'agree_rate', label: '예측 = 1순위(승률)' },
];

function cellsHtml(cells) {
    // cells: 과거→최신 배열. 다른 OX 표시와 맞춰 최신이 왼쪽에 오도록 뒤집는다.
    return cells
        .slice()
        .reverse()
        .map((c) => {
            if (c === 'O') return '<span class="br-cell win">O</span>';
            if (c === 'X') return '<span class="br-cell lose">X</span>';
            return '<span class="br-cell blank"></span>';
        })
        .join('');
}

function rateLabel(cells) {
    const played = cells.filter((c) => c === 'O' || c === 'X');
    if (!played.length) return '<span class="muted">기록 없음</span>';
    const w = played.filter((c) => c === 'O').length;
    return `<b class="pd-win">${w}승</b> <b class="pd-lose">${played.length - w}패</b> ${Math.round((w / played.length) * 100)}%`;
}

function pickChip(c) {
    if (c === 'RED') return '<span class="oxp-pick red">빨</span>';
    if (c === 'BLACK') return '<span class="oxp-pick black">검</span>';
    if (c === 'MISMATCH') return '<span class="oxp-pick none">불일치</span>';
    return '<span class="oxp-pick wait">-</span>';
}

export function renderOxPanels(state) {
    const el = document.getElementById('ox-panels');
    if (!el) return;
    const p = state.prediction && state.prediction.ox_panels;
    if (!p) {
        el.innerHTML = '';
        return;
    }
    const cur = p.current || {};
    el.innerHTML =
        '<div class="oxp-title">최근 50판 O/X <small>왼쪽 = 최신 · 칩 = 지금 픽</small></div>' +
        PANELS.map(({ key, label }) => {
            const cells = p[key] || [];
            return (
                '<div class="oxp-row">' +
                `<div class="oxp-label">${label} ${pickChip(cur[key])} <small>${rateLabel(cells)}</small></div>` +
                `<div class="br-cells">${cellsHtml(cells)}</div>` +
                '</div>'
            );
        }).join('');
}
