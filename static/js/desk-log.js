import { commaWon } from './money-input.js';
/* 기록 칸: 전체 줄을 스크롤로 보고, 필요하면 지운다. 고치기는 손익에만 있다. */

function paintLog(box, rows, reload) {
    if (!box) return;
    box.textContent = '';
    box.classList.add('log-scroll');
    if (!rows.length) {
        box.textContent = '아직 없습니다.';
        return;
    }
    rows.forEach((row) => {
        const line = document.createElement('p');
        line.className = row.lose4 ? 'log-line lose4' : 'log-line';
        const text = document.createElement('span');
        text.textContent = commaWon(row.line || '');
        const del = document.createElement('button');
        del.type = 'button';
        del.textContent = '지우기';
        del.addEventListener('click', async () => {
            await fetch(`/api/bet-log/${encodeURIComponent(row.id)}`, { method: 'DELETE' });
            reload();
        });
        line.append(text, del);
        box.appendChild(line);
    });
}

export async function loadFullLog(reload) {
    const res = await fetch('/api/bet-log?n=1000', { cache: 'no-store' });   // [2026-12-30] 전체(7MB) 대신 최근 1000줄
    const data = await res.json();
    const rows = Array.isArray(data.rows) ? data.rows : [];
    paintLog(document.getElementById('m-log-lines'), rows, reload);
    return rows;
}
