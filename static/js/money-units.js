// [사용자 규칙] 모바일 화면의 금액은 'C'(코인) 단위로만 보여 준다: 10,000원 = 1C (5,000원 = 0.5C, 100원 = 0.01C)
// 서버·배팅·입력칸 값은 그대로 원 단위. 화면 글자만 바꾼다.
const SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'INPUT', 'SELECT', 'OPTION']);

export function toSi(won) {
    const n = Number(won) || 0;
    const v = Math.round((n / 10000) * 10000) / 10000; // 소수 넷째 자리까지 (1원 = 0.0001C)
    return `${v.toLocaleString('ko-KR', { maximumFractionDigits: 4 })}C`;
}

const num = (s) => Number(String(s).replace(/,/g, ''));
// 12,345원 / 1,000원 / 15만원 / 15만 원 / 5천원 / 1만5천원
const RE = /(\d[\d,]*)\s*만\s*(?:(\d+)\s*천)?\s*원|(\d[\d,]*)\s*천\s*원|(\d[\d,]*(?:\.\d+)?)\s*원/g;

export function convertText(text) {
    if (!text || text.indexOf('원') < 0) return text;
    return text.replace(RE, (m, man, manCheon, cheon, plain) => {
        if (man !== undefined) return toSi(num(man) * 10000 + (manCheon ? num(manCheon) * 1000 : 0));
        if (cheon !== undefined) return toSi(num(cheon) * 1000);
        return toSi(num(plain));
    });
}

function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) {
        const t = root.nodeValue;
        const next = convertText(t);
        if (next !== t) root.nodeValue = next;
        return;
    }
    if (root.nodeType !== 1 || SKIP.has(root.tagName) || root.closest?.('[data-keep-won]')) return;
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
        acceptNode: (n) => (n.parentElement && (SKIP.has(n.parentElement.tagName) || n.parentElement.closest('[data-keep-won]'))
            ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
    });
    const nodes = [];
    while (tw.nextNode()) nodes.push(tw.currentNode);
    for (const n of nodes) {
        const t = n.nodeValue;
        const next = convertText(t);
        if (next !== t) n.nodeValue = next;
    }
}

export function startMoneyUnits(root = document.body) {
    if (!root) return;
    walk(root);
    new MutationObserver((list) => {
        for (const m of list) {
            if (m.type === 'characterData') walk(m.target);
            else m.addedNodes.forEach((n) => walk(n));
        }
    }).observe(root, { childList: true, subtree: true, characterData: true });
}
