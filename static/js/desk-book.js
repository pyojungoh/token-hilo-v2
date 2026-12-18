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
    rows.map((row, index) => ({ row, index })).reverse().forEach(({ row, index }) => {
        box.appendChild(editing === index ? editCard(row, index, rows, send) : bookCard(row, index, rows, send));
    });
}

function dayText(key) {
    const parts = String(key || '').split('-');
    if (parts.length !== 3) return key || '';
    return `${Number(parts[1])}월 ${Number(parts[2])}일`;
}

function bookCard(row, index, rows, send) {
    const card = document.createElement('article');
    card.className = 'book-card';
    const profit = Math.floor(Number(row.profit) || 0);
    card.innerHTML = `<p class="book-date">${dayText(row.date)}${row.open ? ' · 진행 중' : ''}</p>
        <dl>
            <div><dt>시작 보유</dt><dd>${won(row.start)}</dd></div>
            <div><dt>순익</dt><dd class="${profit > 0 ? 'plus' : profit < 0 ? 'minus' : ''}">${signWon(profit)}</dd></div>
            <div><dt>합산</dt><dd>${won(rowEnd(row))}</dd></div>
            <div><dt>시간</dt><dd>${row.open ? '진행 중' : spanText(row.elapsed)}</dd></div>
        </dl>`;
    const act = document.createElement('p');
    act.className = 'book-actions';
    const edit = document.createElement('button');
    edit.type = 'button';
    edit.textContent = '고치기';
    edit.addEventListener('click', () => { editing = index; redraw(); });
    const del = document.createElement('button');
    del.type = 'button';
    del.textContent = '지우기';
    del.addEventListener('click', () => send({ sessions: rows.filter((_, i) => i !== index) }));
    act.append(edit, del);
    card.appendChild(act);
    return card;
}

function editCard(row, index, rows, send) {
    const card = document.createElement('article');
    card.className = 'book-card';
    const start = document.createElement('input');
    start.type = 'number';
    start.inputMode = 'numeric';
    start.value = String(Math.floor(Number(row.start) || 0));
    const end = document.createElement('input');
    end.type = 'number';
    end.inputMode = 'numeric';
    end.value = String(rowEnd(row));
    const startLabel = document.createElement('label');
    startLabel.append('시작 보유', start);
    const endLabel = document.createElement('label');
    endLabel.append('합산', end);
    const act = document.createElement('p');
    act.className = 'book-actions';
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
    act.append(save, cancel);
    card.append(startLabel, endLabel, act);
    return card;
}
