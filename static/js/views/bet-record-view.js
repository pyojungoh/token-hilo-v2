// 상단 박스 하단: 메인 픽을 실제로 친 최근 N판 성적 (쉼 제외, 조커 = 패, 서버 계산). 칸은 왼쪽 = 최신.
// 모바일 상단바에는 승패 칸만 따로 그린다.
import { fitTopbar } from './cards-view.js';
import { pct, streakText } from './pred-common.js';

const MARK = { W: ['O', 'win', '적중'], L: ['X', 'lose', '실패'], J: ['J', 'joker', '조커 (패)'] };

function cellsHtml(marks) {
    return marks.map((m) => `<span class="br-cell ${MARK[m][1]}" title="${MARK[m][2]}">${MARK[m][0]}</span>`).join('');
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
    if (!b.total) {
        if (el) el.innerHTML = '<p class="muted small">아직 친 판이 없습니다</p>';
        if (bar) bar.innerHTML = '';
        fitTopbar();
        return;
    }
    const cur = b.current.kind ? `pd-${b.current.kind}` : '';
    const cells = cellsHtml(b.marks);
    const joker = b.jokers ? ` · <span class="br-joker-t">조커 패 ${b.jokers}</span>` : '';
    if (el) {
        el.innerHTML = `<div class="br-head"><b>최근 ${b.total}판 성적</b><small class="muted">쉰 판 제외 · 조커 = 패 · 왼쪽 = 최신</small></div>
        <div class="br-sum">
            <span class="br-rate">${pct(b.rate)}</span>
            <span><b class="pd-win">${b.wins}승</b> <b class="pd-lose">${b.losses}패</b>${joker}</span>
            <span>현재 <b class="${cur}">${streakText(b)}</b></span>
            <span>최대 연패 <b class="pd-lose">${b.max_lose}연패</b></span>
        </div>
        <div class="br-cells">${cells}</div>`;
    }
    if (bar) {
        bar.innerHTML = `<div class="bet-bar-line"><b class="pd-win">${b.wins}승</b><b class="pd-lose">${b.losses}패</b></div>
        <div class="br-cells">${cells}</div>`;
    }
    fitTopbar();
}
