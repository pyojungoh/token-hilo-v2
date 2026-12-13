// 상단 OX: 참여+쉼. 쉼은 같은 O/X 에 테두리만 다르게. 칸은 왼쪽 = 최신.
import { fitTopbar } from './cards-view.js';
import { pct, streakText } from './pred-common.js';

const MARK = {
    W: ['O', 'win', '적중'],
    L: ['X', 'lose', '실패'],
    J: ['J', 'joker', '조커 (패)'],
};
const PICK = { RED: '빨강', BLACK: '검정' };
let betOxOpen = true;

function norm(m) {
    return typeof m === 'string' ? { mark: m, skip: false } : (m || {});
}

function cellsHtml(marks) {
    return marks.map((raw) => {
        const m = norm(raw);
        const info = MARK[m.mark] || ['?', 'lose', ''];
        const skip = m.skip ? ' skip' : '';
        const pick = m.pick ? ` · 픽 ${PICK[m.pick] || m.pick}` : '';
        const title = m.skip ? `쉼 · 쳤다면 ${info[2]}${pick}` : `${info[2]}${pick}`;
        return `<span class="br-cell ${info[1]}${skip}" title="${title}">${info[0]}</span>`;
    }).join('');
}

export function renderBetRecord(state) {
    const b = state.prediction?.bet;
    const el = document.getElementById('pd-bet');
    const bar = document.getElementById('bet-bar');
    if (!b) {
        if (el) el.innerHTML = '';
        if (bar) bar.innerHTML = '';
        fitTopbar();
        return;
    }
    const boardN = b.board_total || b.total;
    if (!boardN) {
        if (el) el.innerHTML = '<p class="muted small">아직 친 판이 없습니다</p>';
        if (bar) bar.innerHTML = '';
        fitTopbar();
        return;
    }
    const cur = b.current.kind ? `pd-${b.current.kind}` : '';
    const cells = cellsHtml(b.marks || []);
    const joker = b.jokers ? ` · <span class="br-joker-t">조커 패 ${b.jokers}</span>` : '';
    const skipN = b.board_skips || 0;
    const skipNote = skipN ? ` · 쉼 ${skipN}칸(테두리)` : '';
    if (el) {
        el.innerHTML = `<div class="br-head"><b>최근 ${boardN}판</b><small class="muted">참여 통계는 쉼 제외 · 칸에는 쉼도 표시 · 왼쪽 = 최신</small></div>
        <div class="br-sum">
            <span class="br-rate">${pct(b.rate)}</span>
            <span><b class="pd-win">${b.wins}승</b> <b class="pd-lose">${b.losses}패</b>${joker}${skipNote}</span>
            <span>현재 <b class="${cur}">${streakText(b)}</b></span>
            <span>최대 연패 <b class="pd-lose">${b.max_lose}연패</b></span>
        </div>
        <div class="br-cells">${cells}</div>`;
    }
    if (bar) {
        bar.innerHTML = `<div class="bet-bar-line"><b class="pd-win">${b.wins}승</b><b class="pd-lose">${b.losses}패</b><button class="bb-toggle" type="button">OX ${betOxOpen ? '▲' : '▼'}</button></div>
        <div class="bb-ox${betOxOpen ? '' : ' hidden'}"><div class="br-cells">${cells}</div></div>`;
        const bt = bar.querySelector('.bb-toggle');
        if (bt) bt.addEventListener('click', () => {
            betOxOpen = !betOxOpen;
            const ox = bar.querySelector('.bb-ox');
            if (ox) ox.classList.toggle('hidden', !betOxOpen);
            bt.textContent = `OX ${betOxOpen ? '▲' : '▼'}`;
            fitTopbar();
        });
    }
    fitTopbar();
}
