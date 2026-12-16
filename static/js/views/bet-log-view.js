/* 대시보드 아래 배팅 기록. 서버에 쌓인 줄을 보여 주고 지울 수 있다. */

function paint(rows) {
    const box = document.getElementById('bet-log');
    if (!box) return;
    box.textContent = '';
    if (!rows.length) {
        box.textContent = '아직 배팅 기록이 없습니다.';
        return;
    }
    rows.forEach((row) => {
        const line = document.createElement('p');
        line.className = 'bet-log-line';
        const text = document.createElement('span');
        text.textContent = row.line || '';
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = '지우기';
        button.addEventListener('click', async () => {
            await fetch(`/api/bet-log/${encodeURIComponent(row.id)}`, { method: 'DELETE' });
            load();
        });
        line.append(text, button);
        box.appendChild(line);
    });
}

async function load() {
    try {
        const res = await fetch('/api/bet-log', { cache: 'no-store' });
        const data = await res.json();
        paint(Array.isArray(data.rows) ? data.rows : []);
    } catch (e) { /* 기록이 안 오면 다음 번에 다시 본다 */ }
}

export function setupBetLog() {
    if (!document.getElementById('bet-log')) return;
    load();
    setInterval(load, 5000);
}
