// [사용자 요청 2026-12-22] 모바일 화면 글자를 코인 채굴 말투로 바꿔 보여 준다 (밖에서 봐도 채굴 화면처럼)
// 화면 글자만 바꾼다: 서버·배팅·설정 값과 기능은 그대로. 메뉴 > SETTINGS 의 "채굴 화면" 버튼으로 끄고 켠다.
// 바꾼 결과에 원래 단어가 다시 생기지 않게 짜여 있어서(예: 패 → 실패 는 앞 글자가 한글이면 안 바꿈) 여러 번 돌려도 같다.
const KEY = 'mining-words';
const SKIP = new Set(['SCRIPT', 'STYLE', 'TEXTAREA', 'INPUT']);  // 고르기 칸 글자(option)는 보이는 글자만 바뀜 · 값은 그대로

// 순서가 중요: 긴 말부터
const RULES = [
    // 분석기 종류·교체
    [/연패 분석기/g, '실패형 채굴기'], [/퐁당 분석기/g, '교차형 채굴기'], [/정상 분석기/g, '기본형 채굴기'],
    [/연패 교체/g, '실패형 교체'], [/퐁당 교체/g, '교차형 교체'], [/정상 교체/g, '기본형 교체'],
    [/분석기/g, '채굴기'],
    // 배팅 → 채굴
    [/줄 역배팅/g, '추세 역채굴'], [/역배팅/g, '역채굴'], [/배팅|베팅/g, '채굴'],
    // 이김·짐 → 성공·실패
    [/(\d+)\s*연승/g, '$1연속 성공'], [/(\d+)\s*연패/g, '$1연속 실패'], [/연승/g, '연속 성공'], [/연패/g, '연속 실패'],
    [/(\d+)\s*\/\s*(\d+)\s*승/g, '$1/$2 성공'], [/(\d+)승/g, '$1성공'], [/(\d+)패/g, '$1실패'],
    [/승률/g, '성공률'],
    [/(^|[^가-힣])승(?=[^가-힣]|$)/g, '$1성공'], [/(^|[^가-힣])패(?=[^가-힣]|$)/g, '$1실패'],
    [/이겼어요/g, '성공했어요'], [/졌어요/g, '실패했어요'], [/이김/g, '성공'], [/졌다/g, '실패'],
    [/보유가 안 맞음/g, '잔고가 다름'], [/안\s?맞음/g, '실패 중'], [/잘\s?맞음/g, '성공 중'],   // [2026-12-28] '안 맞음'이 '안 성공'으로 바뀌던 것
    [/맞으면/g, '성공하면'], [/맞음/g, '성공'], [/틀림/g, '실패'],
    [/이기면/g, '성공하면'], [/(^|[^가-힣])지면/g, '$1실패하면'],
    // 모드·단계·신호
    [/리시버/g, '역방향'], [/정상/g, '정방향'], [/마틴/g, '부스트'], [/픽/g, '신호'],
    [/쉬는 /g, '대기 '], [/쉬고/g, '대기 후'], [/쉬다가/g, '대기하다가'], [/쉼/g, '대기'],
    // 회차·판·장 → 블록
    [/회차/g, '블록'], [/(\d{3,})회/g, '$1블록'], [/OX\s?판/g, '채굴 기록판'],
    [/(\d+)\s*판/g, '$1블록'], [/^(판|장)(?=[^가-힣]|$|은|는|이|을|만|씩|마다|까지|동안|부터|째|에서|에)/, '블록'], [/이번 판/g, '이번 블록'], [/(^|\s)판(?=[\s·,)]|$)/g, '$1블록'], [/판 수/g, '블록 수'], [/(\d+)\s*장/g, '$1블록'],
    [/판흐름/g, '블록 흐름'], [/긴줄/g, '긴추세'], [/짧은줄/g, '짧은추세'], [/정\/꺽 그래프/g, '유지/전환 그래프'], [/롤링/g, '누적 채굴량'],
    [/(\d+)줄/g, '$1블록 추세'],
    [/(^|[\s(·])줄(?=[\s·,)×이을은만의]|$)/g, '$1추세'],
    [/퐁당/g, '교차'], [/조커/g, 'STALE'], [/\bJOKER\b/g, 'STALE'], [/\bJK\b/g, 'ST'], [/사망|전멸/g, '다운'],   // [2027-01-02 사용자] 조커라는 말은 화면에 안 나오게 — STALE
    // 돈
    [/손익/g, '수익'], [/손실/g, '소모'], [/충전금액/g, '충전량'], [/금액/g, '투입량'],
    [/입금/g, '충전'], [/환전/g, '출금'], [/보유/g, '잔고'], [/따면/g, '채굴하면'], [/잃으면/g, '소모되면'], [/본전/g, '원금'],
    [/쪽지/g, '알림'], [/게임/g, '채굴'], [/카드/g, '해시'],
    // 색 이름 → 광석 이름 (빨강 = 루비, 검정 = 오닉스) · 색은 그대로
    [/빨강|빨간/g, '루비'], [/검정|검은/g, '오닉스'], [/\bRED\b/g, 'RUBY'], [/\bBLACK\b/g, 'ONYX'],
    // 영어 라벨
    [/Serch Advisor/g, 'Serch Mining'], [/\bpick\b/gi, (m) => (m === m.toUpperCase() ? 'SIGNAL' : 'signal')], [/\bOX BOARD\b/g, 'MINING LOG'],
    [/\bSTAKE\b/g, 'POWER'], [/\bANALYZER\b/g, 'MINER'], [/\bSTOP ON WIN\b/g, 'STOP ON HIT'], [/\bWIN-RATE\b/g, 'HASH-RATE'],
    [/\bCARD FLOW\b/g, 'HASH FLOW'], [/\bMATCH FLOW\b/g, 'POOL FLOW'], [/\bREST\b/g, 'IDLE'], [/\bWIN\b/g, 'HIT'],
    [/\bLOSE\b/g, 'MISS'], [/\bDEAD\b/g, 'DOWN'], [/\bROUND\b/g, 'BLOCK'],
    // 받침 없는 말로 바뀐 뒤 조사 맞추기 (예: 픽이 → 신호이 → 신호가, 리시버로 → 역방향로 → 역방향으로)
    [/(신호|대기|교차|부스트|추세)이에요/g, '$1예요'], [/(신호|대기|교차|부스트|추세)이라/g, '$1라'],
    [/(신호|대기|교차|부스트|추세)이(?![가-힣])/g, '$1가'], [/(신호|대기|교차|부스트|추세)을/g, '$1를'],
    [/(신호|대기|교차|부스트|추세)은/g, '$1는'], [/(신호|대기|교차|부스트|추세)으로/g, '$1로'],
    [/(역방향|정방향)로/g, '$1으로'], [/\bOX\b/g, '기록'],
];

