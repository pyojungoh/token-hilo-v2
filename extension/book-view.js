/* 손익 칸: 월 목록, 날짜를 누르면 그날, 줄은 지울 수 있다. */
let bookView = { kind: 'months' };

function won(n) {
    return `${Math.floor(Number(n) || 0).toLocaleString('ko-KR')}원`;
}

function todayKey() {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}

function monthLabel(key) {
    const parts = String(key || '').split('-');
    if (parts.length < 2) return key;
    return `${Number(parts[0])}년 ${Number(parts[1])}월`;
}

function dayLabel(key) {
    const parts = String(key || '').split('-');
    if (parts.length !== 3) return key || '';
    return `${Number(parts[1])}월 ${Number(parts[2])}일`;
}

function dropBook(index) {
    chrome.storage.local.get({ books: [] }, (saved) => {
        const books = Array.isArray(saved.books) ? saved.books : [];
        chrome.storage.local.set({ books: books.filter((_, i) => i !== index) });
    });
}

function dropLog(id) {
    chrome.runtime.sendMessage({ type: 'bet-log-drop', id }).catch(() => {});
}

function signWon(n) {
    const value = Math.floor(Number(n) || 0);
    const body = `${Math.abs(value).toLocaleString('ko-KR')}원`;
    if (value > 0) return `+${body}`;
    if (value < 0) return `-${body}`;
    return body;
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

function earnText(books) {
    const rows = (books || []).filter((row) => row);
    const line = (mark, key) => {
        const hit = rows.filter((row) => Math.floor(Number(row[key]) || 0) > 0);
        if (!hit.length) return `${mark}을 번 기록이 아직 없습니다.`;
        const avg = Math.round(hit.reduce((sum, row) => sum + Math.floor(Number(row[key]) || 0), 0) / hit.length);
        return `${mark}은 ${hit.length}번 기록에서 평균 ${spanText(avg)} 걸렸습니다.`;
    };
    return `${line('5만 원', 'hit50')} ${line('10만 원', 'hit100')}`;
}

function rowEnd(row) {
    const end = Math.floor(Number(row && row.end));
    if (Number.isFinite(end) && row && row.end !== undefined && row.end !== null && row.end !== '') return end;
    return Math.floor(Number(row && row.start) || 0) + Math.floor(Number(row && row.profit) || 0);
}

function renderBook(saved) {
    const now = document.getElementById('book-now');
    const list = document.getElementById('book-list');
    const earn = document.getElementById('book-earn');
    if (!now || !list) return;
    const books = Array.isArray(saved.books) ? saved.books : [];
    const logs = Array.isArray(saved.betLog) ? saved.betLog : [];
    const today = todayKey();
    const todayRows = books.filter((row) => row && row.date === today);
    const todayProfit = todayRows.reduce((sum, row) => sum + Math.floor(Number(row.profit) || 0), 0);
    const todayStart = todayRows.length ? Math.floor(Number(todayRows[0].start) || 0) : 0;
    now.textContent = todayRows.length
        ? `오늘은 ${won(todayStart)}으로 시작해서 손익 ${won(todayProfit)}입니다.`
        : '오늘 손익이 없습니다.';
    if (earn) earn.textContent = earnText(books);
    list.textContent = '';
    if (bookView.kind === 'day') renderDay(list, books, logs, bookView.date);
    else if (bookView.kind === 'month') renderMonth(list, books, bookView.key);
    else renderMonths(list, books);
}

function renderMonths(list, books) {
    const buckets = new Map();
    books.forEach((row, index) => {
        if (!row || !row.date) return;
        const key = String(row.date).slice(0, 7);
        const bucket = buckets.get(key) || { key, profit: 0, count: 0 };
        bucket.profit += Math.floor(Number(row.profit) || 0);
        bucket.count += 1;
        buckets.set(key, bucket);
        row._index = index;
    });
    const keys = [...buckets.keys()].sort().reverse();
    if (!keys.length) {
        list.textContent = '아직 손익이 없습니다.';
        return;
    }
    keys.forEach((key) => {
        const bucket = buckets.get(key);
        const line = document.createElement('p');
        line.className = 'day';
        const open = document.createElement('button');
        open.type = 'button';
        open.textContent = `${monthLabel(key)} 손익 ${won(bucket.profit)}`;
        open.addEventListener('click', () => { bookView = { kind: 'month', key }; chrome.storage.local.get(null, renderBook); });
        line.appendChild(open);
        list.appendChild(line);
    });
}

function renderMonth(list, books, key) {
    addBack(list, () => { bookView = { kind: 'months' }; });
    const days = new Map();
    books.forEach((row) => {
        if (!row || String(row.date || '').slice(0, 7) !== key) return;
        const bucket = days.get(row.date) || { date: row.date, profit: 0 };
        bucket.profit += Math.floor(Number(row.profit) || 0);
        days.set(row.date, bucket);
    });
    const keys = [...days.keys()].sort().reverse();
    keys.forEach((date) => {
        const bucket = days.get(date);
        const line = document.createElement('p');
        line.className = 'day';
        const open = document.createElement('button');
        open.type = 'button';
        open.textContent = `${dayLabel(date)} 손익 ${signWon(bucket.profit)}`;
        open.addEventListener('click', () => { bookView = { kind: 'day', date }; chrome.storage.local.get(null, renderBook); });
        line.appendChild(open);
        list.appendChild(line);
    });
    if (!keys.length) list.append('이 달 기록이 없습니다.');
}

function renderDay(list, books, logs, date) {
    addBack(list, () => { bookView = { kind: 'month', key: String(date).slice(0, 7) }; });
    const sessions = [];
    books.forEach((row, index) => {
        if (row && row.date === date) sessions.push({ row, index });
    });
    const start = sessions.length ? sessions[0].row.start : null;
    const profit = sessions.reduce((sum, item) => sum + Math.floor(Number(item.row.profit) || 0), 0);
    const head = document.createElement('p');
    head.textContent = start === null || start === undefined
        ? `${dayLabel(date)}은 시작할 때 보유를 못 읽었습니다. 손익 ${signWon(profit)}입니다.`
        : `${dayLabel(date)}은 시작할 때 ${won(start)}에서 손익 ${signWon(profit)}입니다.`;
    list.appendChild(head);
    sessions.forEach(({ row, index }, nth) => {
        const block = document.createElement('p');
        block.className = 'day';
        const text = document.createElement('span');
        text.textContent = [
            `${nth + 1}번${row.open ? ' 진행 중' : ''}`,
            `시작할 때 보유 ${row.start === null || row.start === undefined ? '못 읽음' : won(row.start)}`,
            `수익·손실 ${signWon(row.profit)}`,
            `초기화할 때 보유 ${won(rowEnd(row))}`,
            `시간 ${row.open ? '진행 중' : spanText(row.elapsed)}`,
        ].join('\n');
        const del = document.createElement('button');
        del.type = 'button';
        del.textContent = '지우기';
        del.addEventListener('click', () => dropBook(index));
        block.append(text, del);
        list.appendChild(block);
    });
    const matched = logs.filter((row) => row && row.date === date);
    if (!matched.length) {
        const empty = document.createElement('p');
        empty.textContent = '이날 배팅 줄이 없습니다.';
        list.appendChild(empty);
        return;
    }
    [...matched].reverse().forEach((row) => {
        const line = document.createElement('p');
        line.className = 'day';
        const text = document.createElement('span');
        text.textContent = logLine(row);
        const del = document.createElement('button');
        del.type = 'button';
        del.textContent = '지우기';
        del.addEventListener('click', () => dropLog(row.id));
        line.append(text, del);
        list.appendChild(line);
    });
}

function addBack(list, go) {
    const back = document.createElement('button');
    back.type = 'button';
    back.textContent = '목록';
    back.addEventListener('click', () => { go(); chrome.storage.local.get(null, renderBook); });
    list.appendChild(back);
}

function logLine(row) {
    const amount = won(row.amount);
    const when = row.when || '';
    if (row.hilo) {
        // [2026-12-29] HL 기록은 색과 구분해 표시 (▲HI/▼LO · 배당 · 결과 카드)
        const hl = `HL ${row.color === 'HI' ? '▲HI' : '▼LO'}${row.rate ? ' ' + row.rate + '배' : ''}`;
        if (row.sent === false) return `${when} ❌ ${hl} ${amount} 안 들어감`;
        if (!row.result) return `${when} ✅ ${hl} ${amount} 걸림`;
        if (row.result === '?') return `${when} ❔ ${hl} ${amount} 결과 못 찾음`;
        const d = Math.floor(Number(row.delta) || 0);
        return `${when} ✅ ${hl} ${amount} → ${row.result} ${d > 0 ? '+' : ''}${d.toLocaleString('ko-KR')}원`;
    }
    const color = row.color === 'RED' ? '🔴' : row.color === 'BLACK' ? '⚫' : '⬜';
    if (row.sent === false) return `${when} ❌ ${color} ${amount} 안 들어감`;
    if (!row.result) return `${when} ✅ ${color} ${amount} 걸림`;
    const result = row.result === 'RED' ? '🔴' : row.result === 'BLACK' ? '⚫' : '🃏';
    const delta = Math.floor(Number(row.delta) || 0);
    const sign = delta > 0 ? `+${delta.toLocaleString('ko-KR')}` : delta.toLocaleString('ko-KR');
    return `${when} ✅ ${color} ${amount} → ${result} ${sign}원`;
}

function renderLiveLog(saved) {
    const box = document.getElementById('live-log');
    if (!box) return;
    const logs = (Array.isArray(saved.betLog) ? saved.betLog : []).slice(-8).reverse();
    box.textContent = '';
    if (!logs.length) {
        box.textContent = '아직 없습니다.';
        return;
    }
    logs.forEach((row) => {
        const line = document.createElement('p');
        line.className = 'memo';
        line.textContent = logLine(row);
        box.appendChild(line);
    });
}
