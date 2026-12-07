// 회차·배팅 마감·카드 오픈 시각. 서버 결과 시계(timing)를 표시만 한다.
import { serverNowSec } from '../store.js';

const PHASE_LABELS = { betting: '배팅 중', restart: '결과 처리', result: '결과 발표' };

function setText(id, text) {
    document.getElementById(id).textContent = text;
}

// 기준 시각 이후 경과를 주기로 감아 [0, period) 로 만든다
function wrap(sec, period) {
    return ((sec % period) + period) % period;
}

export function renderRound(state) {
    setText('latest-round', state.latest_round ?? '-');
    setText('next-round', state.status?.round ?? state.next_round ?? '-');
    setText('mini-round', state.status?.round ?? state.next_round ?? '-');
    setText('phase', PHASE_LABELS[state.status?.phase] || state.status?.phase || '-');
    document.getElementById('phase').dataset.phase = state.status?.phase || '';
    const t = state.timing;
    setText('period', t ? `${t.period.toFixed(2)}초` : '-');
    setText('timing-note', t
        ? `원본 결과 기록 시각 기준 오차 ±${t.precision.toFixed(2)}초 · ${t.samples}회차 표본`
        : '결과 시각 측정 중… (3회차 이상 모이면 정밀 추정)');
    renderCountdown(state);
}

export function renderCountdown(state) {
    const t = state.timing;
    if (!t || !t.last_card_open_at) {
        ['bet-close-countdown', 'bet-start-countdown', 'card-open-countdown', 'since-card-open', 'mini-count'].forEach((id) => setText(id, '-'));
        return;
    }
    const now = serverNowSec();
    const period = t.period;
    const sinceOpen = wrap(now - t.last_card_open_at, period);
    const toOpen = period - sinceOpen;
    const toClose = wrap(t.next_bet_close_at - now, period);
    const toStart = t.next_bet_start_at == null ? null : wrap(t.next_bet_start_at - now, period);
    const closeGap = wrap(t.next_card_open_at - t.next_bet_close_at, period);   // 마감 → 카드 오픈
    const startAt = t.next_bet_start_at == null ? null : wrap(t.next_bet_start_at - t.next_card_open_at, period);
    const closed = toOpen <= closeGap;

    const closeEl = document.getElementById('bet-close-countdown');
    closeEl.textContent = closed ? '마감' : `${toClose.toFixed(1)}초`;
    closeEl.classList.toggle('closed', closed);
    const miniEl = document.getElementById('mini-count');
    miniEl.textContent = closeEl.textContent;
    miniEl.classList.toggle('closed', closed);
    setText('bet-close-caption', t.samples >= 3 ? '배팅 마감까지' : '배팅 마감까지 (추정)');
    setText('bet-start-countdown', toStart == null ? '-' : `${toStart.toFixed(1)}초`);
    setText('card-open-countdown', `${toOpen.toFixed(1)}초`);
    setText('since-card-open', `${sinceOpen.toFixed(1)}초`);

    const fill = document.getElementById('cycle-fill');
    fill.style.width = `${(sinceOpen / period) * 100}%`;
    fill.classList.toggle('closed', closed);
    const closeLeft = (period - closeGap) / period * 100;
    document.getElementById('bet-close-mark').style.left = `${closeLeft}%`;
    const startMark = document.getElementById('bet-start-mark');
    const windowEl = document.getElementById('bet-window');
    if (startAt == null) {
        startMark.style.left = '-10px';
        windowEl.style.width = '0';
    } else {
        const startLeft = startAt / period * 100;
        startMark.style.left = `${startLeft}%`;
        const width = wrap(closeLeft - startLeft, 100);
        windowEl.style.left = `${startLeft}%`;
        windowEl.style.width = `${width}%`;
    }
}
