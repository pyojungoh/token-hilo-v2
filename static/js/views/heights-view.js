// 줄 높이 (서버 계산). 막대 맨 왼쪽이 최신(진행 중) 구간.
const VALUE_CLASS = { RED: 'v-red', BLACK: 'v-black', '정': 'v-jung', '꺽': 'v-kkeok' };
const VALUE_TEXT = { RED: '레드', BLACK: '블랙', '정': '정', '꺽': '꺽' };
const BAR_UNIT_PX = 12;
const BAR_MAX_PX = 120;

function chip(text, cls = '') {
    return `<span class="h-chip ${cls}">${text}</span>`;
}

function summaryHtml(h) {
    const { phase, streak, trend, current } = h;
    const parts = [];
    if (phase) {
        parts.push(chip(`${phase.label} · 줄 비율 ${Math.round(phase.line_ratio * 100)}% · 평균 ${phase.avg} · 최장 ${phase.max} (최근 ${phase.window}구간)`,
            phase.kind === 'high' ? 'h-high' : 'h-low'));
    }
    parts.push(streak.line
        ? chip(`줄 ${streak.line}개째 연속`, 'h-high')
        : chip(`퐁당 ${streak.pong}개째`, 'h-low'));
    parts.push(chip(`추세: ${trend.label}${trend.lengths.length ? ` [${trend.lengths.join('→')}]` : ''}`,
        trend.kind ? `h-${trend.kind}` : ''));
    const prev = current.prev_line ? ` (직전 줄 ${current.prev_line})` : '';
    parts.push(chip(`진행 중: ${VALUE_TEXT[current.value] || current.value} ${current.length}${prev}`, 'h-open'));
    return parts.join('');
}

function barsHtml(heights) {
    return heights.map((x) => {
        const px = Math.min(BAR_MAX_PX, x.length * BAR_UNIT_PX);
        const cls = ['h-bar', VALUE_CLASS[x.value] || '', x.open ? 'open' : '', x.length >= 2 ? 'line' : 'pong'].join(' ');
        return `<div class="h-col" title="${x.start}~${x.end}회차 · ${VALUE_TEXT[x.value] || x.value} ${x.length}">
            <span class="h-num">${x.length}</span>
            <div class="${cls}" style="height:${px}px"></div>
        </div>`;
    }).join('');
}

function render(name, h) {
    const summary = document.getElementById(`heights-${name}-summary`);
    const bars = document.getElementById(`heights-${name}-bars`);
    if (!h) {
        summary.innerHTML = '<p class="muted">데이터 모으는 중</p>';
        bars.innerHTML = '';
        return;
    }
    summary.innerHTML = summaryHtml(h);
    bars.innerHTML = barsHtml(h.heights);
}

export function renderHeights(state) {
    render('color', state.heights?.color);
    render('match', state.heights?.match);
}
