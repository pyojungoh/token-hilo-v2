/* 메뉴 마틴: 라디오로 지금 쓸 것만 고르고, 금액은 팝업 안에서만 고친다. */
import { moneyInput } from './money-input.js';

let sendDesk = () => {};
let readDesk = () => null;
let editId = '';
let listSig = '';

function copyBooks(list) {
    return (Array.isArray(list) ? list : []).filter((book) => book && book.id && book.name).map((book) => ({
        id: String(book.id),
        name: String(book.name).slice(0, 20),
        plan: Array.isArray(book.plan) ? book.plan.slice(0, 10) : [],
    }));
}

function planOf(box) {
    return [...box.querySelectorAll('input[data-step]')].map((input) => {
        const n = Math.floor(Number(input.value));
        return Number.isFinite(n) && n >= 5000 ? n : 0;
    });
}

function fillPlan(box, plan) {
    [...box.querySelectorAll('input[data-step]')].forEach((input) => {
        const n = Math.floor(Number(plan[Number(input.dataset.step)]));
        input.value = Number.isFinite(n) && n >= 5000 ? String(n) : '';
    });
}

function ensurePlan(box) {
    if (box.childElementCount === 10) return;
    box.textContent = '';
    for (let i = 0; i < 10; i += 1) {
        const label = document.createElement('label');
        label.append(document.createTextNode(i === 0 ? '처음' : `${i}번 졌을 때`));
        const input = document.createElement('input');
        input.type = 'text';
        input.inputMode = 'numeric';
        input.dataset.step = String(i);
        label.appendChild(input);
        moneyInput(input);
        box.appendChild(label);
    }
}

function pop() {
    return document.getElementById('desk-martin-pop');
}

function closePop() {
    const box = pop();
    if (box) box.hidden = true;
    document.body.classList.remove('martin-pop-open');
    editId = '';
}

function openPop(book) {
    const box = pop();
    const nameEl = document.getElementById('desk-martin-name');
    const planBox = document.getElementById('desk-martin-plan');
    const title = document.getElementById('desk-martin-pop-title');
    if (!box || !nameEl || !planBox) return;
    ensurePlan(planBox);
    editId = book && book.id ? String(book.id) : '';
    if (title) title.textContent = editId ? '마틴 고치기' : '새 마틴';
    nameEl.value = book && book.name ? book.name : '';
    fillPlan(planBox, book && Array.isArray(book.plan) ? book.plan : []);
    const help = document.getElementById('desk-martin-pop-help');
    if (help) help.textContent = '';
    box.hidden = false;
    document.body.classList.add('martin-pop-open');
    nameEl.focus();
}

function choose(custom, bookId, plan) {
    sendDesk({
        martinCustom: !!custom,
        martinBookId: custom ? String(bookId || '') : '',
        martinPlan: custom ? (Array.isArray(plan) ? plan.slice(0, 10) : []) : [],
    });
}

export function paintMartin(state) {
    const list = document.getElementById('desk-martin-books');
    const help = document.getElementById('desk-martin-help');
    if (!list || !help || !state) return;
    const books = copyBooks(state.martinBooks);
    const custom = !!state.martinCustom;
    const current = custom ? String(state.martinBookId || '') : '';
    const using = books.find((book) => book.id === current);
    if (!custom) help.textContent = '일반이 켜져 있습니다. 지면 두 배가 됩니다.';
    else if (using) help.textContent = `${using.name}을 씁니다. 칸이 끝나면 멈춥니다.`;
    else help.textContent = '고른 마틴이 없습니다. 라디오로 고르세요.';
    const sig = JSON.stringify([custom, current, books]);
    if (sig === listSig && list.childElementCount) {
        list.querySelectorAll('input[type="radio"]').forEach((radio) => {
            radio.checked = radio.value === (custom ? current : '');
        });
        return;
    }
    listSig = sig;
    list.textContent = '';
    const rows = [{ id: '', name: '일반', plan: [] }, ...books];
    rows.forEach((book) => {
        const line = document.createElement('p');
        line.className = 'desk-book-line';
        const radio = document.createElement('input');
        radio.type = 'radio';
        radio.name = 'desk-martin-pick';
        radio.value = book.id;
        radio.checked = book.id === current;
        radio.addEventListener('change', () => {
            if (!radio.checked) return;
            if (!book.id) choose(false, '', []);
            else choose(true, book.id, book.plan);
        });
        const name = document.createElement('span');
        name.textContent = book.name;
        line.append(radio, name);
        if (book.id) {
            const edit = document.createElement('button');
            edit.type = 'button';
            edit.textContent = '고치기';
            edit.addEventListener('click', () => openPop(book));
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
                    patch.martinPlan = [];
                }
                sendDesk(patch);
            });
            line.append(edit, del);
        }
        list.appendChild(line);
    });
}

export function bindMartin(send, getDesk) {
    sendDesk = send;
    readDesk = getDesk;
    paintMartin(readDesk() || { martinBooks: [], martinCustom: false, martinBookId: '' });
    const add = document.getElementById('desk-martin-new');
    if (add) add.addEventListener('click', () => openPop(null));
    const close = document.getElementById('desk-martin-close');
    if (close) close.addEventListener('click', closePop);
    const save = document.getElementById('desk-martin-save');
    if (save) save.addEventListener('click', () => {
        const state = readDesk() || {};
        const nameEl = document.getElementById('desk-martin-name');
        const planBox = document.getElementById('desk-martin-plan');
        const help = document.getElementById('desk-martin-pop-help');
        if (!planBox) return;
        const plan = planOf(planBox);
        if (!plan.some((n) => n >= 5000)) {
            if (help) help.textContent = '금액을 먼저 적으세요.';
            return;
        }
        const books = copyBooks(state.martinBooks);
        const typed = nameEl ? nameEl.value.trim().slice(0, 20) : '';
        const name = typed || `마틴 ${books.length + 1}`;
        if (books.some((book) => book.name === name && book.id !== editId)) {
            if (help) help.textContent = '같은 이름이 있습니다.';
            return;
        }
        let book = editId ? books.find((item) => item.id === editId) : null;
        if (book) {
            book.name = name;
            book.plan = plan;
        } else {
            book = { id: `m-${Date.now()}`, name, plan };
            books.push(book);
        }
        const patch = { martinBooks: books.slice(-30) };
        if (state.martinCustom && String(state.martinBookId || '') === book.id) patch.martinPlan = plan;
        sendDesk(patch);
        closePop();
    });
}
