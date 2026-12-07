// 그림 반복 (서버 계산). 그림은 옛날 → 최근 순서로 왼쪽에서 오른쪽, 마지막 칸 = 지금 진행 중.
const CLS = { RED: 'v-red', BLACK: 'v-black' };
const NAME = { RED: '레드', BLACK: '블랙' };
const FLIP = { RED: 'BLACK', BLACK: 'RED' };

function drawHtml(draw, openLast = false) {
    return draw.map((r, i) => {
        const open = openLast && i === draw.length - 1;
        const dots = Array.from({ length: r.length }, () => `<i class="pic-dot ${CLS[r.value]}"></i>`).join('');
        return `<span class="pic-run ${open ? 'open' : ''}" title="${NAME[r.value]} ${r.length}개${open ? ' (진행 중)' : ''}">${dots}</span>`;
    }).join('');
}

function nextText(next, cur) {
    if (!cur) return '';
    return next > cur.length ? `→ ${next}개까지 이어짐` : `→ ${next}개에서 꺾임`;
}

function pickHtml(p) {
    if (!p.pick || !p.current) return '<span class="pd-color none">보류</span>';
    const c = p.pick === 'same' ? p.current.value : FLIP[p.current.value];
    return `<span class="pp-pick ${CLS[c]}">${NAME[c]}</span>
        <span class="muted">(${p.pick === 'same' ? '같은 색 이어짐' : '색 바뀜'})</span>`;
}

export function renderPictures(state) {
    const el = document.getElementById('pictures');
    const p = state.pictures;
    if (!p || !p.current) { el.innerHTML = '<p class="muted">데이터 모으는 중</p>'; return; }
    const m = p.match;
    const examples = m ? m.examples.map((e) => `<div class="pic-ex">
            <span class="pic-draw">${drawHtml(e.draw)}</span>
            <span class="pic-next ${e.next > p.current.length ? 'pd-win' : 'pd-lose'}">${nextText(e.next, p.current)}</span>
            <small class="muted">${String(e.start).slice(-3)}~${String(e.end).slice(-3)}회</small></div>`).join('') : '';
    const lib = p.library.length ? p.library.map((s) => `<div class="pic-lib">
            <span class="pic-draw">${drawHtml(s.draw)}</span><b>${s.count}번</b><small class="muted">${s.text}</small></div>`).join('')
        : '<span class="muted">아직 두 번 이상 나온 그림 없음</span>';
    el.innerHTML = `<div class="ri-grid">
        <div class="pp-block">
            <h3>지금 그림 <small>최근 ${p.window}판에서 찾음</small></h3>
            <div class="pic-draw big">${drawHtml(p.now, true)}</div>
            <div class="pp-now">다음 → ${pickHtml(p)}</div>
            <div class="muted small">${m ? `같은 그림 [${m.text}] 이(가) 최근 ${m.longer + m.stop}번 나왔고, 그 뒤 지금 길이(${p.current.length}개)에서
                이어진 게 ${m.longer}번 · 꺾인 게 ${m.stop}번` : p.why}</div>
            ${m ? `<div class="caption">같은 그림이 나왔던 곳 (최신 먼저)</div>${examples}` : ''}
        </div>
        <div class="pp-block">
            <h3>최근 자주 나온 그림 <small>구간 ${p.lib_k}개 단위</small></h3>
            ${lib}
        </div></div>`;
}
