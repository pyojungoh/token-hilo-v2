// 예측 화면들이 같이 쓰는 표시 도우미
export const COLOR_TEXT = { RED: '레드', BLACK: '블랙', JOKER: '조커' };
export const COLOR_CLASS = { RED: 'v-red', BLACK: 'v-black', JOKER: 'v-joker' };
export const pct = (r) => (r == null ? '-' : `${(r * 100).toFixed(1)}%`);

export function streakText(s) {
    if (!s.current.kind) return '-';
    return `${s.current.length}${s.current.kind === 'win' ? '연승' : '연패'}`;
}

export function colorChip(color, big = false) {
    if (!color) return '<span class="pd-color none">보류</span>';
    return `<span class="pd-color ${COLOR_CLASS[color]} ${big ? 'big' : ''}">${COLOR_TEXT[color]}</span>`;
}

export function esc(text) {
    return String(text ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
}

export function analyzerLabels(p) {
    return Object.fromEntries(p.analyzers.map((a) => [a.name, a.label]));
}
