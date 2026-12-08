// 내가 적은 그림: 왼쪽=최신 숫자 → 오늘·최근 이어짐/꺾임 → 반영/삭제
let lastLookup = null;
let localNotes = [];

function sideLabel(side) {
    return side === 'same' ? '이어짐' : side === 'flip' ? '꺾임' : '-';
}

function showToast(msg, ok = true) {
    const el = document.getElementById('pn-toast');
    if (!el) return;
    el.hidden = false;
    el.className = `pn-toast ${ok ? 'ok' : 'bad'}`;
    el.textContent = msg;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => { el.hidden = true; }, 2800);
}

function packHtml(title, pack) {
    if (!pack) return '';
    const sug = pack.suggest ? ` · 많은 쪽 <b>${sideLabel(pack.suggest)}</b>` : '';
    return `<div class="pn-pack"><b>${title}</b>
        <span>이어짐 ${pack.continue} · 꺾임 ${pack.stop} (합 ${pack.n})${sug}</span></div>`;
}

function notesHtml(notes) {
    if (!notes?.length) return '<p class="muted small">저장한 그림 없음</p>';
    return `<ul class="pn-list">${notes.map((n) => `<li>
        <div class="pn-item">
            <div class="pn-item-head"><b class="pn-text">${n.text}</b><span>${sideLabel(n.side)}</span></div>
            ${n.why ? `<small class="muted pn-why">${n.why}</small>` : ''}
        </div>
        <button type="button" class="pn-del" data-text="${n.text}">삭제</button>
    </li>`).join('')}</ul>`;
}

function renderResult(data) {
    const el = document.getElementById('pn-result');
    if (!el) return;
    if (!data?.ok) {
        el.innerHTML = `<p class="pd-lose">${data?.error || '검색 실패'}</p>`;
        return;
    }
    lastLookup = data;
    const sug = data.suggest;
    el.innerHTML = `<div class="pn-found">
        <div class="pn-title">그림 <b>${data.text}</b> <small>왼쪽=최신</small></div>
        ${packHtml('오늘', data.today)}
        ${packHtml(`최근 ${data.recent_n}장`, data.recent)}
        <div class="pn-actions">
            <button type="button" class="btn primary pn-save" data-side="same" ${sug === 'flip' ? '' : ''}>이어짐으로 반영</button>
            <button type="button" class="btn pn-save" data-side="flip">꺾임으로 반영</button>
        </div>
        ${sug ? `<p class="muted small">추천: ${sideLabel(sug)}</p>` : '<p class="muted small">표본이 아직 기울지 않았습니다. 그래도 고를 수 있습니다.</p>'}
    </div>`;
}

async function lookup() {
    const input = document.getElementById('pn-input');
    const text = (input?.value || '').trim();
    const el = document.getElementById('pn-result');
    if (el) el.innerHTML = '<p class="muted">세는 중…</p>';
    try {
        const res = await fetch('/api/picture-notes/lookup', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text }),
        });
        renderResult(await res.json());
    } catch (e) {
        if (el) el.innerHTML = '<p class="pd-lose">검색에 실패했습니다</p>';
    }
}

async function save(side) {
    const text = lastLookup?.text || document.getElementById('pn-input')?.value;
    const why = lastLookup
        ? `오늘 이어짐 ${lastLookup.today?.continue || 0}·꺾임 ${lastLookup.today?.stop || 0}, 최근 이어짐 ${lastLookup.recent?.continue || 0}·꺾임 ${lastLookup.recent?.stop || 0}`
        : '';
    const res = await fetch('/api/picture-notes', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, side, why }),
    });
    const data = await res.json();
    if (!data.ok) {
        showToast(data.error || '저장 실패', false);
        return;
    }
    localNotes = data.notes || [];
    paintSaved();
    const label = data.note?.text || text;
    showToast(`${label} · ${sideLabel(side)} 반영 저장됐습니다`);
}

async function remove(text) {
    const res = await fetch(`/api/picture-notes/${encodeURIComponent(text)}`, { method: 'DELETE' });
    const data = await res.json();
    if (!data.ok) {
        showToast(data.error || '삭제 실패', false);
        return;
    }
    localNotes = data.notes || [];
    paintSaved();
    showToast(`${text} 메모를 지웠습니다`);
}

function paintSaved() {
    const saved = document.getElementById('pn-saved');
    if (saved) saved.innerHTML = notesHtml(localNotes);
}

async function refreshSaved() {
    try {
        const res = await fetch('/api/picture-notes');
        const data = await res.json();
        if (Array.isArray(data.notes)) {
            localNotes = data.notes;
            paintSaved();
        }
    } catch (_) { /* 목록은 다음 스냅샷에서 다시 맞춘다 */ }
}

export function renderPictureNotes(state) {
    const root = document.getElementById('picture-notes');
    if (!root) return;
    if (Array.isArray(state.picture_notes?.notes)) localNotes = state.picture_notes.notes;
    paintSaved();
}

function openModal() {
    const modal = document.getElementById('pn-modal');
    if (!modal) return;
    modal.hidden = false;
    paintSaved();
    refreshSaved();
    document.getElementById('pn-input')?.focus();
}

function closeModal() {
    const modal = document.getElementById('pn-modal');
    if (modal) modal.hidden = true;
}

export function setupPictureNotes() {
    const root = document.getElementById('picture-notes');
    const modal = document.getElementById('pn-modal');
    if (!root || root.dataset.ready) return;
    root.dataset.ready = '1';

    document.getElementById('pn-open')?.addEventListener('click', (ev) => {
        ev.preventDefault();
        openModal();
    });
    document.getElementById('pn-close')?.addEventListener('click', (ev) => {
        ev.preventDefault();
        closeModal();
    });
    modal?.addEventListener('click', (ev) => {
        if (ev.target === modal) closeModal();
    });
    document.addEventListener('keydown', (ev) => {
        if (ev.key === 'Escape' && modal && !modal.hidden) closeModal();
    });

    root.addEventListener('click', (ev) => {
        const t = ev.target;
        if (t.matches?.('#pn-lookup') || t.closest?.('#pn-lookup')) {
            ev.preventDefault();
            lookup();
        } else if (t.matches?.('.pn-save')) {
            ev.preventDefault();
            save(t.dataset.side);
        } else if (t.matches?.('.pn-del')) {
            ev.preventDefault();
            remove(t.dataset.text);
        }
    });
    root.addEventListener('keydown', (ev) => {
        if (ev.key === 'Enter' && ev.target?.id === 'pn-input') {
            ev.preventDefault();
            lookup();
        }
    });
}
