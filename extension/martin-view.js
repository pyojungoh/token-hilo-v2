/* 마틴 탭: 라디오로 지금 쓸 것만 고르고, 금액은 팝업 안에서만 고친다. */
let editId = '';
let listSig = '';

function bookList(saved) {
    return (Array.isArray(saved.martinBooks) ? saved.martinBooks : []).filter((book) => book && book.id && book.name);
}

function readPlan() {
    const box = document.getElementById('martin-plan');
    if (!box) return [];
    return [...box.querySelectorAll('input')].map((input) => {
        const n = Math.floor(Number(input.value));
        return Number.isFinite(n) && n >= 5000 ? n : 0;
    });
}

function fillPlan(plan) {
    const box = document.getElementById('martin-plan');
    if (!box) return;
    if (box.childElementCount !== 10) {
        box.textContent = '';
        for (let i = 0; i < 10; i += 1) {
            const label = document.createElement('label');
            label.append(document.createTextNode(i === 0 ? '처음' : `${i}번 졌을 때`));
            const input = document.createElement('input');
            input.type = 'number';
            input.min = '5000';
            input.step = '1000';
            label.appendChild(input);
            box.appendChild(label);
        }
    }
    [...box.querySelectorAll('input')].forEach((input, index) => {
        const n = Math.floor(Number(plan[index]));
        input.value = Number.isFinite(n) && n >= 5000 ? String(n) : '';
    });
}

function closePop() {
    const pop = document.getElementById('martin-pop');
    if (pop) pop.hidden = true;
    editId = '';
}

function openPop(book) {
    const pop = document.getElementById('martin-pop');
    const nameEl = document.getElementById('martin-name');
    const title = document.getElementById('martin-pop-title');
    const help = document.getElementById('martin-pop-help');
    if (!pop || !nameEl) return;
    editId = book && book.id ? String(book.id) : '';
    if (title) title.textContent = editId ? '마틴 고치기' : '새 마틴';
    nameEl.value = book && book.name ? book.name : '';
    fillPlan(book && Array.isArray(book.plan) ? book.plan : []);
    if (help) help.textContent = '';
    pop.hidden = false;
    nameEl.focus();
}

function renderMartin(saved) {
    const help = document.getElementById('martin-help');
    const list = document.getElementById('martin-books');
    if (!help || !list) return;
    const books = bookList(saved);
    const custom = !!saved.martinCustom;
    const current = custom ? String(saved.martinBookId || '') : '';
    const using = books.find((book) => book.id === current);
    if (!custom) help.textContent = '일반이 켜져 있습니다. 지면 두 배가 되고, 이기면 처음 금액으로 돌아옵니다.';
    else if (using) help.textContent = `${using.name}을 씁니다. 칸이 끝나면 멈춥니다.`;
    else help.textContent = '고른 마틴이 없습니다. 라디오로 고르세요.';
    const sig = JSON.stringify([custom, current, books.map((book) => [book.id, book.name, book.plan])]);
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
        line.className = 'day martin-line';
        const radio = document.createElement('input');
        radio.type = 'radio';
        radio.name = 'martin-pick';
        radio.value = book.id;
        radio.checked = book.id === current;
        radio.addEventListener('change', () => {
            if (!radio.checked) return;
            if (!book.id) {
                chrome.storage.local.set({ martinCustom: false, martinBookId: '', martinPlan: [] });
                return;
            }
            chrome.storage.local.set({
                martinCustom: true,
                martinBookId: book.id,
                martinPlan: Array.isArray(book.plan) ? book.plan.slice(0, 10) : [],
            });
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
            del.textContent = '지우기';
            del.addEventListener('click', () => dropBook(book.id));
            line.append(edit, del);
        }
        list.appendChild(line);
    });
}

function dropBook(id) {
    chrome.storage.local.get({ martinBooks: [], martinBookId: '' }, (saved) => {
        const books = bookList(saved).filter((book) => book.id !== id);
        const patch = { martinBooks: books };
        if (saved.martinBookId === id) {
            patch.martinCustom = false;
            patch.martinBookId = '';
            patch.martinPlan = [];
        }
        chrome.storage.local.set(patch);
    });
}

const newButton = document.getElementById('martin-new');
if (newButton) newButton.addEventListener('click', () => openPop(null));
const closeButton = document.getElementById('martin-close');
if (closeButton) closeButton.addEventListener('click', closePop);
const saveButton = document.getElementById('martin-save');
if (saveButton) saveButton.addEventListener('click', () => {
    const plan = readPlan();
    const help = document.getElementById('martin-pop-help');
    if (!plan.some((n) => n >= 5000)) {
        if (help) help.textContent = '금액을 먼저 적으세요.';
        return;
    }
    const nameEl = document.getElementById('martin-name');
    const typed = nameEl ? nameEl.value.trim().slice(0, 20) : '';
    chrome.storage.local.get({ martinBooks: [], martinBookId: '', martinCustom: false }, (saved) => {
        const books = bookList(saved);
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
        if (saved.martinCustom && saved.martinBookId === book.id) patch.martinPlan = plan;
        chrome.storage.local.set(patch);
        closePop();
    });
});
