const SLOT_LABELS = { red: 'RED', black: 'BLACK', hi: 'HI', lo: 'LO', jqka: 'JQKA', 29: '3~8', joker: 'JOKER' };

export function renderTotals(state) {
    const el = document.getElementById('totals');
    const slots = state.totals?.slots;
    if (!slots || !Object.keys(slots).length) {
        el.innerHTML = '<p class="muted">원본 소켓 미연결</p>';
        return;
    }
    el.innerHTML = Object.entries(slots).map(([slot, v]) => `
        <div class="total-item">
            <div class="slot">${SLOT_LABELS[slot] || slot} · ${v.count}명</div>
            <div class="cash">${v.cash.toLocaleString()}</div>
        </div>`).join('');
}
