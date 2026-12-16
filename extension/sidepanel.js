const FALLBACK = [
    ['daily_mix', '오늘 6조합 종합'],
    ['daily1', '오늘1'],
    ['daily2', '오늘2'],
    ['daily3', '오늘3'],
    ['daily4', '오늘4'],
    ['daily5', '오늘5'],
    ['daily6', '오늘6'],
    ['pred', '예측픽'],
    ['leader_streak', '1순위 (연승)'],
    ['leader_rate', '1순위 (승률)'],
    ['cold', '꼴찌 픽 (15회≤39%)'],
    ['cold_all', '꼴찌 픽 (전체)'],
    ['merge6', '6종 종합'],
];

const DEFAULTS = {
    pickKey: 'daily_mix',
    labels: {},
    lastPick: null,
    oxCells: [],
    connected: false,
    error: '',
    running: false,
    betMode: 'fixed',
    betAmount: 10000,
    stopWin: 0,
    stopLose: 0,
    martinStep: 0,
    sessionProfit: 0,
    sessionWagered: 0,
    betState: '',
    bettingNow: false,
    paused: false,
    memos: [],
    bookStart: 0,
    books: [],
    streakStopOn: false,
    streakStopN: 4,
    telegramToken: '',
    telegramChat: '',
    telegramGoal: true,
    telegramMiss: true,
    telegramEmergency: true,
};

const pickEl = document.getElementById('pick');
const statusEl = document.getElementById('status');
const metaEl = document.getElementById('meta');
const runEl = document.getElementById('run');
const helpEl = document.getElementById('mode-help');
const amountEl = document.getElementById('amount');
const stopWinEl = document.getElementById('stop-win');
const stopLoseEl = document.getElementById('stop-lose');
const bookStartEl = document.getElementById('book-start');
const streakEl = document.getElementById('streak-n');
const tokenEl = document.getElementById('tg-token');
const chatEl = document.getElementById('tg-chat');

function won(n) {
    return `${Math.floor(Number(n) || 0).toLocaleString('ko-KR')}원`;
}

function todayKey() {
    const now = new Date();
    return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}

function dayLabel(key) {
    const parts = String(key || '').split('-');
    if (parts.length !== 3) return key || '';
    return `${Number(parts[1])}월 ${Number(parts[2])}일`;
}

function esc(text) {
    return String(text).replace(/[&<>"]/g, (ch) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
    }[ch]));
}

function nextAmount(saved) {
    const base = Math.floor(Number(saved.betAmount));
    if (!Number.isSafeInteger(base) || base < 5000) return null;
    if (saved.betMode !== 'martin') return base;
    const step = Math.floor(Number(saved.martinStep) || 0);
    if (step < 0 || step > 20) return null;
    const amount = base * (2 ** step);
    return Number.isSafeInteger(amount) ? amount : null;
}

function whole(value, fallback) {
    const n = Math.floor(Number(value));
    return Number.isFinite(n) && n >= 0 ? n : fallback;
}

function fillOptions(labels, selected) {
    if (document.activeElement === pickEl) return;
    const keys = FALLBACK.map(([key]) => key);
    Object.keys(labels || {}).forEach((key) => {
        if (!keys.includes(key)) keys.push(key);
    });
    const current = keys.includes(selected) ? selected : 'daily_mix';
    pickEl.innerHTML = keys.map((key) => {
        const name = (labels && labels[key]) || (FALLBACK.find((row) => row[0] === key) || [, key])[1];
        return `<option value="${esc(key)}">${esc(name)}</option>`;
    }).join('');
    pickEl.value = current;
}

function showPick(saved) {
    const pick = saved.lastPick || {};
    const color = pick.color === 'RED' ? 'red' : pick.color === 'BLACK' ? 'black' : 'rest';
    document.querySelectorAll('#colors button').forEach((button) => {
        const on = button.getAttribute('data-color') === color;
        button.classList.toggle('on', on);
        button.classList.toggle('blink', on && !!saved.bettingNow);
    });
    const live = document.getElementById('live');
    live.textContent = saved.bettingNow ? '배팅 중' : '대기';
    live.classList.toggle('on', !!saved.bettingNow);
    live.classList.toggle('blink', !!saved.bettingNow);
    const round = pick.gameID ? `${pick.gameID}회차` : '회차 없음';
    metaEl.textContent = pick.label ? `${pick.label} · ${round}` : round;
    if (saved.connected) {
        statusEl.textContent = '연결됨';
        statusEl.className = 'ok';
    } else {
        statusEl.textContent = saved.error || '연결 끊김';
        statusEl.className = 'bad';
    }
    const ox = document.getElementById('ox');
    ox.textContent = '';
    (saved.oxCells || []).slice(-20).slice().reverse().forEach((mark) => {
        const cell = document.createElement('span');
        cell.className = mark === 'O' ? 'ox o' : mark === 'X' ? 'ox x' : 'ox b';
        cell.textContent = mark === 'O' || mark === 'X' ? mark : '';
        ox.appendChild(cell);
    });
}

