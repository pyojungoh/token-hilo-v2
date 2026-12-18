/* 손익: 표로 보고, 고치고, 지운다. 시작은 보유 금액이다. */

let last = null;
let editing = -1;

function signWon(n) {
    const value = Math.floor(Number(n) || 0);
    const body = `${Math.abs(value).toLocaleString('ko-KR')}원`;
    if (value > 0) return `+${body}`;
    if (value < 0) return `-${body}`;
    return body;
}

function won(n) {
    return `${Math.floor(Number(n) || 0).toLocaleString('ko-KR')}원`;
}

function spanText(ms) {
    const sec = Math.max(0, Math.floor((Number(ms) || 0) / 1000));
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    if (h) return `${h}시간 ${m}분`;
    if (m) return `${m}분 ${s}초`;
    return `${s}초`;
}

function rowEnd(row) {
    const end = Math.floor(Number(row && row.end));
    if (Number.isFinite(end) && row && row.end !== undefined && row.end !== null && row.end !== '') return end;
    return Math.floor(Number(row && row.start) || 0) + Math.floor(Number(row && row.profit) || 0);
}

function earnText(sessions) {
    const line = (mark, key) => {
        const hit = sessions.filter((row) => Math.floor(Number(row[key]) || 0) > 0);
        if (!hit.length) return `${mark}을 번 기록이 아직 없습니다.`;
        const avg = Math.round(hit.reduce((sum, row) => sum + Math.floor(Number(row[key]) || 0), 0) / hit.length);
        return `${mark}은 ${hit.length}번 기록에서 평균 ${spanText(avg)} 걸렸습니다.`;
    };
    return `${line('5만 원', 'hit50')} ${line('10만 원', 'hit100')}`;
}

function redraw() {
    if (last) renderDeskBook(last);
}

export function sessionPreview(state) {
    const started = Math.floor(Number(state && state.sessionStartedAt) || 0);
    const start = state && state.sessionStart;
    const money = state && state.tableMoney;
    const startN = start === null || start === undefined ? null : Math.floor(Number(start));
    const moneyN = money === null || money === undefined ? null : Math.floor(Number(money));
    let profit = Math.floor(Number(state && state.sessionProfit) || 0);
    let end = startN === null ? moneyN : startN + profit;
    if (startN !== null && moneyN !== null) {
        end = moneyN;
        profit = moneyN - startN;
    }
    const paused = Math.floor(Number(state && state.sessionPausedAt) || 0);
    const endAt = started && paused > started ? paused : Date.now();
    return {
        ready: !!started,
        start: startN,
        end,
        profit,
        elapsed: started ? Math.max(0, endAt - started) : 0,
        moneyKnown: moneyN !== null,
        startKnown: startN !== null,
    };
}

export function askReset(state) {
    const box = document.getElementById('desk-reset-ask');
    const preview = sessionPreview(state || {});
    if (!box || !preview.ready) return Promise.resolve('save');
    const cell = (value, known) => (known ? won(value) : '모름');
    box.hidden = false;
    box.querySelector('[data-preview="start"]').textContent = cell(preview.start, preview.startKnown);
    box.querySelector('[data-preview="end"]').textContent = cell(preview.end, preview.moneyKnown || preview.startKnown);
    box.querySelector('[data-preview="profit"]').textContent = signWon(preview.profit);
    box.querySelector('[data-preview="sum"]').textContent = cell(preview.end, preview.moneyKnown || preview.startKnown);
    box.querySelector('[data-preview="time"]').textContent = spanText(preview.elapsed);
    return new Promise((resolve) => {
        const done = (answer) => {
            box.hidden = true;
            box.querySelectorAll('button').forEach((button) => { button.onclick = null; });
            resolve(answer);
        };
        box.querySelector('[data-reset="save"]').onclick = () => done('save');
        box.querySelector('[data-reset="drop"]').onclick = () => done('drop');
        box.querySelector('[data-reset="cancel"]').onclick = () => done('cancel');
    });
}

export function renderDeskBook({ sessions, send }) {
    last = { sessions, send };
    const box = document.getElementById('desk-sessions');
    const earn = document.getElementById('desk-earn');
    if (!box) return;
    const rows = Array.isArray(sessions) ? sessions : [];
    if (earn) earn.textContent = earnText(rows);
    box.textContent = '';
    if (!rows.length) {
        box.textContent = '아직 손익이 없습니다.';
        return;
    }
    const table = document.createElement('table');
    table.className = 'desk-table desk-book-table';
    table.innerHTML = '<thead><tr><th>날짜</th><th>시작 보유</th><th>순익</th><th>합산</th><th>시간</th><th></th></tr></thead>';
    const body = document.createElement('tbody');
    rows.map((row, index) => ({ row, index })).reverse().forEach(({ row, index }) => {
        const tr = document.createElement('tr');
        if (editing === index) {
            tr.appendChild(editRow(row, index, rows, send));
            body.appendChild(tr);
            return;
        }
        tr.innerHTML = `<td>${row.date || ''}${row.open ? ' 진행' : ''}</td><td>${won(row.start)}</td><td>${signWon(row.profit)}</td><td>${won(rowEnd(row))}</td><td>${row.open ? '진행 중' : spanText(row.elapsed)}</td>`;
        const act = document.createElement('td');
        const edit = document.createElement('button');
        edit.type = 'button';
        edit.textContent = '고치기';
        edit.addEventListener('click', () => { editing = index; redraw(); });
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'drop';
        del.textContent = '지우기';
        del.addEventListener('click', () => send({ sessions: rows.filter((_, i) => i !== index) }));
        act.append(edit, del);
        tr.appendChild(act);
        body.appendChild(tr);
    });
    table.appendChild(body);
    box.appendChild(table);
}

function editRow(row, index, rows, send) {
    const cell = document.createElement('td');
    cell.colSpan = 6;
    const start = document.createElement('input');
    start.type = 'number';
    start.value = String(Math.floor(Number(row.start) || 0));
    const end = document.createElement('input');
    end.type = 'number';
    end.value = String(rowEnd(row));
    const save = document.createElement('button');
    save.type = 'button';
    save.textContent = '저장';
    save.addEventListener('click', () => {
        const startN = Math.floor(Number(start.value) || 0);
        const endN = Math.floor(Number(end.value) || 0);
        const next = rows.map((item, i) => (i === index ? { ...item, start: startN, end: endN, profit: endN - startN, open: false } : item));
        editing = -1;
        send({ sessions: next });
    });
    const cancel = document.createElement('button');
    cancel.type = 'button';
    cancel.textContent = '그만';
    cancel.addEventListener('click', () => { editing = -1; redraw(); });
    cell.append('시작 보유 ', start, ' 합산 ', end, ' ', save, cancel);
    return cell;
}
