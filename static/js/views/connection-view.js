const LABELS = { ok: '실시간 연결됨', down: '연결 끊김 · 재연결 중', connecting: '연결 중…' };

export function renderConnection(status) {
    const el = document.getElementById('connection');
    el.classList.remove('ok', 'down');
    if (status === 'ok' || status === 'down') el.classList.add(status);
    el.querySelector('.label').textContent = LABELS[status] || LABELS.connecting;
}
