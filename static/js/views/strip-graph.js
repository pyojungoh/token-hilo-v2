// 블록 그래프 공통: 맨 왼쪽 = 최신. 같은 값이 이어지면 세로로 쌓고, 열 아래에 개수.
// 값이 없는 회차(조커 등)는 칸으로 세지 않고, 앞뒤가 같으면 그 열을 그대로 잇는다.
// 회차 기록이 빠진 곳만 열을 끊고 점선으로 표시.

export function columns(items) {
    const cols = [];
    let prevG = null;
    items.forEach((f) => {
        if (prevG !== null && prevG - f.g > 1) {
            cols.push({ gap: prevG - f.g - 1, from: f.g + 1, to: prevG - 1 });
        }
        prevG = f.g;
        if (f.v == null) return;
        const last = cols[cols.length - 1];
        if (last && !last.gap && last.v === f.v) last.games.push(f.g);
        else cols.push({ v: f.v, games: [f.g] });
    });
    return cols;
}

export function colHtml(c, i, style, subOf = null) {
    if (c.gap) return `<div class="jk-gap" title="${c.from}~${c.to} 회차 기록 없음 (${c.gap}회)"></div>`;
    const meta = style[c.v] || { cls: '', text: String(c.v) };
    const blocks = c.games
        .map((g) => {
            // subOf: 칸마다 작은 표시(카드 그래프에서는 그 카드의 정/꺽)
            const sub = subOf ? subOf(g) : null;
            if (sub) return `<span class="jk-b ${meta.cls} has-sub ${sub.cls}" title="${g}회차 ${sub.text}">${sub.text}</span>`;
            return `<span class="jk-b ${meta.cls}" title="${g}회차">${subOf ? '' : meta.text}</span>`;
        })
        .join('');
    return `<div class="jk-col${i === 0 ? ' newest' : ''}">${blocks}<span class="jk-num">${c.games.length}</span></div>`;
}

export function fillStrip(el, items, style, subOf = null) {
    if (!el) return 0;
    if (!items.length) {
        el.innerHTML = '<p class="muted">결과가 더 모이면 표시됩니다</p>';
        return 0;
    }
    const cols = columns(items);
    el.innerHTML = `<div class="jk-inner">${cols.map((c, i) => colHtml(c, i, style, subOf)).join('')}</div>`;
    anchorBottomLeft(el);
    return cols.filter((c) => !c.gap).length;
}

// 그릴 때마다 맨 왼쪽(최신)·맨 아래(열 밑 개수)가 먼저 보이게 스크롤을 맞춘다.
// 긴 줄이 상자보다 높으면 위가 아니라 바닥이 보여야 흐름을 읽기 쉽다.
export function anchorBottomLeft(el) {
    if (!el) return;
    const go = () => {
        el.scrollLeft = 0;
        el.scrollTop = el.scrollHeight;
    };
    go();
    requestAnimationFrame(go);
}
