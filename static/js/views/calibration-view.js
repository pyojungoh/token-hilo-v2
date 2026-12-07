// 시각 보정 버튼(배팅 시작, 배팅 마감, 카드 오픈). 클릭 시각을 서버 시계로 환산해 보내고, 계산은 서버가 한다.
import { serverNowSec } from '../store.js';

function infoText(info) {
    const when = info.lead >= 0 ? `결과 기록 ${info.lead.toFixed(2)}초 전` : `결과 기록 ${(-info.lead).toFixed(2)}초 후`;
    const source = { manual: `직접 보정 ${info.samples}회`, auto: '카드 수신 시각 자동', default: '기본값' }[info.source] || '';
    const parts = [when, source];
    if (info.spread != null) parts.push(`편차 ${info.spread.toFixed(2)}초`);
    return parts.join(' · ');
}

function renderEvents(events, rejectedEvent) {
    Object.entries(events || {}).forEach(([name, info]) => {
        const el = document.getElementById(`calibration-${name}`);
        if (!el) return;
        el.textContent = infoText(info) + (name === rejectedEvent ? ' · 방금 클릭은 범위 밖이라 제외' : '');
    });
}

export function setupCalibration(socket) {
    document.querySelectorAll('[data-calibrate]').forEach((btn) => {
        btn.addEventListener('pointerdown', () => {
            socket.emit('calibrate_event', { event: btn.dataset.calibrate, at: serverNowSec() });
        });
    });
    document.getElementById('calibrate-reset').addEventListener('click', () => {
        socket.emit('reset_calibration');
    });
    socket.on('calibration_result', (data) => {
        renderEvents(data.events, data.sample === null ? data.event : null);
    });
}

export function renderCalibration(state) {
    renderEvents(state.timing?.events);
}
