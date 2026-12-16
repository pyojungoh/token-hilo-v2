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
    connected: false,
    error: '',
    running: false,
    betMode: 'fixed',
    betAmount: 10000,
    stopWin: 0,
    stopLose: 0,
    martinStep: 0,
    sessionProfit: 0,
    betState: '',
    memos: [],
};

const pickEl = document.getElementById('pick');
const statusEl = document.getElementById('status');
const colorEl = document.getElementById('color');
const metaEl = document.getElementById('meta');
const runEl = document.getElementById('run');
const helpEl = document.getElementById('mode-help');
const amountEl = document.getElementById('amount');
const stopWinEl = document.getElementById('stop-win');
const stopLoseEl = document.getElementById('stop-lose');

function esc(text) {
    return String(text).replace(/[&<>"]/g, (ch) => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;',
    }[ch]));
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
    if (pick.color === 'RED') {
        colorEl.textContent = '빨강';
        colorEl.className = 'color red';
    } else if (pick.color === 'BLACK') {
        colorEl.textContent = '검정';
        colorEl.className = 'color black';
    } else {
        colorEl.textContent = '쉼';
        colorEl.className = 'color none';
    }
    const round = pick.gameID ? `${pick.gameID}회차` : '회차 없음';
    metaEl.textContent = pick.label ? `${pick.label} · ${round}` : round;
    if (saved.connected) {
        statusEl.textContent = '연결됨';
        statusEl.className = 'ok';
    } else {
        statusEl.textContent = saved.error || '연결 끊김';
        statusEl.className = 'bad';
    }
}

function showSettings(saved) {
    const mode = saved.betMode === 'martin' ? 'martin' : 'fixed';
    document.querySelectorAll('[data-mode]').forEach((button) => {
        button.classList.toggle('on', button.getAttribute('data-mode') === mode);
    });
    helpEl.textContent = mode === 'martin'
        ? '지면 금액을 두 배로 올립니다. 이기면 처음 금액으로 돌아옵니다.'
        : '매번 같은 금액을 씁니다.';
    runEl.textContent = saved.running ? '멈춤' : '시작';
    runEl.classList.toggle('on', !!saved.running);
    const coming = nextAmount(saved);
    const state = document.getElementById('bet-state');
    const money = coming === null ? '금액 확인' : `${coming.toLocaleString('ko-KR')}원`;
    const profit = Math.floor(Number(saved.sessionProfit) || 0);
    state.textContent = `${saved.betState || '대기'} · 이번 ${money} · 수익 ${profit.toLocaleString('ko-KR')}원`;
    if (document.activeElement !== amountEl) amountEl.value = saved.betAmount || 10000;
    if (document.activeElement !== stopWinEl) stopWinEl.value = saved.stopWin || 0;
    if (document.activeElement !== stopLoseEl) stopLoseEl.value = saved.stopLose || 0;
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

pickEl.addEventListener('change', () => {
    chrome.storage.local.set({ pickKey: pickEl.value });
});

runEl.addEventListener('click', () => {
    chrome.storage.local.get({ running: false }, (saved) => {
        if (saved.running) {
            chrome.storage.local.set({ running: false, betState: '정지' });
            return;
        }
        chrome.storage.local.set({
            running: true,
            martinStep: 0,
            sessionProfit: 0,
            betLock: 0,
            betState: '시작',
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

stopWinEl.addEventListener('change', () => {
    chrome.storage.local.set({ stopWin: whole(stopWinEl.value, 0) });
});

stopLoseEl.addEventListener('change', () => {
    chrome.storage.local.set({ stopLose: whole(stopLoseEl.value, 0) });
});

function showMemos(saved) {
    const box = document.getElementById('memos');
    const list = Array.isArray(saved.memos) ? saved.memos : [];
    box.textContent = '';
    if (!list.length) {
        box.textContent = '새 쪽지 없음';
        return;
    }
    list.forEach((item) => {
        const line = document.createElement('p');
        line.className = 'memo';
        const title = item.title || '쪽지';
        const when = item.at ? `\n${item.at}` : '';
        line.textContent = `${title}${when}\n${item.body || ''}`;
        box.appendChild(line);
    });
}

function paint(saved) {
    fillOptions(saved.labels, saved.pickKey);
    showPick(saved);
    showSettings(saved);
    showMemos(saved);
}

chrome.storage.local.get(DEFAULTS, paint);
chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local') chrome.storage.local.get(DEFAULTS, paint);
});
