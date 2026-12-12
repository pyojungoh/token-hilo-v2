// 분석기별 승률 (서버 계산). 지금 상황 승률 높은 순. '사용' = 이번 종합 픽에 쓰인 유리한 분석기.
import { streakText } from './pred-common.js';

const COLOR_TEXT = { RED: '레드', BLACK: '블랙' };
const COLOR_CLASS = { RED: 'v-red', BLACK: 'v-black' };
const pct = (r) => (r == null ? '-' : `${(r * 100).toFixed(1)}%`);

function rateCell(rate) {
    if (rate == null) return '<td class="muted">-</td>';
    const cls = rate >= 0.55 ? 'good' : rate < 0.45 ? 'bad' : '';
    return `<td class="as-rate ${cls}">${pct(rate)}</td>`;
}

export function renderAnalyzerStats(state) {
    const el = document.getElementById('analyzer-stats');
    const list = state.prediction?.analyzers;
    if (!list) {
        el.innerHTML = '<p class="muted">예측 불러오는 중</p>';
        return;
    }
    const rows = [...list].sort((a, b) => (b.state_rate ?? -1) - (a.state_rate ?? -1)).map((a, i) => {
        const next = a.next?.color
            ? `<span class="pd-color ${COLOR_CLASS[a.next.color]}">${COLOR_TEXT[a.next.color]}</span>`
            : '<span class="pd-color none">보류</span>';
        const cur = a.current.kind ? `pd-${a.current.kind}` : '';
        return `<tr class="${a.used ? 'as-used' : ''}">
            <td>${i + 1}</td><th>${a.label}${a.used ? ' <small class="pd-win">사용</small>' : ''}</th><td>${next}</td>
            ${rateCell(a.state_rate)}${rateCell(a.trend_rate)}
            ${rateCell(a.rate)}${rateCell(a.recent_rate)}
            <td>${a.wins}/${a.total}</td>
            <td class="${cur}">${streakText(a)}</td>
            <td class="pd-win">${a.max_win}</td><td class="pd-lose">${a.max_lose}</td>
            <td class="muted">${a.abstain}</td>
        </tr>`;
    }).join('');
    el.innerHTML = `<table class="as-table">
        <thead><tr><th>순위</th><th>분석기</th><th>다음 회차</th>
            <th title="지금과 같은 상황(퐁당 중/줄 2개째 등)에서의 최근 승률 (표본 적으면 추세 승률 쪽으로 보정)">지금 상황 승률</th>
            <th title="최근일수록 크게 반영한 승률 (표본 적으면 50% 쪽으로 보정)">추세 승률</th>
            <th>전체 승률</th><th>최근 100회</th>
            <th>적중/판단</th><th>현재</th><th>최대 연승</th><th>최대 연패</th><th>보류</th></tr></thead>
        <tbody>${rows}</tbody></table>`;
}


// 예측기별 최근 15회 승률 순위 (별도 박스). 회차=최근 15회 중 판단 수.
export function renderAnalyzer15(state) {
    const el = document.getElementById('analyzer-15');
    if (!el) return;
    const list = state.prediction?.analyzers;
    if (!list) {
        el.innerHTML = '<p class="muted">예측 불러오는 중</p>';
        return;
    }
    const loseLen = (x) => (x.current.kind === 'lose' ? x.current.length : 0);
    const rows = [...list]
        .filter((a) => a.next?.color)
        .sort((a, b) => loseLen(b) - loseLen(a) || (a.rate15 ?? 2) - (b.rate15 ?? 2))
        .reverse()
        .map((a, i) => {
        const next = `<span class="pd-color ${COLOR_CLASS[a.next.color]}">${COLOR_TEXT[a.next.color]}</span>`;
        const res = a.current.kind
            ? `<td class="${a.current.kind === 'win' ? 'pd-win' : 'pd-lose'}">${a.current.kind === 'win' ? 'O' : 'X'}</td>`
            : '<td class="muted">-</td>';
        const cur = a.current.kind ? `pd-${a.current.kind}` : '';
        return `<tr class="${a.used ? 'as-used' : ''}">
            <td>${i + 1}</td><th>${a.label}${a.used ? ' <small class="pd-win">사용</small>' : ''}</th>
            <td class="muted">${a.n15 ?? 0}</td><td>${next}</td>${res}
            ${rateCell(a.rate15)}<td class="${cur}">${streakText(a)}</td>
        </tr>`;
    }).join('');
    el.innerHTML = `<table class="as-table">
        <thead><tr><th>순위</th><th>분석기</th>
            <th title="최근 15회 중 보류 빼고 판단한 회차 수">회차</th>
            <th>다음 픽</th><th>최근 결과</th>
            <th title="최근 15회 승률 (보류 제외)">15회 승률</th><th>연패/연승</th></tr></thead>
        <tbody>${rows || '<tr><td colspan="7" class="muted">지금 픽을 낸 예측기가 없어요</td></tr>'}</tbody></table>`;
}

// 모바일 상단 고정바: 반전 순위 1위 예측기 + 참여 분석기 검:빨 픽 비율
export function renderTopLeader(state) {
    const el = document.getElementById('top-leader');
    if (!el) return;
    const list = state.prediction?.analyzers;
    const parts = (list || []).filter((a) => a.next?.color);
    if (!parts.length) {
        el.innerHTML = '<span class="tl-empty">지금 픽을 낸 예측기가 없어요</span>';
        return;
    }
    const loseLen = (x) => (x.current.kind === 'lose' ? x.current.length : 0);
    const order = [...parts].sort((a, b) => loseLen(b) - loseLen(a) || (a.rate15 ?? 2) - (b.rate15 ?? 2));
    order.reverse();
    const top = order[0];
    const blacks = parts.filter((a) => a.next.color === 'BLACK').length;
    const reds = parts.length - blacks;
    const st = top.current.kind === 'win'
        ? `<b class="pd-win">${top.current.length}연승째</b>`
        : (top.current.kind === 'lose' ? `<b class="pd-lose">${top.current.length}연패째</b>` : '<b>-</b>');
    const rate = top.rate15 == null ? '-' : `${(top.rate15 * 100).toFixed(1)}%`;
    const chip = `<span class="pd-color ${COLOR_CLASS[top.next.color]}">${COLOR_TEXT[top.next.color]}</span>`;
    el.innerHTML = `<span class="tl-rank">1위</span><span class="tl-name">${top.label}</span>${chip}`
        + `<span class="tl-sep">·</span>${st}`
        + `<span class="tl-sep">·</span><span>승률 <b>${rate}</b></span>`
        + `<span class="tl-sep">·</span><span>참여 <b>${parts.length}</b></span>`
        + `<span class="tl-sep">·</span><span class="tl-black">검 ${blacks}</span> : <span class="tl-red">빨 ${reds}</span>`;
}
