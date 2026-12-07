// 정/꺽 그래프 (서버 보관 기록). 맨 왼쪽 열 = 최신. 같은 결과가 이어지면 세로로 쌓고(한 열 = 한 구간), 열 아래에 개수.
// 조커와, 15회 전이 조커라 정/꺽이 없는 회차는 칸으로 세지 않는다. 앞뒤가 정이면 그 열을 그대로 잇는다.
// 회차 기록이 빠진 곳만 열을 끊고 점선으로 표시.
function columns(items) {
    const cols = [];
    let prevG = null;
    items.forEach((f) => {
        if (prevG !== null && prevG - f.g > 1) cols.push({ gap: prevG - f.g - 1, from: f.g + 1, to: prevG - 1 });
        prevG = f.g;
        if (f.m !== true && f.m !== false) return;
        const last = cols[cols.length - 1];
        if (last && !last.gap && last.m === f.m) last.games.push(f.g);
        else cols.push({ m: f.m, games: [f.g] });
    });
    return cols;
}

function colHtml(c, i) {
    if (c.gap) return `<div class="jk-gap" title="${c.from}~${c.to} 회차 기록 없음 (${c.gap}회)"></div>`;
    const kind = c.m ? 'jung' : 'kkeok';
    const text = c.m ? '정' : '꺽';
    const blocks = c.games.map((g) => `<span class="jk-b ${kind}" title="${g}회차">${text}</span>`).join('');
    return `<div class="jk-col${i === 0 ? ' newest' : ''}">${blocks}<span class="jk-num">${c.games.length}</span></div>`;
}

export function renderMatchStrip(state) {
    const items = state.flow || [];
    const el = document.getElementById('match-strip');
    if (!items.length) {
        el.innerHTML = '<p class="muted">결과가 16회차 이상 모이면 표시됩니다</p>';
        return;
    }
    const cols = columns(items);
    el.innerHTML = `<div class="jk-inner">${cols.map(colHtml).join('')}</div>`;
    const jung = items.filter((f) => f.m === true).length;
    const kkeok = items.filter((f) => f.m === false).length;
    document.getElementById('flow-count').textContent = `${cols.filter((c) => !c.gap).length}열 · 보관 ${state.history_count}회차`;
    document.getElementById('flow-total').innerHTML = `<span class="jung-text">정 ${jung}</span> · <span class="kkeok-text">꺽 ${kkeok}</span> · 열 아래 숫자 = 그 구간 개수 · 맨 왼쪽 = 최신 · 조커는 빼고 앞뒤가 같으면 이어짐`;
}
