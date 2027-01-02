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
    hiloLive: false,   // [2026-12-29] HL 스위치 표시
    hlState: '',
    hiloBoth: false,   // HL 데스크 연결됨 (신호 받는 중)
    hiloPick: null,    // HL 신호 {color HI/LO, rate, amount, prev, why, desk}
    hiloDesk: '',
    hiloWinStop: false,
    hlProfit: 0,       // HL 만의 수익 (색 sessionProfit 과 분리) — 확장 집계
    hlPl: null,        // 연결 후 HL 수익 — 서버 기록 (있으면 이걸 보여줌)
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
    betLog: [],
    streakStopOn: false,
    streakStopN: 4,
    winKeepOn: false,
    stopTimerOn: false,
    stopTimerMin: 60,
    sessionStartedAt: 0,
    sessionPausedAt: 0,
    stopAfterWin: false,
    tableMoney: null,
    lastBet: null,
    martinCustom: false,
    martinPlan: [],
    martinBooks: [],
    martinBookId: '',
    telegramToken: '',
    telegramChat: '',
    telegramGoal: true,
    telegramMiss: true,
    telegramEmergency: true,
    siteHosts: ['bt-7979.com', 'bt-7777.com'],
};

const DEFAULT_SITE_HOSTS = ['bt-7979.com', 'bt-7777.com'];