function rollOf(saved) {
    const books = Array.isArray(saved.books) ? saved.books : [];
    const open = [...books].reverse().find((row) => row && row.open);
    const start = open ? Math.floor(Number(open.start) || 0) : Math.floor(Number(saved.bookStart) || 0);
    const wagered = Math.floor(Number(saved.sessionWagered) || 0);
    const goal = start * 3;
    const left = Math.max(0, goal - wagered);
    const pct = goal > 0 ? Math.min(100, Math.round((wagered / goal) * 100)) : 0;
    return { start, wagered, goal, left, pct };
}

function showRoll(saved) {
    const roll = rollOf(saved);
    const line = document.getElementById('roll-line');
    const fill = document.getElementById('roll-fill');
    const text = document.getElementById('roll-text');
    if (roll.start <= 0) {
        line.textContent = '시작 금액을 적으면 롤링이 나옵니다.';
        if (fill) fill.style.width = '0';
        if (text) text.textContent = '충전금의 3배를 걸어야 환전할 수 있습니다.';
        return;
    }
    const sentence = roll.left === 0
        ? `롤링 ${roll.pct}%. 환전할 수 있습니다.`
        : `롤링 ${roll.pct}%. 환전까지 ${won(roll.left)} 남았습니다.`;
    line.textContent = sentence;
    if (fill) fill.style.width = `${roll.pct}%`;
    if (text) text.textContent = `${won(roll.wagered)} / ${won(roll.goal)}. ${sentence}`;
}

function showSettings(saved) {
    const mode = saved.betMode === 'martin' ? 'martin' : 'fixed';
    document.querySelectorAll('[data-mode]').forEach((button) => {
        button.classList.toggle('on', button.getAttribute('data-mode') === mode);
    });
    helpEl.textContent = mode === 'martin'
        ? '지면 금액을 두 배로 올립니다. 이기면 처음 금액으로 돌아옵니다.'
        : '매번 같은 금액을 씁니다.';
    runEl.textContent = saved.running ? '일시정지' : saved.paused ? '이어하기' : '시작';
    runEl.classList.toggle('on', !!saved.running);
    runEl.classList.toggle('blink', !!saved.bettingNow);
    const coming = nextAmount(saved);
    document.getElementById('next-amount').textContent = coming === null ? '금액 확인' : won(coming);
    const profit = Math.floor(Number(saved.sessionProfit) || 0);
    document.getElementById('bet-state').textContent = `${saved.betState || '대기'} · 수익 ${won(profit)}`;
    if (document.activeElement !== amountEl) amountEl.value = saved.betAmount || 10000;
    if (document.activeElement !== stopWinEl) stopWinEl.value = saved.stopWin || 0;
    if (document.activeElement !== stopLoseEl) stopLoseEl.value = saved.stopLose || 0;
    if (document.activeElement !== bookStartEl) bookStartEl.value = saved.bookStart || 0;
    if (document.activeElement !== streakEl) streakEl.value = saved.streakStopN || 4;
    if (document.activeElement !== tokenEl) tokenEl.value = saved.telegramToken || '';
    if (document.activeElement !== chatEl) chatEl.value = saved.telegramChat || '';
    paintSwitch('streak-on', !!saved.streakStopOn);
    document.getElementById('tg-goal').classList.toggle('on', saved.telegramGoal !== false);
    document.getElementById('tg-miss').classList.toggle('on', saved.telegramMiss !== false);
    document.getElementById('tg-alert').classList.toggle('on', saved.telegramEmergency !== false);
    showRoll(saved);
}

function showBook(saved) {
    const now = document.getElementById('book-now');
    const list = document.getElementById('book-list');
    const books = Array.isArray(saved.books) ? saved.books : [];
    const open = [...books].reverse().find((row) => row && row.open);
    if (!open) now.textContent = '시작 금액을 적고 시작을 누르면 여기에 쌓입니다.';
    else {
        const end = Math.floor(Number(open.start) || 0) + Math.floor(Number(open.profit) || 0);
        now.textContent = `${dayLabel(open.date)} ${won(open.start)}으로 시작해서 ${won(end)}이 되었습니다.`;
    }
    list.textContent = '';
    [...books].reverse().forEach((row) => {
        if (!row) return;
        const end = Math.floor(Number(row.start) || 0) + Math.floor(Number(row.profit) || 0);
        const item = document.createElement('p');
        item.className = 'day';
        item.textContent = `${dayLabel(row.date)} ${won(row.start)}으로 시작, ${won(end)}으로 끝. 수익 ${won(row.profit)}`;
        list.appendChild(item);
    });
}

