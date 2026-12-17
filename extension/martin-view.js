/* 마틴 탭: 두 배로 갈지, 연패마다 적은 금액으로 갈지. */
function renderMartin(saved) {
    const help = document.getElementById('martin-help');
    const box = document.getElementById('martin-plan');
    const sw = document.getElementById('martin-custom');
    if (!help || !box || !sw) return;
    const custom = !!saved.martinCustom;
    sw.querySelector('[data-on="0"]').classList.toggle('on', !custom);
    sw.querySelector('[data-on="1"]').classList.toggle('on', custom);
    help.textContent = custom
        ? '적힌 금액을 위에서부터 씁니다. 칸이 끝나면 멈춥니다.'
        : '지면 두 배가 됩니다. 이기면 처음 금액으로 돌아옵니다.';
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
    const box = document.getElementById('martin-plan');
    const plan = [...box.querySelectorAll('input')].map((input) => {
        const n = Math.floor(Number(input.value));
        return Number.isFinite(n) && n >= 5000 ? n : 0;
    });
    chrome.storage.local.set({ martinPlan: plan });
}

const martinSwitch = document.getElementById('martin-custom');
if (martinSwitch) martinSwitch.addEventListener('click', (event) => {
    const button = event.target.closest('[data-on]');
    if (!button) return;
    const on = button.getAttribute('data-on') === '1';
    if (!on) {
        chrome.storage.local.set({ martinCustom: false });
        return;
    }
    chrome.storage.local.get({ betAmount: 10000, martinPlan: [] }, (saved) => {
        const plan = Array.isArray(saved.martinPlan) ? saved.martinPlan : [];
        const filled = plan.some((n) => Math.floor(Number(n)) >= 5000);
        const patch = { martinCustom: true };
        if (!filled) {
            const base = Math.max(5000, Math.floor(Number(saved.betAmount) || 10000));
            patch.martinPlan = Array.from({ length: 10 }, (_, i) => {
                const amount = base * (2 ** i);
                return Number.isSafeInteger(amount) && amount <= 50000000 ? amount : 0;
            });
        }
        chrome.storage.local.set(patch);
    });
});