function normalizeHost(raw) {
    let text = String(raw || '').trim().toLowerCase();
    if (!text) return '';
    text = text.replace(/^https?:\/\//, '');
    text = text.split('/')[0].split('?')[0].split('#')[0];
    text = text.replace(/:\d+$/, '');
    if (text.startsWith('www.')) text = text.slice(4);
    if (!/^[a-z0-9.-]+\.[a-z0-9.-]+$/.test(text) || text.includes('..')) return '';
    return text;
}

function cleanHosts(list) {
    const hosts = [];
    (Array.isArray(list) ? list : []).forEach((item) => {
        const host = normalizeHost(item);
        if (host && !hosts.includes(host)) hosts.push(host);
    });
    DEFAULT_SITE_HOSTS.forEach((host) => {
        if (!hosts.includes(host)) hosts.push(host);
    });
    return hosts;
}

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
const stopMinEl = document.getElementById('stop-min');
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

function nextAmount(saved, step) {
    const base = Math.floor(Number(saved.betAmount));
    if (!Number.isSafeInteger(base) || base < 5000) return null;
    if (saved.betMode !== 'martin') return base;
    const n = Math.floor(Number(step === undefined ? saved.martinStep : step) || 0);
    if (n < 0 || n > 20) return null;
    if (saved.martinCustom) {
        const list = Array.isArray(saved.martinPlan) ? saved.martinPlan : [];
        if (n >= list.length) return null;
        const raw = Math.floor(Number(list[n]));
        if (!Number.isSafeInteger(raw) || raw < 5000) return null;
        return raw;
    }
    const amount = base * (2 ** n);
    return Number.isSafeInteger(amount) ? amount : null;
}

function clockText(started, pausedAt) {
    const t = Math.floor(Number(started) || 0);
    if (!t) return '시작 전';
    const held = Math.floor(Number(pausedAt) || 0);
    const end = held > t ? held : Date.now();
    const sec = Math.max(0, Math.floor((end - t) / 1000));
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    if (h) return `${h}시간 ${m}분 ${s}초`;
    return `${m}분 ${s}초`;
}

function betPair(saved) {
    const open = saved.lastBet && saved.lastBet.settled === false ? saved.lastBet : null;
    const step = Math.floor(Number(saved.martinStep) || 0);
    const money = (n) => (n === null ? '확인' : won(n));
    if (open) {
        const now = `${won(open.amount)} ${open.color === 'RED' ? '빨강' : open.color === 'BLACK' ? '검정' : open.color}`;
        const next = saved.betMode !== 'martin'
            ? money(nextAmount(saved, 0))
            : `이기면 ${money(nextAmount(saved, 0))} · 지면 ${money(nextAmount(saved, step + 1))}`;
        return { now, next };
    }
    const coming = nextAmount(saved, step);
    return { now: '없음', next: coming === null ? '금액 확인' : won(coming) };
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

// [2026-12-29 사용자] HL 카드: 색과 완전 분리 — 신호·OX·HL 수익·버튼
function showHL(saved) {
    const card = document.getElementById('hl-card');
    if (!card) return;
    const linked = !!saved.hiloBoth;
    const on = !!saved.hiloLive;
    card.classList.toggle('linked', linked);
    card.classList.toggle('on', on);
    const pill = document.getElementById('hl-live');
    pill.textContent = !linked ? '연결 안 됨' : on ? (saved.hiloWinStop ? '회수 끝나면 정지' : '켜짐') : '정지';
    pill.classList.toggle('on', on);
    pill.classList.toggle('blink', on);
    document.getElementById('hl-desk').textContent = saved.hiloDesk ? saved.hiloDesk : '';
    const p = saved.hiloPick || {};
    const sig = document.getElementById('hl-sig');
    const C = (w) => `${Math.round((Number(w) || 0) / 100) / 100}C`;
    if (linked && (p.color === 'HI' || p.color === 'LO')) {
        sig.innerHTML = `<span class="hl-ico ${p.color === 'HI' ? 'hi' : 'lo'}">${p.color === 'HI' ? '▲' : '▼'}<small>${p.color}</small></span><span class="hl-sig-text">직전 <b>${esc(String(p.prev || '?'))}</b> · 배당 <b>${p.rate || '-'}</b> · <b class="gold">${C(p.amount)}</b> (${won(p.amount || 0)})</span>`;
    } else {
        sig.innerHTML = `<span class="hl-ico rest">⏸<small>쉼</small></span><span class="hl-sig-text dim">${esc(String(linked ? (p.why || '신호 없음') : '실전 카드에서 연결하면 신호가 와요'))}</span>`;
    }
    const ox = document.getElementById('hl-ox');
    ox.textContent = '';
    (Array.isArray(saved.betLog) ? saved.betLog : []).filter((r) => r && r.hilo).slice(-24).reverse().forEach((r) => {
        const cell = document.createElement('span');
        const win = r.delta !== null && r.delta !== undefined ? Number(r.delta) > 0 : null;
        cell.className = r.result === '?' ? 'ox b' : win === null ? 'ox w' : win ? 'ox o' : 'ox x';
        cell.textContent = r.result === '?' ? '?' : win === null ? '·' : win ? 'O' : 'X';
        cell.title = `#${String(r.gameID || '').slice(-3)} ${r.color} ${r.rate ? r.rate + '배 ' : ''}${won(r.amount || 0)}${r.result ? ' → ' + r.result : ''}${win === null ? '' : ' ' + (Number(r.delta) >= 0 ? '+' : '') + won(Number(r.delta))}`;
        ox.appendChild(cell);
    });
    const hp = Math.floor(Number(saved.hlPl != null ? saved.hlPl : saved.hlProfit) || 0);
    const hpEl = document.getElementById('hl-profit');
    hpEl.textContent = `${hp >= 0 ? '+' : ''}${won(hp)}`;
    hpEl.className = hp > 0 ? 'up' : hp < 0 ? 'dn' : '';
    document.getElementById('hl-state').textContent = saved.hlState || '-';
    const hlBtn = document.getElementById('hl-run');   // [사용자 2026-12-29] 확장에서도 HL 만 따로 켜고 끄기 (서버 실전 카드 스위치와 같은 것)
    if (hlBtn && !hlBtn.disabled) { hlBtn.textContent = on ? '⏹ HL 정지' : '▶ HL 켜기'; hlBtn.classList.toggle('on', on); hlBtn.hidden = !linked; }
    const ws = document.getElementById('hl-win-stop');
    if (ws && !ws.disabled) { ws.hidden = !linked || !on; ws.classList.toggle('on', !!saved.hiloWinStop); ws.textContent = saved.hiloWinStop ? '✓ 회수 끝나면 정지' : '회수 끝나면 정지'; }
    const note = document.getElementById('hl-note');
    if (note) note.hidden = linked;
}

function showPick(saved) {
    const pick = saved.lastPick || {};
    const color = pick.color === 'RED' ? 'red' : pick.color === 'BLACK' ? 'black' : 'rest';   // HI/LO 는 색 버튼엔 안 켜짐(아래 글자로 표시)
    document.querySelectorAll('#colors button').forEach((button) => {
        const on = button.getAttribute('data-color') === color;
        button.classList.toggle('on', on);
    });
    const live = document.getElementById('live');
    const winOn = !!(saved.running && saved.stopAfterWin);
    const word = winOn ? '맞으면 멈춤 진행 중' : saved.running ? '배팅중' : saved.paused ? '일시정지' : '대기중';
    live.textContent = word;   // [2026-12-29] HL 은 아래 HL 카드가 따로 보여줌
    showHL(saved);
    live.classList.toggle('on', !!saved.running);
    live.classList.toggle('blink', !!saved.running);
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
    const start = Math.floor(Number(saved.bookStart) || 0);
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
        line.textContent = '충전금액을 적으면 롤링이 나옵니다.';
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
    const martinRun = !!(saved.running && saved.betMode === 'martin');
    runEl.textContent = saved.running ? (martinRun ? '지금 멈춤' : '일시정지') : saved.paused ? '이어하기' : '시작';
    runEl.classList.toggle('on', !!saved.running);
    const winStopEl = document.getElementById('win-stop');
    const winOn = !!(saved.running && saved.stopAfterWin);
    if (winStopEl) {
        winStopEl.hidden = !martinRun;
        winStopEl.classList.toggle('on', winOn);
        winStopEl.textContent = winOn ? '맞으면 멈춤 중' : '맞으면 멈춤';
    }
    const winNote = document.getElementById('win-stop-note');
    if (winNote) winNote.hidden = !winOn;
    const pair = betPair(saved);
    document.getElementById('now-amount').textContent = pair.now;
    document.getElementById('next-amount').textContent = pair.next;
    document.getElementById('elapsed').textContent = clockText(saved.sessionStartedAt, saved.sessionPausedAt);
    const moneyEl = document.getElementById('table-money');
    moneyEl.textContent = saved.tableMoney === null || saved.tableMoney === undefined ? '읽는 중' : won(saved.tableMoney);
    const profit = Math.floor(Number(saved.sessionProfit) || 0);
    document.getElementById('bet-state').textContent = saved.betState || '대기';
    const cp = document.getElementById('color-profit');
    if (cp) { cp.textContent = `${profit >= 0 ? '+' : ''}${won(profit)}`; cp.className = profit > 0 ? 'up' : profit < 0 ? 'dn' : ''; }
    if (document.activeElement !== amountEl) amountEl.value = saved.betAmount || 10000;
    if (document.activeElement !== stopWinEl) stopWinEl.value = saved.stopWin || 0;
    if (document.activeElement !== stopLoseEl) stopLoseEl.value = saved.stopLose || 0;
    if (document.activeElement !== bookStartEl) bookStartEl.value = saved.bookStart || 0;
    if (document.activeElement !== streakEl) streakEl.value = saved.streakStopN || 4;
    if (stopMinEl && document.activeElement !== stopMinEl) stopMinEl.value = saved.stopTimerMin || 60;
    paintSwitch('stop-timer', !!saved.stopTimerOn);
    if (document.activeElement !== tokenEl) tokenEl.value = saved.telegramToken || '';
    if (document.activeElement !== chatEl) chatEl.value = saved.telegramChat || '';
    paintSwitch('streak-on', !!saved.streakStopOn);
    paintSwitch('win-keep', !!saved.winKeepOn);
    document.getElementById('tg-goal').classList.toggle('on', saved.telegramGoal !== false);
    document.getElementById('tg-miss').classList.toggle('on', saved.telegramMiss !== false);
    document.getElementById('tg-alert').classList.toggle('on', saved.telegramEmergency !== false);
    showRoll(saved);
}

function showBook(saved) {
    if (typeof renderBook === 'function') renderBook(saved);
}

function showToday(saved) {
    const el = document.getElementById('watch-today');
    if (!el) return;
    const books = Array.isArray(saved.books) ? saved.books : [];
    const today = todayKey();
    const rows = books.filter((row) => row && row.date === today);
    if (!rows.length) {
        el.textContent = '오늘 손익이 없습니다.';
        return;
    }
    const start = rows[0].start;
    const profit = rows.reduce((sum, row) => sum + Math.floor(Number(row.profit) || 0), 0);
    el.textContent = start === null || start === undefined
        ? `오늘은 시작할 때 보유를 못 읽었습니다. 손익 ${won(profit)}입니다.`
        : `오늘은 시작할 때 ${won(start)}에서 손익 ${won(profit)}입니다.`;
}

function showSites(saved) {
    const box = document.getElementById('site-hosts');
    if (!box) return;
    const hosts = cleanHosts(saved.siteHosts);
    box.textContent = '';
    hosts.forEach((host) => {
        const row = document.createElement('div');
        row.className = 'site-host';
        const name = document.createElement('span');
        name.textContent = host;
        row.appendChild(name);
        if (!DEFAULT_SITE_HOSTS.includes(host)) {
            const drop = document.createElement('button');
            drop.type = 'button';
            drop.textContent = '삭제';
            drop.addEventListener('click', () => {
                chrome.storage.local.set({ siteHosts: hosts.filter((item) => item !== host) });
                chrome.runtime.sendMessage({ type: 'apply-sites' }).catch(() => {});
            });
            row.appendChild(drop);
        }
        box.appendChild(row);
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
    showToday(saved);
    showMemos(saved);
    showSites(saved);
    if (typeof renderMartin === 'function') renderMartin(saved);
    if (typeof renderLiveLog === 'function') renderLiveLog(saved);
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

// [사용자 요청 2026-12-28] 대기 표시 + 여기서 이어받기 + 컴퓨터 이름
function paintStandby(saved) {
    const note = document.getElementById('standby-note');
    const text = document.getElementById('standby-text');
    const name = document.getElementById('computer-name');
    if (name) name.textContent = saved.computerName || '-';
    if (!note) return;
    note.hidden = !saved.standby;
    if (text) text.textContent = `${saved.activeName || '다른 컴퓨터'}에서 채굴 중 — 여기서는 걸지 않아요`;
    runEl.disabled = !!saved.standby;
}
document.getElementById('takeover').addEventListener('click', () => {
    if (!confirm('이 컴퓨터가 이어받을까요? 다른 컴퓨터는 자동으로 대기가 되고, 부스트 단계·이번 판은 그대로 이어집니다.')) return;
    chrome.runtime.sendMessage({ type: 'takeover' }).catch(() => {});
});
document.getElementById('computer-rename').addEventListener('click', () => {
    chrome.storage.local.get({ computerName: '' }, (saved) => {
        const name = prompt('이 컴퓨터 이름 (예: 사무실, 집)', saved.computerName || '');
        if (name === null) return;
        chrome.runtime.sendMessage({ type: 'computer-name', name }).catch(() => {});
    });
});
chrome.storage.local.get({ standby: false, activeName: '', computerName: '' }, paintStandby);
chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local' && (changes.standby || changes.activeName || changes.computerName)) {
        chrome.storage.local.get({ standby: false, activeName: '', computerName: '' }, paintStandby);
    }
});

runEl.addEventListener('click', () => {
    chrome.storage.local.get({ running: false, paused: false, books: [], sessionStartedAt: 0, sessionPausedAt: 0 }, (saved) => {
        const started = Math.floor(Number(saved.sessionStartedAt) || 0);
        const held = Math.floor(Number(saved.sessionPausedAt) || 0);
        if (saved.running) {
            chrome.storage.local.set({
                running: false,
                paused: true,
                betState: '일시정지',
                bettingNow: false,
                sessionPausedAt: held || (started ? Date.now() : 0),
                stopAfterWin: false,
            });
            return;
        }
        if (saved.paused) {
            const now = Date.now();
            const elapsed = started && held > started ? held - started : 0;
            chrome.storage.local.set({
                running: true,
                paused: false,
                betState: '이어하기',
                bettingNow: false,
                sessionStartedAt: started ? now - elapsed : 0,
                sessionPausedAt: 0,
            });
            return;
        }
        chrome.runtime.sendMessage({ type: 'session-begin' });
    });
});

document.getElementById('win-stop').addEventListener('click', () => {
    chrome.storage.local.get({ stopAfterWin: false, running: false, betMode: 'fixed' }, (saved) => {
        if (!saved.running || saved.betMode !== 'martin') return;
        const next = !saved.stopAfterWin;
        chrome.storage.local.set({
            stopAfterWin: next,
            betState: next ? '맞으면 멈춤 진행 중' : '진행',
        });
    });
});

document.getElementById('reset').addEventListener('click', () => {
    if (!window.confirm('이번 판을 손익에 저장하고 초기화할까요?')) return;
    chrome.runtime.sendMessage({ type: 'session-reset', saveBook: true });
});

document.getElementById('stake-reset').addEventListener('click', () => {
    chrome.storage.local.set({ martinStep: 0, betState: '마틴을 처음으로' });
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
document.getElementById('win-keep').addEventListener('click', (event) => {
    const button = event.target.closest('[data-on]');
    if (!button) return;
    chrome.storage.local.set({ winKeepOn: button.getAttribute('data-on') === '1' });
});
document.getElementById('stop-timer').addEventListener('click', (event) => {
    const button = event.target.closest('[data-on]');
    if (!button) return;
    chrome.storage.local.set({ stopTimerOn: button.getAttribute('data-on') === '1' });
});
stopMinEl.addEventListener('change', () => {
    const n = whole(stopMinEl.value, 60);
    chrome.storage.local.set({ stopTimerMin: n < 1 ? 1 : n });
});
setInterval(() => {
    chrome.storage.local.get({ sessionStartedAt: 0, sessionPausedAt: 0 }, (saved) => {
        const el = document.getElementById('elapsed');
        if (el) el.textContent = clockText(saved.sessionStartedAt, saved.sessionPausedAt);
    });
}, 1000);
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

const siteHostEl = document.getElementById('site-host');
const siteHelpEl = document.getElementById('site-help');
document.getElementById('site-add').addEventListener('click', async () => {
    const host = normalizeHost(siteHostEl && siteHostEl.value);
    if (!host) {
        if (siteHelpEl) siteHelpEl.textContent = '주소를 다시 확인해 주세요. 예: bt-7777.com';
        return;
    }
    try {
        const origins = [`https://${host}/*`, `https://*.${host}/*`];
        const granted = await chrome.permissions.request({ origins });
        if (!granted) {
            if (siteHelpEl) siteHelpEl.textContent = '이 주소 사용을 허용해야 배팅할 수 있습니다.';
            return;
        }
        const saved = await chrome.storage.local.get({ siteHosts: DEFAULT_SITE_HOSTS });
        const hosts = cleanHosts(saved.siteHosts);
        if (!hosts.includes(host)) hosts.push(host);
        await chrome.storage.local.set({ siteHosts: hosts });
        await chrome.runtime.sendMessage({ type: 'apply-sites' }).catch(() => {});
        if (siteHostEl) siteHostEl.value = '';
        if (siteHelpEl) siteHelpEl.textContent = `${host} 에서도 배팅과 쪽지 확인이 됩니다.`;
    } catch (e) {
        if (siteHelpEl) siteHelpEl.textContent = '주소를 추가하지 못했습니다. 메뉴를 다시 연 뒤 시도해 주세요.';
    }
});
if (siteHostEl) {
    siteHostEl.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') document.getElementById('site-add').click();
    });
}

document.getElementById('hl-run')?.addEventListener('click', async () => {
    // [사용자 2026-12-29] HL 스위치: 색 '시작/정지'와 별개. 서버(/api/practice/live/ctl)에 pause/resume → 신호가 바뀌어 봇이 따라감
    const b = document.getElementById('hl-run'); const saved = await chrome.storage.local.get({ hiloLive: false, origin: 'https://web-production-e9925121.up.railway.app' });
    const action = saved.hiloLive ? 'pause' : 'resume';
    await hlCtl(b, action, (j) => (j.paused ? '⏹ 정지됨 ✓' : '▶ 켜짐 ✓'));
});
document.getElementById('hl-win-stop')?.addEventListener('click', async () => {
    const b = document.getElementById('hl-win-stop'); const saved = await chrome.storage.local.get({ hiloWinStop: false });
    await hlCtl(b, saved.hiloWinStop ? 'winStop_off' : 'winStop_on', (j) => (j.stop_after_win ? '✓ 켜짐' : '꺼짐 ✓'));
});
async function hlCtl(b, action, done) {
    // HL 전용 (/api/practice/live/ctl) — 색 봇(시작/정지)과는 무관
    const saved = await chrome.storage.local.get({ origin: 'https://web-production-e9925121.up.railway.app' });
    const was = b.textContent; b.disabled = true; b.classList.add('busy'); b.textContent = '전달 중…';
    try {
        const r = await fetch(`${String(saved.origin).replace(/\/+$/, '')}/api/practice/live/ctl`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ action }) });
        const j = await r.json(); b.textContent = j.ok ? done(j) : '실패';
    } catch (e) { b.textContent = '서버 연결 실패'; }
    setTimeout(() => { b.disabled = false; b.classList.remove('busy'); b.textContent = was; chrome.storage.local.get(DEFAULTS, paint); }, 1500);
}
chrome.storage.local.get(DEFAULTS, paint);
chrome.storage.onChanged.addListener((changes, area) => {
    if (area === 'local') chrome.storage.local.get(DEFAULTS, paint);
});
