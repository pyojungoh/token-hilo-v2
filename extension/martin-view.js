/* 마틴 탭: 이름을 저장해 두고, 노란 이름을 지금 마틴으로 쓴다. */
function readPlan() {
    const box = document.getElementById('martin-plan');
    if (!box) return [];
    return [...box.querySelectorAll('input')].map((input) => {
        const n = Math.floor(Number(input.value));
        return Number.isFinite(n) && n >= 5000 ? n : 0;
    });
}

function bookList(saved) {
    return (Array.isArray(saved.martinBooks) ? saved.martinBooks : []).filter((book) => book && book.id && book.name);
}

function renderMartin(saved) {
    const help = document.getElementById('martin-help');
    const box = document.getElementById('martin-plan');
    const list = document.getElementById('martin-books');
    if (!help || !box || !list) return;
    const books = bookList(saved);
    const custom = !!saved.martinCustom;
    const current = custom ? String(saved.martinBookId || '') : '';
    const using = books.find((book) => book.id === current);
    if (!custom) help.textContent = '일반이 켜져 있습니다. 지면 두 배가 되고, 이기면 처음 금액으로 돌아옵니다.';
    else if (using) help.textContent = `${using.name}을 씁니다. 칸이 끝나면 멈춥니다.`;
    else help.textContent = '이 금액은 아직 이름이 없습니다. 저장하면 남습니다.';
    list.textContent = '';
    const plain = document.createElement('p');
    plain.className = 'day';
    const plainButton = document.createElement('button');
    plainButton.type = 'button';
    plainButton.textContent = '일반';
    if (!custom) plainButton.className = 'on';
    plainButton.addEventListener('click', () => {
        chrome.storage.local.set({ martinCustom: false, martinBookId: '' });
    });
    plain.appendChild(plainButton);
    list.appendChild(plain);
    books.forEach((book) => {
        const line = document.createElement('p');
        line.className = 'day';
        const open = document.createElement('button');
        open.type = 'button';
        open.textContent = book.name;
        if (book.id === current) open.className = 'on';
        open.addEventListener('click', () => {
            chrome.storage.local.set({
                martinCustom: true,
                martinBookId: book.id,
                martinPlan: Array.isArray(book.plan) ? book.plan.slice(0, 10) : [],
            });
        });
        const del = document.createElement('button');
        del.type = 'button';
        del.textContent = '지우기';
        del.addEventListener('click', () => dropBook(book.id));
        line.append(open, del);
        list.appendChild(line);
    });
    const plan = Array.isArray(saved.martinPlan) ? saved.martinPlan : [];
    if (box.childElementCount !== 10) {
        box.textContent = '';
        for (let i = 0; i < 10; i += 1) {
            const label = document.createElement('label');
            label.append(document.createTextNode(i === 0 ? '처음' : `${i}번 졌을 때`));
            const input = document.createElement('input');
            input.type = 'number';
            input.min = '5000';
            input.step = '1000';
            input.dataset.step = String(i);
            input.addEventListener('change', savePlan);
            label.appendChild(input);
            box.appendChild(label);
        }
    }
    [...box.querySelectorAll('input')].forEach((input) => {
        if (document.activeElement === input) return;
        const n = Math.floor(Number(plan[Number(input.dataset.step)]));
        input.value = Number.isFinite(n) && n >= 5000 ? String(n) : '';
    });
}

function savePlan() {
    const plan = readPlan();
    chrome.storage.local.get({ martinBooks: [], martinBookId: '', martinCustom: false }, (saved) => {
        const books = bookList(saved);
        if (saved.martinCustom && saved.martinBookId) {
            const book = books.find((item) => item.id === saved.martinBookId);
            if (book) book.plan = plan;
        }
        chrome.storage.local.set({ martinPlan: plan, martinBooks: books });
    });
}

function dropBook(id) {
    chrome.storage.local.get({ martinBooks: [], martinBookId: '' }, (saved) => {
        const books = bookList(saved).filter((book) => book.id !== id);
        const patch = { martinBooks: books };
        if (saved.martinBookId === id) {
            patch.martinCustom = false;
            patch.martinBookId = '';
        }
        chrome.storage.local.set(patch);
    });
}

const saveButton = document.getElementById('martin-save');
if (saveButton) saveButton.addEventListener('click', () => {
    const plan = readPlan();
    const help = document.getElementById('martin-help');
    if (!plan.some((n) => n >= 5000)) {
        if (help) help.textContent = '금액을 먼저 적으세요.';
        return;
    }
    const nameEl = document.getElementById('martin-name');
    const typed = nameEl ? nameEl.value.trim().slice(0, 20) : '';
    chrome.storage.local.get({ martinBooks: [] }, (saved) => {
        const books = bookList(saved);
        const name = typed || `마틴 ${books.length + 1}`;
        let book = books.find((item) => item.name === name);
        if (book) book.plan = plan;
        else book = { id: `m-${Date.now()}`, name, plan };
        const kept = books.filter((item) => item.id !== book.id);
        kept.push(book);
        chrome.storage.local.set({
            martinBooks: kept.slice(-30),
            martinBookId: book.id,
            martinCustom: true,
            martinPlan: plan,
        });
        if (nameEl) nameEl.value = '';
    });
});
