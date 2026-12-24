import { moneyInput } from './money-input.js';
import { openSessionChart, openRangeChart } from './session-chart.js';
/* 손익: 날짜별로 묶어서 본다. 위에 오늘·이번 달·전체 요약, 아래에 날짜 카드(누르면 그날 판 목록).
   한 판 = 시작 → 초기화. 하루 = 판을 시작한 날(한국 시간, 자정 기준). 입금·출금은 손익에 섞지 않고 따로 보여 준다. */

let last = null;
let editing = -1;
let range = '7';          // 오늘 | 7 | 30 | all
const openDays = new Set();
let cash = null;          // 입출금 기록 (/api/cash-ledger)
let cashAt = 0;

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

function cls(n) {
    const v = Math.floor(Number(n) || 0);
    return v > 0 ? 'plus' : v < 0 ? 'minus' : '';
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
        if (!hit.length) return '';
        const avg = Math.round(hit.reduce((sum, row) => sum + Math.floor(Number(row[key]) || 0), 0) / hit.length);
        return `${mark}은 ${hit.length}번 기록에서 평균 ${spanText(avg)} 걸렸습니다.`;
    };
    return [line('5만 원', 'hit50'), line('10만 원', 'hit100')].filter(Boolean).join(' ');
}

function redraw() {
    if (last) renderDeskBook(last);
}

function kstDay(ms) {
    const d = new Date((Number(ms) || Date.now()) + 9 * 3600 * 1000);
    return d.toISOString().slice(0, 10);
}

// 그 판을 한 시각: '19:10~20:26' (끝 시각이 없으면 시작+걸린 시간으로)
function spanOf(row) {
    const st = Number(row && row.startedAt) || 0;
    if (!st) return '';
    const en = Number(row.endedAt) || (row.open ? 0 : st + (Number(row.elapsed) || 0));
    return en ? `${clock(st)}~${clock(en)}` : `${clock(st)}~`;
}

function clock(ms) {
    if (!ms) return '';
    const d = new Date(Number(ms) + 9 * 3600 * 1000);
    return d.toISOString().slice(11, 16);
}

const WEEK = ['일', '월', '화', '수', '목', '금', '토'];
function dayText(key) {
    const parts = String(key || '').split('-');
    if (parts.length !== 3) return key || '';
    const wd = new Date(`${key}T12:00:00Z`).getUTCDay();
    const w = Number.isFinite(wd) ? WEEK[wd] : '';
    return `${Number(parts[1])}월 ${Number(parts[2])}일${w ? ` (${w})` : ''}`;
}