export function miningOn() {
    try { return localStorage.getItem(KEY) !== '0'; } catch (e) { return true; }
}

export function convertWords(text) {
    if (!text) return text;
    let s = text;
    for (const [re, to] of RULES) s = s.replace(re, to);
    return s;
}

const skipEl = (el) => !el || SKIP.has(el.tagName) || el.closest('[data-keep-word]');

function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) {
        if (skipEl(root.parentElement)) return;
        const t = root.nodeValue;
        const next = convertWords(t);
        if (next !== t) root.nodeValue = next;
        return;
    }
    if (root.nodeType !== 1 || skipEl(root)) return;
    for (const a of ['title', 'placeholder', 'aria-label', 'data-tip']) {   // data-tip = 연습기 OX 칸을 눌렀을 때 뜨는 글
        root.querySelectorAll?.(`[${a}]`).forEach((el) => {
            const v = el.getAttribute(a);
            const nv = convertWords(v);
            if (nv !== v) el.setAttribute(a, nv);
        });
    }
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
        acceptNode: (n) => (skipEl(n.parentElement) ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
    });
    const nodes = [];
    while (tw.nextNode()) nodes.push(tw.currentNode);
    for (const n of nodes) {
        const t = n.nodeValue;
        const next = convertWords(t);
        if (next !== t) n.nodeValue = next;
    }
}

function initToggle() {
    const btn = document.getElementById('mining-toggle');
    if (!btn) return;
    const paint = () => { btn.textContent = miningOn() ? '채굴 화면 켜짐' : '채굴 화면 꺼짐'; btn.classList.toggle('on', miningOn()); };
    paint();
    btn.addEventListener('click', () => {
        try { localStorage.setItem(KEY, miningOn() ? '0' : '1'); } catch (e) { /* 저장 못 해도 이번만 */ }
        location.reload();
    });
}

export function startMiningWords(root = document.body) {
    initToggle();
    if (!root || !miningOn()) return;
    document.body.classList.add('mining');   // CSS 로 쓰는 라벨(MY PICK 등)도 바꿈
    document.title = convertWords(document.title);
    walk(root);
    new MutationObserver((list) => {
        for (const m of list) {
            if (m.type === 'characterData') walk(m.target);
            else m.addedNodes.forEach((n) => walk(n));
        }
    }).observe(root, { childList: true, subtree: true, characterData: true });
}
