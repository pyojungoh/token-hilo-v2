/* 기록 칸: 전체 줄을 스크롤로 보고, 고치고, 지운다. */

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
        line.className = row.lose4 ? 'desk-book-line lose4' : 'desk-book-line';
        const text = document.createElement('span');
        text.textContent = row.line || '';
        const edit = document.createElement('button');
        edit.type = 'button';
        edit.textContent = '고치기';
        edit.addEventListener('click', async () => {
            const next = window.prompt('고칠 내용', row.line || '');
            if (next === null) return;
            await fetch(`/api/bet-log/${encodeURIComponent(row.id)}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ note: next }),
            });
            reload();
        });
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'drop';
        del.textContent = '지우기';
        del.addEventListener('click', async () => {
            await fetch(`/api/bet-log/${encodeURIComponent(row.id)}`, { method: 'DELETE' });
            reload();
        });
        line.append(text, edit, del);
        box.appendChild(line);
    });
}

export async function loadFullLog(reload) {
    const res = await fetch('/api/bet-log?all=1', { cache: 'no-store' });
    const data = await res.json();
    const rows = Array.isArray(data.rows) ? data.rows : [];
    paintLog(document.getElementById('m-log-lines'), rows, reload);
    return rows;
}
