// 카드 색 그래프: 빨강·검정 줄. 맨 왼쪽 = 최신. 조커는 칸으로 세지 않음.
import { fillStrip } from './strip-graph.js';

const STYLE = {
    RED: { cls: 'red', text: '빨' },
    BLACK: { cls: 'black', text: '검' },
};

function itemsFromResults(results) {
    return (results || []).map((c) => ({
        g: c.gameID,
        v: c.joker || (c.color !== 'RED' && c.color !== 'BLACK') ? null : c.color,
    }));
}

export function renderColorStrip(state) {
    const items = itemsFromResults(state.results);
    const n = fillStrip(document.getElementById('color-strip'), items, STYLE);
    const count = document.getElementById('home-color-count');
    if (count) count.textContent = items.length ? `${n}열` : '';
}
