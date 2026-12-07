// 흐름 로테이션 (서버 계산). 조각 목록은 왼쪽 = 최신.
const VALUE_TEXT = { RED: '레드', BLACK: '블랙', '정': '정', '꺽': '꺽' };
const VALUE_CLASS = { RED: 'v-red', BLACK: 'v-black', '정': 'v-jung', '꺽': 'v-kkeok' };
const FLIP = { RED: 'BLACK', BLACK: 'RED', '정': '꺽', '꺽': '정' };

function pickHtml(r) {
    if (!r.pick) return '<span class="pd-color none">보류</span>';
    const next = r.pick === 'same' ? r.value : FLIP[r.value];
    return `<span class="pp-pick ${VALUE_CLASS[next]}">${VALUE_TEXT[next]}</span> <span class="muted">(${r.pick === 'same' ? '이어짐' : '바뀜'})</span>`;
}

function chipsHtml(r) {
    return r.recent.map((e) => `<span class="rt-chip ${e.phase}" title="${e.label} ${e.size}${e.kind === 'P' ? '개 퐁당' : '개 줄'}">
        ${e.label}<b>${e.size}</b></span>`).join('');
}

function transHtml(r) {
    return r.transitions.slice(0, 8).map((t) => `<span class="h-chip">${t.from} → ${t.to} <b>${t.n}</b></span>`).join('');
}

function blockHtml(title, r) {
    if (!r) return `<div class="pp-block"><h3>${title}</h3><p class="muted">데이터 모으는 중</p></div>`;
    return `<div class="pp-block">
        <h3>${title} <small>조각 ${r.episodes}개</small></h3>
        <div class="pp-now">지금: <span class="pt-s ${VALUE_CLASS[r.value]}">${VALUE_TEXT[r.value]}</span> ${r.label} → 다음 ${pickHtml(r)}</div>
        <div class="muted small">${r.why}</div>
        <div class="caption">최근 흐름 조각 (왼쪽 = 최신, 숫자 = 퐁당 개수 / 줄 길이)</div>
        <div class="rt-chips">${chipsHtml(r)}</div>
        <div class="caption">조각 다음에 온 조각 (많은 순)</div>
        <div class="pp-hazard">${transHtml(r)}</div>
    </div>`;
}

export function renderRotation(state) {
    const el = document.getElementById('rotation');
    const r = state.rotation;
    if (!r) {
        el.innerHTML = '<p class="muted">데이터 모으는 중</p>';
        return;
    }
    el.innerHTML = `<div class="ri-grid">${blockHtml('카드 색', r.color)}${blockHtml('정/꺽', r.match)}</div>`;
}
