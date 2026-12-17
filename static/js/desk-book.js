/* 손익: 날짜 목록을 누르고 들어가면 시작 보유, 순익, 합산, 시간이 보인다. */

let bookView = { kind: 'days', date: '' };
let last = null;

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

function dayText(key) {
    const parts = String(key || '').split('-');
    if (parts.length !== 3) return key || '';
    return `${Number(parts[1])}월 ${Number(parts[2])}일`;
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

function lineButton(label, onClick) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.addEventListener('click', onClick);
    return button;
}

function redraw() {
    if (last) renderDeskBook(last);
}

export function renderDeskBook({ sessions, betRows, send }) {
    last = { sessions, betRows, send };
    const box = document.getElementById('desk-sessions');
    const earn = document.getElementById('desk-earn');
    if (!box) return;
    const rows = Array.isArray(sessions) ? sessions : [];
    if (earn) earn.textContent = earnText(rows);
    if (bookView.kind === 'day' && !rows.some((row) => row.date === bookView.date)) bookView = { kind: 'days', date: '' };
    box.textContent = '';
    if (bookView.kind === 'day') renderDay(box, rows, betRows, send);
    else renderDays(box, rows);
}

function renderDays(box, rows) {
    const days = new Map();
    rows.forEach((row) => {
        const bucket = days.get(row.date) || { date: row.date, profit: 0, count: 0 };
        bucket.profit += row.profit;
        bucket.count += 1;
        days.set(row.date, bucket);
    });
    const keys = [...days.keys()].sort().reverse();
    if (!keys.length) {
        box.textContent = '아직 손익이 없습니다.';
        return;
    }
    keys.forEach((date) => {
        const bucket = days.get(date);
        const line = document.createElement('p');
        line.className = 'desk-book-line';
        line.appendChild(lineButton(`${dayText(date)} 손익 ${signWon(bucket.profit)}`, () => {
            bookView = { kind: 'day', date };
            redraw();
        }));
        box.appendChild(line);
    });
}

function renderDay(box, rows, betRows, send) {
    const date = bookView.date;
    const back = document.createElement('p');
    back.className = 'desk-book-line';
    back.appendChild(lineButton('날짜 목록', () => {
        bookView = { kind: 'days', date: '' };
        redraw();
    }));
    box.appendChild(back);
    const sessions = rows.map((row, index) => ({ row, index })).filter((item) => item.row.date === date);
    sessions.forEach(({ row, index }, nth) => {
        const block = document.createElement('div');
        block.className = 'desk-detail';
        const text = document.createElement('p');
        text.textContent = [
            `${nth + 1}번${row.open ? ' 진행 중' : ''}`,
            `시작 보유 ${won(row.start)}`,
            `순익 ${signWon(row.profit)}`,
            `합산 ${won(rowEnd(row))}`,
            `시간 ${row.open ? '진행 중' : spanText(row.elapsed)}`,
        ].join('\n');
        const del = lineButton('지우기', () => {
            send({ sessions: rows.filter((_, i) => i !== index) });
        });
        del.className = 'drop';
        block.append(text, del);
        box.appendChild(block);
    });
    const matched = (Array.isArray(betRows) ? betRows : []).filter((row) => row && row.date === date);
    const head = document.createElement('p');
    head.className = 'group';
    head.textContent = '배팅 줄';
    box.appendChild(head);
    if (!matched.length) {
        const empty = document.createElement('p');
        empty.textContent = '이날 배팅 줄은 최근 기록에 없습니다.';
        box.appendChild(empty);
        return;
    }
    matched.forEach((row) => {
        const line = document.createElement('p');
        line.className = 'desk-book-line';
        const text = document.createElement('span');
        text.textContent = row.line || '';
        line.appendChild(text);
        box.appendChild(line);
    });
}
