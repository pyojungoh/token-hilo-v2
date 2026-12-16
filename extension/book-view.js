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

function renderBook(saved) {
    const now = document.getElementById('book-now');
    const list = document.getElementById('book-list');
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
    const days = [];
    books.forEach((row, index) => {
        if (!row || String(row.date || '').slice(0, 7) !== key) return;
        days.push({ row, index });
    });
    days.reverse().forEach(({ row, index }) => {
        const line = document.createElement('p');
        line.className = 'day';
        const open = document.createElement('button');
        open.type = 'button';
        open.textContent = `${dayLabel(row.date)} ${won(row.start)}으로 시작, 손익 ${won(row.profit)}`;
        open.addEventListener('click', () => { bookView = { kind: 'day', date: row.date }; chrome.storage.local.get(null, renderBook); });
        const del = document.createElement('button');
        del.type = 'button';
        del.textContent = '지우기';
        del.addEventListener('click', () => dropBook(index));
        line.append(open, del);
        list.appendChild(line);
    });
    if (days.length === 0) list.append('이 달 기록이 없습니다.');
}

function renderDay(list, books, logs, date) {
    addBack(list, () => { bookView = { kind: 'month', key: String(date).slice(0, 7) }; });
    const sessions = books.filter((row) => row && row.date === date);
    const start = sessions.length ? Math.floor(Number(sessions[0].start) || 0) : 0;
    const profit = sessions.reduce((sum, row) => sum + Math.floor(Number(row.profit) || 0), 0);
    const head = document.createElement('p');
    head.textContent = `${dayLabel(date)}은 ${won(start)}으로 시작해서 손익 ${won(profit)}입니다.`;
    list.appendChild(head);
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
    const color = row.color === 'RED' ? '빨강' : row.color === 'BLACK' ? '검정' : '쉼';
    const amount = won(row.amount);
    if (!row.result) return `${row.when || ''} ${row.gameID}회 ${color}에 ${amount}을 걸었습니다. 그때 수익 ${won(row.profit)}.`;
    const result = row.result === 'RED' ? '빨강' : row.result === 'BLACK' ? '검정' : '조커';
    const delta = Math.floor(Number(row.delta) || 0);
    const word = delta > 0 ? '이김' : '짐';
    return `${row.when || ''} ${row.gameID}회 ${color}에 ${amount}. 결과는 ${result}. ${won(Math.abs(delta))} ${word}. 그때 수익 ${won(row.profit)}.`;
}