export function sessionPreview(state) {
    const started = Math.floor(Number(state && state.sessionStartedAt) || 0);
    const start = state && state.sessionStart;
    const money = state && state.tableMoney;
    const startN = start === null || start === undefined ? null : Math.floor(Number(start));
    const moneyN = money === null || money === undefined ? null : Math.floor(Number(money));
    let profit = null;
    let end = moneyN;
    if (startN !== null && moneyN !== null) {
        end = moneyN;
        // [사용자 규칙] 판 도중 환전한 돈은 손익에서 마이너스로 치지 않음
        profit = moneyN - startN + Math.max(0, Math.floor(Number(state && state.sessionCashout) || 0))
            - Math.max(0, Math.floor(Number(state && state.sessionDeposit) || 0));   // 판 도중 입금은 번 게 아님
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
    box.querySelector('[data-preview="end"]').textContent = cell(preview.end, preview.moneyKnown);
    box.querySelector('[data-preview="profit"]').textContent = preview.profit === null ? '모름' : signWon(preview.profit);
    box.querySelector('[data-preview="sum"]').textContent = cell(preview.end, preview.moneyKnown);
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

// 그날 환전 기록 (입출금 장부의 '환전' 출금) [{at(초), amount}]
function cashOutsOf(date) {
    return cashOf(date).filter((r) => r.kind === 'out');
}
// [사용자 요청 2026-12-24] 그날 입금·환전 줄 전부 (시간 순)
function cashOf(date) {
    if (!cash || !Array.isArray(cash.rows)) return [];
    return cash.rows.filter((r) => (r.kind === 'out' || r.kind === 'in') && kstDay((Number(r.at) || 0) * 1000) === date)
        .sort((a, b) => (Number(a.at) || 0) - (Number(b.at) || 0));
}
function sumKind(list, kind) { return list.filter((r) => r.kind === kind).reduce((s, r) => s + (Number(r.amount) || 0), 0); }
// 환전을 기록하면 바로 다시 읽기
try { window.addEventListener('cash-changed', () => { cashAt = 0; loadCash(); }); } catch (e) { /* 무시 */ }

async function loadCash() {
    if (Date.now() - cashAt < 60000) return;
    cashAt = Date.now();
    try {
        const res = await fetch('/api/cash-ledger', { cache: 'no-store' });
        cash = await res.json();
        redraw();
    } catch (e) { /* 입출금은 못 읽으면 안 보여 줌 */ }
}

// 날짜별 묶음: 판 수·이익/손실 판·총 시간·첫 시작 보유·마지막 끝 보유·손익 합
function groupDays(rows) {
    const days = new Map();
    rows.forEach((row, index) => {
        const key = row.date || kstDay(row.startedAt);
        if (!days.has(key)) days.set(key, []);
        days.get(key).push({ row, index });
    });
    return [...days.entries()].map(([date, items]) => {
        items.sort((a, b) => (Number(a.row.startedAt) || a.index) - (Number(b.row.startedAt) || b.index));
        const done = items.filter((it) => !it.row.open);
        const profit = done.reduce((s, it) => s + Math.floor(Number(it.row.profit) || 0), 0);
        const time = done.reduce((s, it) => s + Math.floor(Number(it.row.elapsed) || 0), 0);
        const first = items[0] && items[0].row;
        const lastRow = done.length ? done[done.length - 1].row : null;
        return {
            date,
            items,
            n: done.length,
            up: done.filter((it) => Number(it.row.profit) > 0).length,
            down: done.filter((it) => Number(it.row.profit) < 0).length,
            profit,
            time,
            cashout: items.reduce((s, it) => s + Math.floor(Number(it.row.cashout) || 0), 0),
            start: first && first.start !== null && first.start !== undefined ? first.start : null,
            end: lastRow ? rowEnd(lastRow) : null,
            open: items.some((it) => it.row.open),
            // 그날 한 시간대: 첫 판 시작 ~ 마지막 판 끝 (시각이 남은 판만)
            hours: (() => {
                const ts = items.map((it) => it.row).filter((r) => Number(r.startedAt));
                if (!ts.length) return '';
                const st = Math.min(...ts.map((r) => Number(r.startedAt)));
                const ends = ts.map((r) => Number(r.endedAt) || (r.open ? 0 : Number(r.startedAt) + (Number(r.elapsed) || 0)));
                const en = ends.some((e) => !e) ? 0 : Math.max(...ends);
                return en ? `${clock(st)}~${clock(en)}` : `${clock(st)}~진행 중`;
            })(),
        };
    }).sort((a, b) => (a.date < b.date ? 1 : -1));
}

function sumCard(label, value, sub, key) {
    return `<div class="bk-sum bk-chart-tap"${key ? ` data-chart="${key}"` : ''}><small>${label}</small><b class="${cls(value)}">${signWon(value)}</b>${sub ? `<em>${sub}</em>` : ''}</div>`;
}

// [사용자 요청 2026-12-23] 수익 숫자를 누르면 그 기간 그래프 (한국 시간 자정 기준)
const dayStartMs = (date) => Date.parse(`${date}T00:00:00+09:00`);
function openChartFor(key) {
    const today = kstDay(Date.now());
    if (key === 'today') return openRangeChart('오늘', dayStartMs(today), 0);
    if (key === 'month') return openRangeChart('이번 달', dayStartMs(`${today.slice(0, 7)}-01`), 0);
    if (key === 'all') return openRangeChart('전체', 1, 0);
    if (key && key.startsWith('d:')) {
        const d = key.slice(2);
        const end = d === today ? 0 : dayStartMs(d) + 86400000 - 1;
        return openRangeChart(dayText(d), dayStartMs(d), end);
    }
    return null;
}

export function renderDeskBook({ sessions, send }) {
    last = { sessions, send };
    const box = document.getElementById('desk-sessions');
    const earn = document.getElementById('desk-earn');
    if (!box) return;
    loadCash();
    const rows = Array.isArray(sessions) ? sessions : [];
    if (earn) earn.textContent = earnText(rows);
    box.textContent = '';
    if (!rows.length) {
        box.textContent = '아직 손익이 없습니다.';
        return;
    }
    const days = groupDays(rows);
    const today = kstDay(Date.now());
    const month = today.slice(0, 7);
    const sumOf = (list) => list.reduce((s, d) => s + d.profit, 0);
    const tDay = days.find((d) => d.date === today);
    const mDays = days.filter((d) => d.date.startsWith(month));
    // 이번 달 입금·출금 (손익엔 안 섞음)
    let cashLine = '';
    if (cash && Array.isArray(cash.rows)) {
        const mine = cash.rows.filter((r) => kstDay((Number(r.at) || 0) * 1000).startsWith(month));
        const din = mine.filter((r) => r.kind === 'in').reduce((s, r) => s + (Number(r.amount) || 0), 0);
        const dout = mine.filter((r) => r.kind === 'out').reduce((s, r) => s + (Number(r.amount) || 0), 0);
        if (din || dout) cashLine = `입금 ${won(din)} · 출금 ${won(dout)}`;
    }
    const head = document.createElement('div');
    head.className = 'bk-head';
    const todayCash = sumKind(cashOf(today), 'out');
    const todayDep = sumKind(cashOf(today), 'in');
    head.innerHTML = `<div class="bk-sums">${sumCard('오늘', tDay ? tDay.profit : 0, `${tDay ? tDay.n : 0}판${todayDep ? ` · 입금 ${won(todayDep)}` : ''}${todayCash ? ` · 환전 ${won(todayCash)}` : ''}`, 'today')}`
        + `${sumCard('이번 달', sumOf(mDays), cashLine || `${mDays.length}일`, 'month')}`
        + `${sumCard('전체', sumOf(days), `${days.length}일 · ${rows.filter((r) => !r.open).length}판`, 'all')}</div>`
        + '<div class="bk-range">'
        + [['today', '오늘'], ['7', '7일'], ['30', '30일'], ['all', '전체']]
            .map(([k, t]) => `<button type="button" data-range="${k}" class="${range === k ? 'on' : ''}">${t}</button>`).join('')
        + '</div>';
    head.querySelectorAll('[data-range]').forEach((b) => b.addEventListener('click', () => { range = b.dataset.range; redraw(); }));
    head.querySelectorAll('[data-chart]').forEach((b) => b.addEventListener('click', () => openChartFor(b.dataset.chart)));
    box.appendChild(head);
    const shown = range === 'all' ? days : range === 'today' ? days.filter((d) => d.date === today) : days.slice(0, Number(range));
    if (!shown.length) {
        const p = document.createElement('p');
        p.className = 'muted';
        p.textContent = '이 기간엔 손익이 없습니다.';
        box.appendChild(p);
    }
    shown.forEach((d) => box.appendChild(dayCard(d, rows, send, d.date === today)));
}

function dayCash(d) {
    const fromLedger = sumKind(cashOf(d.date), 'out');
    return fromLedger || d.cashout || 0;
}
function dayDep(d) { return sumKind(cashOf(d.date), 'in'); }

function dayCard(d, rows, send, isToday) {
    const card = document.createElement('details');
    card.className = 'bk-day';
    card.open = openDays.has(d.date) || (isToday && !openDays.has(`x${d.date}`));
    card.addEventListener('toggle', () => {
        if (card.open) { openDays.add(d.date); openDays.delete(`x${d.date}`); } else { openDays.delete(d.date); openDays.add(`x${d.date}`); }
    });
    const sum = document.createElement('summary');
    sum.innerHTML = `<div class="bk-day-top"><span class="bk-date">${dayText(d.date)}${d.open ? ' <i class="bk-live">진행 중</i>' : ''}</span>`
        + `<b class="bk-profit bk-chart-tap ${cls(d.profit)}" data-chart="d:${d.date}">${signWon(d.profit)} 📈</b></div>`
        + `<div class="bk-day-sub"><span>${d.hours ? `${d.hours} · ` : ''}${d.n}판 · <em class="plus">이익 ${d.up}</em> / <em class="minus">손실 ${d.down}</em> · ${spanText(d.time)}${dayDep(d) ? ` · <em class="bk-dep">입금 ${won(dayDep(d))}</em>` : ''}${dayCash(d) ? ` · <em class="bk-cash">환전 ${won(dayCash(d))}</em>` : ''}</span>`
        + `<span>${d.start === null ? '-' : won(d.start)} → ${d.end === null ? '-' : won(d.end)}</span></div>`;
    const pb = sum.querySelector('[data-chart]');
    if (pb) pb.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); openChartFor(pb.dataset.chart); });
    card.appendChild(sum);
    const list = document.createElement('div');
    list.className = 'bk-list';
    d.items.forEach(({ row, index }, i) => {
        list.appendChild(editing === index ? editCard(row, index, rows, send) : sessionRow(row, index, i + 1, rows, send));
    });
    // [사용자 요청 2026-12-24] 그날 입금·환전 줄 (누르면 고치기·지우기) + 보유로 본 실제 수익
    const cl = cashOf(d.date);
    cl.forEach((r) => {
        const line = document.createElement('div');
        const out = r.kind === 'out';
        line.className = `bk-row bk-cash-row bk-row-click ${out ? '' : 'dep'}`;
        line.innerHTML = `<div class="bk-row-main"><span class="bk-no">${out ? '💵' : '💳'}</span><span class="bk-time">${clock((Number(r.at) || 0) * 1000)} ${out ? '환전' : '입금'}${r.edited ? ' <small>(고침)</small>' : ''}</span>`
            + `<b class="${out ? 'bk-cash' : 'bk-dep'}">${out ? '' : '+'}${won(r.amount)}</b><button type="button" class="bk-more" aria-label="고치기·지우기">✎</button></div>`;
        line.addEventListener('click', () => { try { window.dispatchEvent(new CustomEvent('cash-edit', { detail: r })); } catch (e) { /* 무시 */ } });
        list.appendChild(line);
    });
    if (cl.length && d.start !== null && d.end !== null) {
        const dep = sumKind(cl, 'in'); const out = sumKind(cl, 'out');
        const real = Math.floor(Number(d.end) || 0) - Math.floor(Number(d.start) || 0) - dep + out;
        const gap = real - d.profit;
        const note = document.createElement('p');
        note.className = 'bk-real';
        note.innerHTML = `보유로 본 수익 <b class="${cls(real)}">${signWon(real)}</b> = 끝 ${won(d.end)} − 처음 ${won(d.start)} − 입금 ${won(dep)} + 환전 ${won(out)}`
            + (Math.abs(gap) >= 10000 ? ` · <em class="minus">판 손익 합과 ${signWon(gap)} 차이 (판 밖에서 생긴 돈이 있거나 기록 시각 확인 필요)</em>` : ' · 판 손익 합과 같음');
        list.appendChild(note);
    }
    card.appendChild(list);
    return card;
}

