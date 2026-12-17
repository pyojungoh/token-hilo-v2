const PICKS = [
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

let desk = null;
let socket = null;

function won(n) {
    return `${Math.floor(Number(n) || 0).toLocaleString('ko-KR')}원`;
}

function clockText(started) {
    const t = Math.floor(Number(started) || 0);
    if (!t) return '시작 전';
    const sec = Math.max(0, Math.floor((Date.now() - t) / 1000));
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

function fields() {
    const amount = Math.floor(Number(document.getElementById('desk-amount').value));
    const streak = Math.floor(Number(document.getElementById('desk-streak').value));
    return {
        pickKey: document.getElementById('desk-pick').value,
        bookStart: Math.max(0, Math.floor(Number(document.getElementById('desk-start').value) || 0)),
        betMode: document.querySelector('[data-desk-mode].on')?.getAttribute('data-desk-mode') || 'fixed',
        betAmount: Number.isFinite(amount) && amount >= 5000 ? amount : 10000,
        stopWin: Math.max(0, Math.floor(Number(document.getElementById('desk-win').value) || 0)),
        stopLose: Math.max(0, Math.floor(Number(document.getElementById('desk-lose').value) || 0)),
        streakStopN: Number.isFinite(streak) && streak >= 1 ? streak : 4,
        streakStopOn: document.getElementById('desk-streak-on').querySelector('[data-on="1"]').classList.contains('on'),
    };
}

function send(extra) {
    if (!socket) return;
    socket.emit('desk_set', { ...fields(), ...extra });
}

function paint(state) {
    desk = state;
    const live = document.getElementById('desk-live');
    const ago = state.computerAt ? Date.now() / 1000 - state.computerAt : 999;
    const computer = ago < 20 ? '게임 컴퓨터 연결됨' : '게임 컴퓨터가 꺼져 있음';
    const doing = state.running ? '돌아가는 중' : state.paused ? '잠시 멈춤' : '멈춰 있음';
    live.textContent = `${computer} · ${doing} · ${state.betState || '대기'} · 수익 ${won(state.sessionProfit)}`;
    const color = document.getElementById('desk-color');
    color.textContent = state.color === 'RED' ? '빨강' : state.color === 'BLACK' ? '검정' : '쉼';
    color.className = state.color === 'RED' ? 'desk-color red' : state.color === 'BLACK' ? 'desk-color black' : 'desk-color';
    const bet = document.getElementById('desk-bet');
    if (bet) {
        bet.textContent = state.running ? '배팅중' : state.paused ? '일시정지' : '대기중';
        bet.classList.toggle('blink', !!state.running);
    }
    const elapsed = document.getElementById('desk-elapsed');
    if (elapsed) elapsed.textContent = clockText(state.sessionStartedAt);
    const money = document.getElementById('desk-money');
    if (money) {
        money.textContent = state.tableMoney === null || state.tableMoney === undefined
            ? '보유 금액을 읽는 중'
            : `보유 ${won(state.tableMoney)}`;
    }
    const now = document.getElementById('desk-now');
    if (now) now.textContent = state.nowBet && state.nowBet !== '없음' ? `현재 배팅 ${state.nowBet}` : '현재 배팅 없음';
    const book = document.getElementById('desk-book');
    if (book) {
        const start = Math.floor(Number(state.bookStart) || 0);
        const profit = Math.floor(Number(state.sessionProfit) || 0);
        book.textContent = start > 0
            ? `${start.toLocaleString('ko-KR')}원으로 시작해서 손익 ${profit.toLocaleString('ko-KR')}원입니다.`
            : `손익 ${profit.toLocaleString('ko-KR')}원입니다.`;
    }
    const coming = state.nextBet || (nextAmount(state) === null ? '금액 확인' : won(nextAmount(state)));
    document.getElementById('desk-next').textContent = `다음 배팅 ${coming}`;
    const run = document.getElementById('desk-run');
    run.textContent = state.running ? '일시정지' : state.paused ? '이어하기' : '시작';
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
}

setInterval(() => {
    if (!desk) return;
    const elapsed = document.getElementById('desk-elapsed');
    if (elapsed) elapsed.textContent = clockText(desk.sessionStartedAt);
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
            document.getElementById('m-desk').hidden = name !== 'desk';
        });
    });
    document.getElementById('desk-run').addEventListener('click', () => {
        if (!desk) return;
        if (desk.running) send({ action: 'pause' });
        else if (desk.paused) send({ action: 'resume' });
        else send({ action: 'begin' });
    });
    document.getElementById('desk-reset').addEventListener('click', () => send({ action: 'reset' }));
    document.getElementById('desk-streak-on').addEventListener('click', (event) => {
        const button = event.target.closest('[data-on]');
        if (!button) return;
        document.querySelectorAll('#desk-streak-on [data-on]').forEach((item) => item.classList.toggle('on', item === button));
        send({});
    });
    document.querySelectorAll('[data-desk-mode]').forEach((button) => {
        button.addEventListener('click', () => {
            document.querySelectorAll('[data-desk-mode]').forEach((item) => item.classList.toggle('on', item === button));
            send({});
        });
    });
    ['desk-pick', 'desk-start', 'desk-amount', 'desk-win', 'desk-lose', 'desk-streak'].forEach((id) => {
        document.getElementById(id).addEventListener('change', () => send({}));
    });
}
