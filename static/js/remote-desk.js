import { moneyInput } from './money-input.js';
import { askReset, renderDeskBook } from './desk-book.js';
import { loadFullLog } from './desk-log.js';
import { subscribe } from './store.js';

const PICKS = [
    ['daily_mix', '오늘 5조합 종합'],
    ['daily1', '오늘1'],
    ['daily2', '오늘2'],
    ['daily3', '오늘3'],
    ['daily4', '오늘4'],
    ['daily5', '오늘5'],
    ['pred', '예측픽'],
    ['leader_streak', '1순위 (연승)'],
    ['leader_rate', '1순위 (승률)'],
    ['cold', '꼴찌 픽 (15회≤39%)'],
    ['cold_all', '꼴찌 픽 (전체)'],
    ['merge6', '6종 종합'],
];

let desk = null;
let socket = null;
let betRows = [];

function won(n) {
    return `${Math.floor(Number(n) || 0).toLocaleString('ko-KR')}원`;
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

function nextAmount(state) {
    const base = Math.floor(Number(state.betAmount));
    if (!Number.isSafeInteger(base) || base < 5000) return null;
    if (state.betMode !== 'martin') return base;
    const step = Math.floor(Number(state.martinStep) || 0);
    const amount = base * (2 ** step);
    return Number.isSafeInteger(amount) ? amount : null;
}

function readNumbers(box) {
    if (!box) return null;
    const inputs = [...box.querySelectorAll('input')];
    if (!inputs.length) return null;
    return inputs.map((input) => {
        const n = Math.floor(Number(input.value));
        return Number.isFinite(n) && n >= 5000 ? n : 0;
    });
}

function copyBooks(list) {
    return (Array.isArray(list) ? list : []).map((book) => ({
        id: book.id,
        name: book.name,
        plan: Array.isArray(book.plan) ? book.plan.slice(0, 10) : [],
    }));
}

function martinFields() {
    const typed = readNumbers(document.getElementById('desk-martin-plan'));
    const state = desk || {};
    const plan = typed || (Array.isArray(state.martinPlan) ? state.martinPlan.slice(0, 10) : []);
    const books = copyBooks(state.martinBooks);
    const plain = document.querySelector('#desk-martin-books [data-plain].on');
    const picked = document.querySelector('#desk-martin-books [data-book].on');
    let custom = !!state.martinCustom;
    let bookId = String(state.martinBookId || '');
    if (plain) {
        custom = false;
        bookId = '';
    } else if (picked) {
        custom = true;
        bookId = picked.getAttribute('data-book') || '';
    }
    if (custom && bookId) {
        const book = books.find((item) => item.id === bookId);
        if (book) book.plan = plan.slice();
    }
    return { martinCustom: custom, martinBookId: bookId, martinPlan: plan, martinBooks: books };
}

function fields() {
    const amount = Math.floor(Number(document.getElementById('desk-amount').value));
    const streak = Math.floor(Number(document.getElementById('desk-streak').value));
    const mins = Math.floor(Number(document.getElementById('desk-min').value));
    const timer = document.getElementById('desk-timer');
    return {
        pickKey: document.getElementById('desk-pick').value,
        bookStart: Math.max(0, Math.floor(Number(document.getElementById('desk-start').value) || 0)),
        betMode: document.querySelector('[data-desk-mode].on')?.getAttribute('data-desk-mode') || 'fixed',
        betAmount: Number.isFinite(amount) && amount >= 5000 ? amount : 10000,
        stopWin: Math.max(0, Math.floor(Number(document.getElementById('desk-win').value) || 0)),
        stopLose: Math.max(0, Math.floor(Number(document.getElementById('desk-lose').value) || 0)),
        streakStopN: Number.isFinite(streak) && streak >= 1 ? streak : 4,
        streakStopOn: document.getElementById('desk-streak-on').querySelector('[data-on="1"]').classList.contains('on'),
        stopTimerMin: Number.isFinite(mins) && mins >= 1 ? mins : 60,
        stopTimerOn: !!(timer && timer.querySelector('[data-on="1"]').classList.contains('on')),
        ...martinFields(),
        ...keptRemote(),
    };
}

function copySessions(list) {
    return (Array.isArray(list) ? list : []).map((row) => {
        const start = row.start === null || row.start === undefined || row.start === ''
            ? null
            : Math.max(0, Math.floor(Number(row.start) || 0));
        const profit = Math.floor(Number(row.profit) || 0);
        const endRaw = Math.floor(Number(row.end));
        return {
            date: String(row.date || '').slice(0, 10),
            start,
            profit,
            wagered: Math.max(0, Math.floor(Number(row.wagered) || 0)),
            end: Number.isFinite(endRaw) ? endRaw : start + profit,
            elapsed: Math.max(0, Math.floor(Number(row.elapsed) || 0)),
            hit50: Math.max(0, Math.floor(Number(row.hit50) || 0)),
            hit100: Math.max(0, Math.floor(Number(row.hit100) || 0)),
            open: !!row.open,
            // 언제 했는지(시작·끝 시각)와 판 기록은 그대로 둔다
            ...['startedAt', 'endedAt', 'bets', 'wins', 'losses', 'maxLose', 'cashout'].reduce((o, k) => {
                const v = Math.floor(Number(row[k]));
                if (Number.isFinite(v) && v > 0) o[k] = v;
                return o;
            }, {}),
        };
    }).filter((row) => /^\d{4}-\d{2}-\d{2}$/.test(row.date));
}

function keptRemote() {
    const out = {};
    if (desk && desk.sessionsSet) out.sessions = copySessions(desk.sessions);
    if (desk && desk.telegramSet) Object.assign(out, telegramPayload());
    return out;
}

function telegramPayload() {
    const tokenEl = document.getElementById('desk-tg-token');
    const chatEl = document.getElementById('desk-tg-chat');
    return {
        telegramToken: tokenEl ? tokenEl.value.trim() : '',
        telegramChat: chatEl ? chatEl.value.trim() : '',
        telegramGoal: !!(document.getElementById('desk-tg-goal') && document.getElementById('desk-tg-goal').classList.contains('on')),
        telegramMiss: !!(document.getElementById('desk-tg-miss') && document.getElementById('desk-tg-miss').classList.contains('on')),
        telegramEmergency: !!(document.getElementById('desk-tg-alert') && document.getElementById('desk-tg-alert').classList.contains('on')),
    };
}

function send(extra) {
    if (!socket) {
        const live = document.getElementById('desk-live');
        if (live) live.textContent = '연결을 기다리는 중';
        return;
    }
    let body = {};
    try { body = fields(); } catch (e) { body = {}; }
    socket.emit('desk_set', { ...body, ...extra });
}

// 현재 배팅 카드: 회차 · 색 · 걸린 금액. 결과가 나오면 잠깐(4초) WIN / FAIL 을 크게 보여 준다
let lastBet = null;   // 지금 걸려 있는 배팅 {gid, red, black, amt}
let flash = null;     // 결과 표시 {win, joker, gid, amt, until}
const FLASH_MS = 4000;
const FLASH_FRESH_MS = 90000;   // 배팅을 본 지 90초 안에 나온 결과만 보여 준다 (지난 결과가 다시 뜨지 않게)
const flashed = new Set();      // 이미 보여 준 회차
// 다른 화면·앱에 갔다 오면 그동안의 결과는 보여 주지 않는다
document.addEventListener('visibilitychange', () => {
    if (!document.hidden) { lastBet = null; flash = null; if (desk) paintNowCard(desk); }
});
// [사용자 규칙] 배팅이 돌아가는 중은 글자 대신 심장박동 그래프로만 보여 준다
const ECG = '<svg class="desk-ecg" viewBox="0 0 120 30" aria-label="RUNNING"><path d="M0 15 H34 L40 15 L44 6 L49 26 L54 2 L59 22 L63 15 H120"/></svg>';
function statusHtml(kind) {
    if (kind === 'run') return ECG;
    if (kind === 'win') return `${ECG}<span class="desk-st-ic">🎯</span>`;
    if (kind === 'pause') return '<span class="desk-st-ic">⏸</span>PAUSE';
    return 'READY';
}

function paintNowCard(state) {
    const card = document.getElementById('desk-now-card');
    if (!card) return;
    const nb = state && state.nowBet && state.nowBet !== '없음' ? String(state.nowBet) : '';
    // 결과 표시가 떠 있는 동안: 같은 회차 배팅(아직 컴퓨터가 정리 전)이면 결과를 먼저 보여 준다
    const flashing = flash && Date.now() < flash.until;
    if (nb && !(flashing && (!state.gameID || Number(state.gameID) === Number(flash.gid)))) {
        const red = /빨/.test(nb); const black = /검/.test(nb);
        const amt = (nb.match(/([\d,]+)\s*원/) || [])[1];
        const gid = state.gameID || null;
        if (!lastBet || lastBet.gid !== gid) lastBet = { gid, red, black, amt, seenAt: Date.now() };
        const g = gid ? String(gid).slice(-3) : '-';
        card.className = `desk-now-card ${red ? 'red' : black ? 'black' : ''}`;
        card.innerHTML = `<span class="dnc-round"><small>ROUND</small><b>${g}</b></span>`
            + `<span class="dnc-mid"><small>NOW PICK</small><span class="dnc-color">${red ? 'RED' : black ? 'BLACK' : '-'}</span></span>`
            + `<span class="dnc-amt"><small>STAKE</small><b>${amt ? won(String(amt).replace(/,/g, '')) : nb}</b></span>`;
        return;
    }
    if (flashing) {
        const g = flash.gid ? String(flash.gid).slice(-3) : '-';
        card.className = `desk-now-card flash ${flash.win ? 'win' : 'fail'}`;
        card.innerHTML = `<span class="dnc-round"><small>ROUND</small><b>${g}</b></span>`
            + `<span class="dnc-result">${flash.win ? 'WIN' : 'FAIL'}${flash.joker ? '<small>조커</small>' : ''}</span>`
            + `<span class="dnc-amt"><small>STAKE</small><b>${flash.amt ? won(String(flash.amt).replace(/,/g, '')) : '-'}</b></span>`;
        return;
    }
    card.className = 'desk-now-card none';
    card.textContent = 'MINING STANDBY';
}

// 배팅 기록에 결과가 들어오면: 방금 걸었던 회차의 맞음/틀림을 잠깐 표시
// 빠른 결과: 페이지가 받은 카드 결과(실시간)로 바로 WIN/FAIL — 배팅 기록을 기다리지 않음
function flashFromCards(results) {
    if (!lastBet || !lastBet.gid || flashed.has(lastBet.gid) || document.hidden) return;
    if (Date.now() - lastBet.seenAt > FLASH_FRESH_MS) return;
    const card = (results || []).find((c) => Number(c.gameID) === Number(lastBet.gid));
    if (!card || !(card.joker || card.color === 'RED' || card.color === 'BLACK')) return;
    const color = lastBet.red ? 'RED' : lastBet.black ? 'BLACK' : null;
    if (!color) return;
    flashed.add(lastBet.gid);
    flash = { win: !card.joker && card.color === color, joker: !!card.joker, gid: lastBet.gid, amt: lastBet.amt, until: Date.now() + FLASH_MS };
    lastBet = null;
    paintNowCard(desk);
    setTimeout(() => paintNowCard(desk), FLASH_MS + 50);
}
let lastCardsRef = null;
subscribe((st) => {
    if (st.results && st.results !== lastCardsRef) {
        lastCardsRef = st.results;
        flashFromCards(st.results);
    }
});

function checkBetResult() {
    if (!lastBet || !lastBet.gid) return;
    if (document.hidden || flashed.has(lastBet.gid) || Date.now() - lastBet.seenAt > FLASH_FRESH_MS) {
        if (document.hidden || Date.now() - lastBet.seenAt > FLASH_FRESH_MS) lastBet = null;
        return;
    }
    const row = betRows.find((r) => Number(r.gameID) === Number(lastBet.gid) && r.result);
    if (!row) return;
    const color = row.color || (lastBet.red ? 'RED' : lastBet.black ? 'BLACK' : null);
    flashed.add(lastBet.gid);
    if (flashed.size > 200) flashed.clear();
    flash = { win: row.result === color, joker: row.result === 'JOKER', gid: lastBet.gid, amt: lastBet.amt, until: Date.now() + FLASH_MS };
    lastBet = null;
    paintNowCard(desk);
    setTimeout(() => paintNowCard(desk), FLASH_MS + 50);
}

function paint(state) {
    desk = state;
    const live = document.getElementById('desk-live');
    const ago = state.computerAt ? Date.now() / 1000 - state.computerAt : 999;
    const computer = ago < 20 ? '게임 컴퓨터 연결됨' : '게임 컴퓨터가 꺼져 있음';
    const winOn = !!(state.running && state.stopAfterWin);
    const doing = winOn ? '맞으면 멈춤 진행 중' : state.running ? '돌아가는 중' : state.paused ? '잠시 멈춤' : '멈춰 있음';
    live.textContent = `${computer} · ${doing} · ${state.betState || 'READY'} · 수익 ${won(state.sessionProfit)}`;
    const color = document.getElementById('desk-color');
    color.textContent = state.color === 'RED' ? 'RED' : state.color === 'BLACK' ? 'BLACK' : 'REST';
    color.className = state.color === 'RED' ? 'desk-color red' : state.color === 'BLACK' ? 'desk-color black' : 'desk-color';
    const bet = document.getElementById('desk-bet');
    if (bet) {
        // 상태 아이콘화: ▶ 배팅중(초록) · ⏸ 일시정지(빨강) · ⏹ 대기중(회색)
        const kind = winOn ? 'win' : state.running ? 'run' : state.paused ? 'pause' : 'idle';
        bet.innerHTML = statusHtml(kind);
        bet.className = `desk-st ${kind}`;
    }
    const elapsed = document.getElementById('desk-elapsed');
    if (elapsed) elapsed.textContent = clockText(state.sessionStartedAt, state.sessionPausedAt);
    const money = document.getElementById('desk-money');
    if (money) {
        money.textContent = state.tableMoney === null || state.tableMoney === undefined
            ? '읽는 중'
            : won(state.tableMoney);
    }
    const opened = document.getElementById('desk-open');
    if (opened) {
        const going = !!(state.running || state.paused || Math.floor(Number(state.sessionStartedAt) || 0));
        if (!going) opened.textContent = '시작 전';
        else if (state.sessionStart === null || state.sessionStart === undefined) opened.textContent = '보유를 못 읽음';
        else opened.textContent = won(state.sessionStart);
    }
    const now = document.getElementById('desk-now');
    if (now) {
        // 표 칸: 금액과 색을 나눠 색은 색깔 글씨로
        const nb = state.nowBet && state.nowBet !== '없음' ? String(state.nowBet) : '';
        now.innerHTML = nb
            ? nb.replace(/(빨강|빨)/, '<b class="desk-c red">$1</b>').replace(/(검정|검)/, '<b class="desk-c black">$1</b>')
            : '없음';
    }
    paintNowCard(state);
    const book = document.getElementById('desk-book');
    if (book) {
        const startN = state.sessionStart === null || state.sessionStart === undefined ? null : Math.floor(Number(state.sessionStart));
        const moneyN = state.tableMoney === null || state.tableMoney === undefined ? null : Math.floor(Number(state.tableMoney));
        const going = !!(state.running || state.paused || Math.floor(Number(state.sessionStartedAt) || 0));
        if (!going || startN === null || moneyN === null || !Number.isFinite(startN) || !Number.isFinite(moneyN)) {
            book.textContent = going ? '모름' : '-';
        } else {
            // [사용자 규칙] 판 도중 환전한 돈은 잃은 게 아니므로 손익에 다시 더함
            const cash = Math.max(0, Math.floor(Number(state.sessionCashout) || 0));
            const profit = moneyN - startN + cash;
            const sign = profit > 0 ? '+' : '';
            book.innerHTML = `<b class="${profit > 0 ? 'plus' : profit < 0 ? 'minus' : ''}">${sign}${profit.toLocaleString('ko-KR')}원</b>`;
        }
    }
    const coming = state.nextBet || (nextAmount(state) === null ? '금액 확인' : won(nextAmount(state)));
    // '이기면 5,000원 지면 80,000원' → 두 줄로 나눠 보이기
    const nextEl = document.getElementById('desk-next');
    const m = String(coming).match(/이기면\s*([\d,]+원).*?지면\s*([\d,]+원)/);
    nextEl.innerHTML = m
        ? `<span class="win">이기면 <b>${m[1]}</b></span><span class="lose">지면 <b>${m[2]}</b></span>`
        : String(coming);
    const run = document.getElementById('desk-run');
    const martinRun = !!(state.running && state.betMode === 'martin');
    run.textContent = state.running ? (martinRun ? 'STOP NOW' : 'PAUSE') : state.paused ? 'RESUME' : 'START';
    const winStop = document.getElementById('desk-win-stop');
    if (winStop) {
        winStop.hidden = !martinRun;
        winStop.classList.toggle('on', !!state.stopAfterWin);
        winStop.textContent = state.stopAfterWin ? 'STOP ON WIN ✓' : 'STOP ON WIN';
    }
    const winNote = document.getElementById('desk-win-note');
    if (winNote) winNote.hidden = !winOn;
    const streakOn = !!state.streakStopOn;
    const streakBox = document.getElementById('desk-streak-on');
    streakBox.querySelector('[data-on="0"]').classList.toggle('on', !streakOn);
    streakBox.querySelector('[data-on="1"]').classList.toggle('on', streakOn);
    document.querySelectorAll('[data-desk-mode]').forEach((button) => {
        button.classList.toggle('on', button.getAttribute('data-desk-mode') === (state.betMode === 'martin' ? 'martin' : 'fixed'));
    });
    const pick = document.getElementById('desk-pick');
    if (document.activeElement !== pick) {
        pick.innerHTML = PICKS.map(([key, name]) => `<option value="${key}">${name}</option>`).join('');
        pick.value = PICKS.some(([key]) => key === state.pickKey) ? state.pickKey : 'daily_mix';
    }
    const write = (id, value) => {
        const el = document.getElementById(id);
        if (document.activeElement !== el) el.value = value;
    };
    write('desk-start', state.bookStart || 0);
    write('desk-amount', state.betAmount || 10000);
    write('desk-win', state.stopWin || 0);
    write('desk-lose', state.stopLose || 0);
    write('desk-streak', state.streakStopN || 4);
    write('desk-min', state.stopTimerMin || 60);
    const timer = document.getElementById('desk-timer');
    if (timer) {
        const on = !!state.stopTimerOn;
        timer.querySelector('[data-on="0"]').classList.toggle('on', !on);
        timer.querySelector('[data-on="1"]').classList.toggle('on', on);
    }
    paintMartin(state);
    paintSessions(state);
    paintTelegram(state);
    paintMemos(state);
}

function paintSessions(state) {
    const now = document.getElementById('desk-book-now');
    const roll = document.getElementById('desk-roll');
    const box = document.getElementById('desk-sessions');
    if (!box) return;
    const sessions = copySessions(state.sessions);
    const today = new Date();
    const todayKey = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
    const todayRows = sessions.filter((row) => row.date === todayKey);
    if (now) {
        if (!todayRows.length) now.textContent = '오늘 손익이 없습니다.';
        else {
            const start = todayRows[0].start;
            const profit = todayRows.reduce((sum, row) => sum + row.profit, 0);
            now.textContent = start === null
                ? `오늘은 시작할 때 보유를 못 읽었습니다. 손익 ${won(profit)}입니다.`
                : `오늘은 시작할 때 ${won(start)}에서 손익 ${won(profit)}입니다.`;
        }
    }
    if (roll) {
        const start = Math.floor(Number(state.bookStart) || 0);
        const wagered = Math.floor(Number(state.sessionWagered) || 0);
        const goal = start * 3;
        if (start <= 0) roll.textContent = '충전금액을 적으면 롤링이 나옵니다.';
        else {
            const left = Math.max(0, goal - wagered);
            const pct = Math.min(100, Math.round((wagered / goal) * 100));
            roll.textContent = left === 0 ? `롤링 ${pct}%. 환전할 수 있습니다.` : `롤링 ${pct}%. 환전까지 ${won(left)} 남았습니다.`;
        }
    }
    renderDeskBook({ sessions, send });
}

function paintTelegram(state) {
    const tokenEl = document.getElementById('desk-tg-token');
    const chatEl = document.getElementById('desk-tg-chat');
    if (tokenEl && document.activeElement !== tokenEl) tokenEl.value = state.telegramToken || '';
    if (chatEl && document.activeElement !== chatEl) chatEl.value = state.telegramChat || '';
    const goal = document.getElementById('desk-tg-goal');
    const miss = document.getElementById('desk-tg-miss');
    const alert = document.getElementById('desk-tg-alert');
    if (goal) goal.classList.toggle('on', state.telegramGoal !== false);
    if (miss) miss.classList.toggle('on', state.telegramMiss !== false);
    if (alert) alert.classList.toggle('on', state.telegramEmergency !== false);
}

function paintMemos(state) {
    const box = document.getElementById('desk-memos');
    if (!box) return;
    const memos = Array.isArray(state.memos) ? state.memos : [];
    box.textContent = '';
    if (!memos.length) {
        box.textContent = '새 쪽지 없음';
        return;
    }
    memos.forEach((item) => {
        const line = document.createElement('p');
        line.className = 'desk-book-line';
        const text = document.createElement('span');
        text.textContent = `${item.title || '쪽지'}${item.at ? ` ${item.at}` : ''}\n${item.body || ''}`;
        line.appendChild(text);
        box.appendChild(line);
    });
}

function paintLines(box, rows) {
    if (!box) return;
    box.textContent = '';
    if (!rows.length) {
        box.textContent = '아직 없습니다.';
        return;
    }
    rows.forEach((row) => {
        const line = document.createElement('p');
        line.className = 'desk-book-line';
        const text = document.createElement('span');
        text.textContent = row.line || '';
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'drop';
        del.textContent = '지우기';
        del.addEventListener('click', () => {
            if (!socket || !row.id) return;
            socket.emit('bet_log_drop', { id: row.id });
            setTimeout(loadLines, 400);
        });
        line.append(text, del);
        box.appendChild(line);
    });
}

async function loadLines() {
    try {
        const res = await fetch('/api/bet-log?all=1', { cache: 'no-store' });
        const data = await res.json();
        const rows = Array.isArray(data.rows) ? data.rows : [];
        betRows = rows;
        checkBetResult();
        await loadFullLog(loadLines);
    } catch (e) { /* 기록이 안 오면 다음 번에 다시 본다 */ }
}

function paintMartin(state) {
    const list = document.getElementById('desk-martin-books');
    const help = document.getElementById('desk-martin-help');
    const box = document.getElementById('desk-martin-plan');
    if (!list || !help || !box) return;
    const books = copyBooks(state.martinBooks);
    const custom = !!state.martinCustom;
    const current = custom ? String(state.martinBookId || '') : '';
    const using = books.find((book) => book.id === current);
    if (!custom) help.textContent = '일반이 켜져 있습니다. 지면 두 배가 됩니다.';
    else if (using) help.textContent = `${using.name}을 씁니다. 칸이 끝나면 멈춥니다.`;
    else help.textContent = '이 금액은 아직 이름이 없습니다. 저장하면 남습니다.';
    list.textContent = '';
    const plainLine = document.createElement('p');
    plainLine.className = 'desk-book-line';
    const plain = document.createElement('button');
    plain.type = 'button';
    plain.dataset.plain = '1';
    plain.textContent = '일반';
    if (!custom) plain.className = 'on';
    plain.addEventListener('click', () => {
        list.querySelectorAll('button').forEach((item) => item.classList.remove('on'));
        plain.className = 'on';
        send({ martinCustom: false, martinBookId: '' });
    });
    plainLine.appendChild(plain);
    list.appendChild(plainLine);
    books.forEach((book) => {
        const line = document.createElement('p');
        line.className = 'desk-book-line';
        const open = document.createElement('button');
        open.type = 'button';
        open.dataset.book = book.id;
        open.textContent = book.name;
        if (book.id === current) open.className = 'on';
        open.addEventListener('click', () => {
            list.querySelectorAll('button').forEach((item) => item.classList.remove('on'));
            open.className = 'on';
            const planBox = document.getElementById('desk-martin-plan');
            [...planBox.querySelectorAll('input')].forEach((input, index) => {
                const n = Math.floor(Number(book.plan[index]));
                input.value = n >= 5000 ? String(n) : '';
            });
            send({ martinCustom: true, martinBookId: book.id, martinPlan: book.plan });
        });
        const del = document.createElement('button');
        del.type = 'button';
        del.className = 'drop';
        del.textContent = '지우기';
        del.addEventListener('click', () => {
            const left = books.filter((item) => item.id !== book.id);
            const patch = { martinBooks: left };
            if (current === book.id) {
                patch.martinCustom = false;
                patch.martinBookId = '';
            }
            send(patch);
        });
        line.append(open, del);
        list.appendChild(line);
    });
    if (box.childElementCount !== 10) {
        box.textContent = '';
        for (let i = 0; i < 10; i += 1) {
            const label = document.createElement('label');
            label.append(document.createTextNode(i === 0 ? '처음' : `${i}번 졌을 때`));
            const input = document.createElement('input');
            input.type = 'number';
            input.min = '5000';
            input.step = '1000';
            input.addEventListener('change', () => send({}));
            label.appendChild(input);
            moneyInput(input);
            box.appendChild(label);
        }
    }
    const plan = Array.isArray(state.martinPlan) ? state.martinPlan : [];
    [...box.querySelectorAll('input')].forEach((input, index) => {
        if (document.activeElement === input) return;
        const n = Math.floor(Number(plan[index]));
        input.value = Number.isFinite(n) && n >= 5000 ? String(n) : '';
    });
}

setInterval(() => {
    if (!desk) return;
    const elapsed = document.getElementById('desk-elapsed');
    if (elapsed) elapsed.textContent = clockText(desk.sessionStartedAt, desk.sessionPausedAt);
}, 1000);

export function initDesk(ioSocket) {
    socket = ioSocket;
    if (!socket) return;
    socket.on('desk', paint);
    document.querySelectorAll('.m-tabs button').forEach((button) => {
        button.addEventListener('click', () => {
            const name = button.getAttribute('data-m');
            document.querySelectorAll('.m-tabs button').forEach((item) => item.classList.toggle('on', item === button));
            document.getElementById('m-see').hidden = name !== 'see';
            try { window.scrollTo({ top: 0 }); } catch (e) { /* 무시 */ }
            document.getElementById('m-desk').hidden = name !== 'desk';
            const logBox = document.getElementById('m-log');
            if (logBox) logBox.hidden = name !== 'log';
            if (name === 'log' || name === 'desk') loadLines();
        });
    });
    // 기록 탭: 새 줄이 생기면 바로 다시 불러온다
    socket.on('bet_log', () => loadLines());
    setInterval(() => {
        const logBox = document.getElementById('m-log');
        if (logBox && !logBox.hidden) loadLines();
    }, 5000);
    document.getElementById('desk-run').addEventListener('click', () => {
        const run = document.getElementById('desk-run');
        const action = desk && desk.running ? 'pause' : desk && desk.paused ? 'resume' : 'begin';
        if (desk) {
            const started = Math.floor(Number(desk.sessionStartedAt) || 0);
            const held = Math.floor(Number(desk.sessionPausedAt) || 0);
            if (action === 'pause') {
                desk.sessionPausedAt = held || (started ? Date.now() : 0);
                desk.stopAfterWin = false;
                desk.running = false;
                desk.paused = true;
            } else if (action === 'resume') {
                const now = Date.now();
                const elapsed = started && held > started ? held - started : 0;
                desk.sessionStartedAt = started ? now - elapsed : 0;
                desk.sessionPausedAt = 0;
                desk.running = true;
                desk.paused = false;
            } else {
                desk.sessionStartedAt = Date.now();
                desk.sessionPausedAt = 0;
                desk.sessionStart = (desk.tableMoney === null || desk.tableMoney === undefined)
                    ? null
                    : Math.floor(Number(desk.tableMoney));
                desk.stopAfterWin = false;
                desk.running = true;
                desk.paused = false;
            }
        }
        if (run) {
            const martinRun = !!(desk && desk.running && desk.betMode === 'martin');
            run.textContent = action === 'pause' ? 'RESUME' : (martinRun ? 'STOP NOW' : 'PAUSE');
        }
        const winStop = document.getElementById('desk-win-stop');
        if (winStop && desk) {
            winStop.hidden = !(desk.running && desk.betMode === 'martin');
            winStop.classList.toggle('on', !!desk.stopAfterWin);
            winStop.textContent = desk.stopAfterWin ? 'STOP ON WIN ✓' : 'STOP ON WIN';
        }
        const winNote = document.getElementById('desk-win-note');
        if (winNote && desk) winNote.hidden = !(desk.running && desk.stopAfterWin);
        const elapsed = document.getElementById('desk-elapsed');
        if (elapsed && desk) elapsed.textContent = clockText(desk.sessionStartedAt, desk.sessionPausedAt);
        const opened = document.getElementById('desk-open');
        if (opened && desk) {
            const going = !!(desk.running || desk.paused || Math.floor(Number(desk.sessionStartedAt) || 0));
            if (!going) opened.textContent = '시작 전';
            else if (desk.sessionStart === null || desk.sessionStart === undefined) opened.textContent = '보유를 못 읽음';
            else opened.textContent = won(desk.sessionStart);
        }
        send({ action });
    });
    const winStopBtn = document.getElementById('desk-win-stop');
    if (winStopBtn) {
        winStopBtn.addEventListener('click', () => {
            if (!desk || !desk.running || desk.betMode !== 'martin') return;
            const next = !desk.stopAfterWin;
            desk.stopAfterWin = next;
            desk.betState = next ? '맞으면 멈춤 진행 중' : '진행';
            winStopBtn.classList.toggle('on', next);
            winStopBtn.textContent = next ? 'STOP ON WIN ✓' : 'STOP ON WIN';
            const note = document.getElementById('desk-win-note');
            if (note) note.hidden = !next;
            const bet = document.getElementById('desk-bet');
            if (bet) { bet.innerHTML = statusHtml(next ? 'win' : 'run'); bet.className = `desk-st ${next ? 'win' : 'run'}`; }
            send({ action: 'winStop', stopAfterWin: next });
        });
    }
    document.getElementById('desk-reset').addEventListener('click', async () => {
        const answer = await askReset(desk);
        if (answer === 'cancel') return;
        if (desk) {
            desk.sessionStart = null;
            desk.sessionStartedAt = 0;
            desk.sessionPausedAt = 0;
            desk.running = false;
            desk.paused = false;
            paint(desk);
        }
        send({ action: 'reset', saveBook: answer !== 'drop' });
    });
    document.querySelectorAll('.log-open').forEach((button) => {
        button.addEventListener('click', () => {
            const tab = document.querySelector('.m-tabs [data-m="log"]');
            if (tab) tab.click();
        });
    });
    document.getElementById('desk-streak-on').addEventListener('click', (event) => {
        const button = event.target.closest('[data-on]');
        if (!button) return;
        document.querySelectorAll('#desk-streak-on [data-on]').forEach((item) => item.classList.toggle('on', item === button));
        send({});
    });
    document.getElementById('desk-timer').addEventListener('click', (event) => {
        const button = event.target.closest('[data-on]');
        if (!button) return;
        document.querySelectorAll('#desk-timer [data-on]').forEach((item) => item.classList.toggle('on', item === button));
        send({});
    });
    document.querySelectorAll('.desk-tabs button').forEach((button) => {
        button.addEventListener('click', () => {
            const name = button.getAttribute('data-desk-tab');
            document.querySelectorAll('.desk-tabs button').forEach((item) => item.classList.toggle('on', item === button));
            document.querySelectorAll('[data-desk-pane]').forEach((pane) => {
                pane.hidden = pane.getAttribute('data-desk-pane') !== name;
            });
        });
    });
    const tokenEl = document.getElementById('desk-tg-token');
    const chatEl = document.getElementById('desk-tg-chat');
    const sendTelegram = () => send(telegramPayload());
    if (tokenEl) tokenEl.addEventListener('change', sendTelegram);
    if (chatEl) chatEl.addEventListener('change', sendTelegram);
    [['desk-tg-goal', 'telegramGoal'], ['desk-tg-miss', 'telegramMiss'], ['desk-tg-alert', 'telegramEmergency']].forEach(([id, key]) => {
        const button = document.getElementById(id);
        if (!button) return;
        button.addEventListener('click', () => {
            button.classList.toggle('on');
            send(telegramPayload());
        });
    });
    loadLines();
    setInterval(loadLines, 5000);
    document.getElementById('desk-martin-save').addEventListener('click', () => {
        if (!desk) return;
        const plan = readNumbers(document.getElementById('desk-martin-plan')) || [];
        const help = document.getElementById('desk-martin-help');
        if (!plan.some((n) => n >= 5000)) {
            if (help) help.textContent = '금액을 먼저 적으세요.';
            return;
        }
        const nameEl = document.getElementById('desk-martin-name');
        const typed = nameEl ? nameEl.value.trim().slice(0, 20) : '';
        const books = copyBooks(desk.martinBooks);
        const name = typed || `마틴 ${books.length + 1}`;
        let book = books.find((item) => item.name === name);
        if (book) book.plan = plan;
        else book = { id: `m-${Date.now()}`, name, plan };
        const kept = books.filter((item) => item.id !== book.id);
        kept.push(book);
        if (nameEl) nameEl.value = '';
        send({
            martinCustom: true,
            martinBookId: book.id,
            martinPlan: plan,
            martinBooks: kept.slice(-30),
        });
    });
    document.querySelectorAll('[data-desk-mode]').forEach((button) => {
        button.addEventListener('click', () => {
            document.querySelectorAll('[data-desk-mode]').forEach((item) => item.classList.toggle('on', item === button));
            send({});
        });
    });
    ['desk-start', 'desk-amount', 'desk-win', 'desk-lose'].forEach((id) => moneyInput(document.getElementById(id)));
    ['desk-pick', 'desk-start', 'desk-amount', 'desk-win', 'desk-lose', 'desk-streak', 'desk-min'].forEach((id) => {
        document.getElementById(id).addEventListener('change', () => send({}));
    });
}