function sessionRow(row, index, no, rows, send) {
    const el = document.createElement('div');
    el.className = 'bk-row';
    const profit = Math.floor(Number(row.profit) || 0);
    const bets = Number(row.bets) ? `${row.bets}번 ${row.wins || 0}승${row.losses || 0}패${row.maxLose ? ` · 최장 ${row.maxLose}연패` : ''}` : '';
    el.innerHTML = `<div class="bk-row-main"><span class="bk-no">#${no}</span>`
        + `<span class="bk-time">${[spanOf(row), row.open ? '진행 중' : spanText(row.elapsed)].filter(Boolean).join(' · ')}</span>`
        + `<b class="${cls(profit)}">${row.open ? '-' : signWon(profit)}</b>`
        + '<button type="button" class="bk-more" aria-label="고치기·지우기">⋯</button></div>'
        + `<div class="bk-row-sub"><span>${row.start === null || row.start === undefined ? '못 읽음' : won(row.start)} → ${won(rowEnd(row))}</span>`
        + `<span>${bets}${row.cashout ? ` · <em class="bk-cash">환전 ${won(row.cashout)} 포함</em>` : ''}</span></div>`
        + '<p class="book-actions" hidden></p>';
    const act = el.querySelector('.book-actions');
    const edit = document.createElement('button');
    edit.type = 'button';
    edit.textContent = '고치기';
    edit.addEventListener('click', () => { editing = index; redraw(); });
    const del = document.createElement('button');
    del.type = 'button';
    del.textContent = '지우기';
    del.addEventListener('click', () => send({ sessions: rows.filter((_, i) => i !== index) }));
    act.append(edit, del);
    el.querySelector('.bk-more').addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); act.hidden = !act.hidden; });
    // [사용자 요청] 판을 누르면 시작~초기화까지 손익 흐름 그래프 팝업
    el.classList.add('bk-row-click');
    el.addEventListener('click', (e) => {
        if (e.target.closest('.bk-more') || e.target.closest('.book-actions')) return;
        openSessionChart(row, no);
    });
    return el;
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
    startLabel.append('시작할 때 보유', start);
    const endLabel = document.createElement('label');
    endLabel.append('초기화할 때 보유', end);
    moneyInput(start);
    moneyInput(end);
    const act = document.createElement('p');
    act.className = 'book-actions';
    const save = document.createElement('button');
    save.type = 'button';
    save.textContent = '저장';
    save.addEventListener('click', () => {
        const startN = Math.floor(Number(start.value) || 0);
        const endN = Math.floor(Number(end.value) || 0);
        // 환전한 돈은 손익에 다시 더한다 (잃은 게 아님)
        const next = rows.map((item, i) => (i === index ? { ...item, start: startN, end: endN, profit: endN - startN + Math.floor(Number(item.cashout) || 0) - Math.floor(Number(item.deposit) || 0), open: false } : item));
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
