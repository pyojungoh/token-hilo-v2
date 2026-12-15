// 정/꺽 그래프 (서버 보관 기록). 맨 왼쪽 열 = 최신.
import { fillStrip } from './strip-graph.js';

const STYLE = {
    true: { cls: 'jung', text: '정' },
    false: { cls: 'kkeok', text: '꺽' },
};

function itemsFromFlow(flow) {
    return (flow || []).map((f) => ({
        g: f.g,
        v: f.m === true || f.m === false ? f.m : null,
    }));
}

export function renderMatchStrip(state) {
    const items = itemsFromFlow(state.flow);
    const nMain = fillStrip(document.getElementById('match-strip'), items, STYLE);
    const nHome = fillStrip(document.getElementById('home-match-strip'), items, STYLE);
    const n = nMain || nHome;
    if (!items.length) return;
    const jung = items.filter((f) => f.v === true).length;
    const kkeok = items.filter((f) => f.v === false).length;
    const count = document.getElementById('flow-count');
    if (count) count.textContent = `${n}열 · 보관 ${state.history_count}회차`;
    const homeCount = document.getElementById('home-match-count');
    if (homeCount) homeCount.textContent = `${n}열`;
    const total = document.getElementById('flow-total');
    if (total) {
        total.innerHTML = `<span class="jung-text">정 ${jung}</span> · <span class="kkeok-text">꺽 ${kkeok}</span> · 열 아래 숫자 = 그 구간 개수 · 맨 왼쪽 = 최신 · 조커는 빼고 앞뒤가 같으면 이어짐`;
    }
}