function showMemos(saved) {
    const box = document.getElementById('memos');
    const memos = Array.isArray(saved.memos) ? saved.memos : [];
    box.textContent = '';
    if (!memos.length) {
        box.textContent = '새 쪽지 없음';
        return;
    }
    memos.forEach((item) => {
        const line = document.createElement('p');
        line.className = 'memo';
        const when = item.at ? `\n${item.at}` : '';
        line.textContent = `${item.title || '쪽지'}${when}\n${item.body || ''}`;
        box.appendChild(line);
    });
}

function paint(saved) {
    fillOptions(saved.labels, saved.pickKey);
    showPick(saved);
    showSettings(saved);
    showBook(saved);
    showMemos(saved);
}

document.querySelectorAll('.tabs button').forEach((button) => {
    button.addEventListener('click', () => {
        const name = button.getAttribute('data-tab');
        document.querySelectorAll('.tabs button').forEach((item) => item.classList.toggle('on', item === button));
        document.querySelectorAll('[data-pane]').forEach((pane) => {
            pane.hidden = pane.getAttribute('data-pane') !== name;
        });
        if (name === 'watch') {
            const frame = document.getElementById('watch-frame');
            if (!frame.src) frame.src = 'https://web-production-e9925121.up.railway.app/m';
        }
    });
});

pickEl.addEventListener('change', () => {
    chrome.storage.local.set({ pickKey: pickEl.value });
});

runEl.addEventListener('click', () => {
    chrome.storage.local.get({ running: false, paused: false, books: [] }, (saved) => {
        if (saved.running) {
            chrome.storage.local.set({ running: false, paused: true, betState: '일시정지', bettingNow: false });
            return;
        }
        if (saved.paused) {
            chrome.storage.local.set({ running: true, paused: false, betState: '이어하기', bettingNow: false });
            return;
        }
        const start = whole(bookStartEl.value, 0);
        const books = Array.isArray(saved.books) ? saved.books : [];
        books.forEach((row) => { if (row && row.open) row.open = false; });
        books.push({ date: todayKey(), start, profit: 0, wagered: 0, open: true });
        chrome.storage.local.set({
            running: true,
            martinStep: 0,
            sessionProfit: 0,
            sessionWagered: 0,
            betLock: 0,
            bettingNow: false,
            betState: '시작',
            paused: false,
            bookStart: start,
            books,
        });
    });
});

document.getElementById('reset').addEventListener('click', () => {
    chrome.storage.local.get({ books: [] }, (saved) => {
        const books = Array.isArray(saved.books) ? saved.books : [];
        books.forEach((row) => { if (row && row.open) row.open = false; });
        chrome.storage.local.set({
            running: false,
            paused: false,
            martinStep: 0,
            sessionProfit: 0,
            sessionWagered: 0,
            betLock: 0,
            bettingNow: false,
            betState: '초기화',
            books,
        });
    });
});

document.querySelectorAll('[data-mode]').forEach((button) => {
    button.addEventListener('click', () => {
        chrome.storage.local.set({ betMode: button.getAttribute('data-mode') });
    });
});

amountEl.addEventListener('change', () => {
    const n = whole(amountEl.value, 10000);
    chrome.storage.local.set({ betAmount: n < 5000 ? 5000 : n });
});
stopWinEl.addEventListener('change', () => chrome.storage.local.set({ stopWin: whole(stopWinEl.value, 0) }));
stopLoseEl.addEventListener('change', () => chrome.storage.local.set({ stopLose: whole(stopLoseEl.value, 0) }));
bookStartEl.addEventListener('change', () => chrome.storage.local.set({ bookStart: whole(bookStartEl.value, 0) }));
streakEl.addEventListener('change', () => {
    const n = whole(streakEl.value, 4);
    chrome.storage.local.set({ streakStopN: n < 1 ? 1 : n });
});
function paintSwitch(id, on) {
    const box = document.getElementById(id);
    box.querySelector('[data-on="0"]').classList.toggle('on', !on);
    box.querySelector('[data-on="1"]').classList.toggle('on', on);
}
document.getElementById('streak-on').addEventListener('click', (event) => {
    const button = event.target.closest('[data-on]');
    if (!button) return;
    chrome.storage.local.set({ streakStopOn: button.getAttribute('data-on') === '1' });
});
tokenEl.addEventListener('change', () => chrome.storage.local.set({ telegramToken: tokenEl.value.trim() }));
chatEl.addEventListener('change', () => chrome.storage.local.set({ telegramChat: chatEl.value.trim() }));

function toggleFlag(id, key) {
    document.getElementById(id).addEventListener('click', () => {
        chrome.storage.local.get({ [key]: true }, (saved) => {
            chrome.storage.local.set({ [key]: saved[key] === false });
        });
    });
}
toggleFlag('tg-goal', 'telegramGoal');
toggleFlag('tg-miss', 'telegramMiss');
toggleFlag('tg-alert', 'telegramEmergency');

chrome.storage.local.get(DEFAULTS, paint);
chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local') chrome.storage.local.get(DEFAULTS, paint);
});
