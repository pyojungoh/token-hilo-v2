// 금액 칸: 천 단위 콤마로 보여 주고, +5천 / +1만 / +10만 / 지움 버튼을 붙인다.
// 기존 코드는 그대로 input.value 를 읽고 쓴다 — value 는 콤마 없는 숫자만 돌려준다.
const proto = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
const STEPS = [[5000, '+5천'], [10000, '+1만'], [100000, '+10만']];

const digits = (s) => String(s == null ? '' : s).replace(/[^\d]/g, '');
const comma = (s) => { const d = digits(s).replace(/^0+(?=\d)/, ''); return d ? Number(d).toLocaleString('ko-KR') : ''; };

export function commaWon(text) {
    // 문장 속 '5000원' → '5,000원'
    return String(text || '').replace(/(\d{4,})(?=\s*원)/g, (m) => Number(m).toLocaleString('ko-KR'));
}

export function moneyInput(input, { buttons = true } = {}) {
    if (!input || input.dataset.money) return input;
    input.dataset.money = '1';
    input.type = 'text';
    input.inputMode = 'numeric';
    input.autocomplete = 'off';
    Object.defineProperty(input, 'value', {
        configurable: true,
        get() { return digits(proto.get.call(this)); },
        set(v) { proto.set.call(this, comma(v)); },
    });
    proto.set.call(input, comma(proto.get.call(input)));
    input.addEventListener('input', () => {
        const raw = proto.get.call(input);
        const pos = input.selectionStart == null ? raw.length : input.selectionStart;
        const before = digits(raw.slice(0, pos)).length;   // 커서 앞 숫자 개수
        const next = comma(raw);
        proto.set.call(input, next);
        let i = 0; let seen = 0;
        while (i < next.length && seen < before) { if (/\d/.test(next[i])) seen += 1; i += 1; }
        try { input.setSelectionRange(i, i); } catch (e) { /* 무시 */ }
    });
    if (buttons) {
        const row = document.createElement('span');
        row.className = 'money-btns';
        const add = (n) => {
            input.value = n === 0 ? '' : String((Math.floor(Number(input.value)) || 0) + n);
            input.dispatchEvent(new Event('input', { bubbles: true }));
            input.dispatchEvent(new Event('change', { bubbles: true }));
        };
        STEPS.forEach(([n, label]) => {
            const b = document.createElement('button');
            b.type = 'button';
            b.textContent = label;
            b.addEventListener('click', (e) => { e.preventDefault(); add(n); });
            row.appendChild(b);
        });
        const c = document.createElement('button');
        c.type = 'button';
        c.className = 'clr';
        c.textContent = '지움';
        c.addEventListener('click', (e) => { e.preventDefault(); add(0); });
        row.appendChild(c);
        input.insertAdjacentElement('afterend', row);
    }
    return input;
}
