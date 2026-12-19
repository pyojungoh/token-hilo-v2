import { moneyInput } from '../money-input.js';
// 입금·출금 표. 서버에 저장하고 합만 보여 준다.
let ledger = { rows: [], deposit: 0, withdraw: 0, net: 0 };

function won(n) {
    return `${Number(n || 0).toLocaleString('ko-KR')}원`;
}

function showToast(msg, ok = true) {
    const el = document.getElementById('cl-toast');
    if (!el) return;
    el.hidden = false;
    el.className = `pn-toast ${ok ? 'ok' : 'bad'}`;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.hidden = true; }, 2800);
}

function when(at) {
    if (!at) return '';
    const d = new Date(at * 1000);
    const mm = String(d.getMonth() + 1).padStart(2, '0');
    const dd = String(d.getDate()).padStart(2, '0');
    const hh = String(d.getHours()).padStart(2, '0');
    const mi = String(d.getMinutes()).padStart(2, '0');
    return `${mm}/${dd} ${hh}:${mi}`;
}

function paint() {
    const sum = document.getElementById('cl-sum');
    const body = document.getElementById('cl-body');
    if (sum) {
        sum.innerHTML = `<span>입금 <b class="pd-win">${won(ledger.deposit)}</b></span>
            <span>출금 <b class="pd-lose">${won(ledger.withdraw)}</b></span>
            <span>차액 <b>${won(ledger.net)}</b></span>`;
    }
    if (!body) return;
    if (!ledger.rows?.length) {
        body.innerHTML = '<tr><td colspan="4" class="muted">아직 적은 줄이 없습니다</td></tr>';
        return;
    }
    body.innerHTML = ledger.rows.map((r) => `<tr>
        <td>${when(r.at)}</td>
        <td class="${r.kind === 'in' ? 'pd-win' : 'pd-lose'}">${r.kind === 'in' ? '입금' : '출금'}</td>
        <td class="cl-amt">${won(r.amount)}</td>
        <td><span class="cl-memo">${r.memo || ''}</span>
            <button type="button" class="cl-del" data-id="${r.id}">삭제</button></td>
    </tr>`).join('');
}

async function add() {
    const kind = document.getElementById('cl-kind')?.value || 'in';
    const amount = document.getElementById('cl-amount')?.value;
    const memo = document.getElementById('cl-memo')?.value || '';
    const res = await fetch('/api/cash-ledger', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ kind, amount, memo }),
    });
    const data = await res.json();
    if (!data.ok) {
        showToast(data.error || '저장 실패', false);
        return;
    }
    ledger = data;
    const amt = document.getElementById('cl-amount');
    const memoEl = document.getElementById('cl-memo');
    if (amt) amt.value = '';
    if (memoEl) memoEl.value = '';
    paint();
    const kindLabel = data.row?.kind === 'out' ? '출금' : '입금';
    showToast(`${kindLabel} ${won(data.row?.amount)} 저장됐습니다`);
}

async function remove(id) {
    const res = await fetch(`/api/cash-ledger/${encodeURIComponent(id)}`, { method: 'DELETE' });
    const data = await res.json();
    if (!data.ok) {
        showToast(data.error || '삭제 실패', false);
        return;
    }
    ledger = data;
    paint();
    showToast('그 줄을 지웠습니다');
}

export function renderCashLedger(state) {
    if (state.cash_ledger) ledger = state.cash_ledger;
    paint();
}

export function setupCashLedger() {
    const root = document.getElementById('cash-ledger');
    if (!root || root.dataset.ready) return;
    root.dataset.ready = '1';
    moneyInput(document.getElementById('cl-amount'));
    root.addEventListener('click', (ev) => {
        const t = ev.target;
        if (t.matches?.('#cl-add') || t.closest?.('#cl-add')) {
            ev.preventDefault();
            add();
        } else if (t.matches?.('.cl-del')) {
            ev.preventDefault();
            remove(t.dataset.id);
        }
    });
    root.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' && (ev.target?.id === 'cl-amount' || ev.target?.id === 'cl-memo')) {
            ev.preventDefault();
            add();
        }
    });
}
