// [사용자 요청] 메뉴 > 규칙: 하는 일 기준 5개 그룹 + 추천 카드 + 문장형 숫자 + 숫자 입력 시트
// 서버 값: state.prediction.ox_panels.rules (켜기/끄기·숫자), sentry, chop_rest
const ICON = {
    auto: '<path d="M21 12a9 9 0 1 1-3-6.7"></path><path d="M21 4v5h-5"></path>',
    flip: '<path d="M7 7h11l-3-3"></path><path d="M17 17H6l3 3"></path>',
    rest: '<path d="M9 5v14"></path><path d="M15 5v14"></path>',
    pick: '<path d="M4 6h16"></path><path d="M4 12h10"></path><path d="M4 18h6"></path>',
    adv: '<circle cx="12" cy="12" r="3"></circle><path d="M12 2v3M12 19v3M2 12h3M19 12h3"></path>',
};
const GROUPS = [
    { id: 'auto', title: '자동 운전', color: '#00e5ff', items: [
        { key: 'c_timed_swap', name: '분석기 자동 교체', short: '자동 교체', sent: '마지막 교체에서 {timed_swap_min}분마다\n흐름 보고 정상·연패·퐁당 중 고름' },
        { key: 'c_martin_rest', name: '마틴 중 연패면 잠깐 쉼', short: '마틴 쉼', sent: '마틴이 {martin_rest_k}연패까지 가면 쉬다가\n가상 {martin_rest_win}승(최대 {martin_rest_n}판)이면 같은 마틴을 이어서' },
        { key: 'c_warmup_norm', name: '정상 교체 직후 쉼', short: '교체 후 쉼', sent: '정상 분석기로 바뀐 뒤 {c_warmup_norm_n}판은 쉬고 흐름을 봄\n(자동 교체 포함 · 약 5분)' },
        { key: 'c_one_flow', name: '분석기 한 흐름으로', short: '한 흐름', sent: '화살표 쓸 때 정상 분석기는 같은 색을 많이 내는 것끼리\n(연패 적은 순위 상위 15개 안에서 · 자동 교체도)' },
        { key: 'c_swap_martin_wait', name: '마틴 중엔 교체 미룸', short: '마틴 중 미룸', sent: '자동 교체 때가 돼도 마틴 진행 중이면 미룸\n마틴 끝나면 바로 교체' },
        { key: 'c_timed_keep', name: '잘 되면 교체 미룸', short: '잘 되면 미룸', sent: '최근 30번 최장 {timed_keep_max}연패 이하 · 사망 없으면 미룸\n나빠지면 그때 바로 교체' },
        { key: 'r_flip_swap', name: '사망 많으면 바로 교체', short: '사망 교체', sent: '사망 {flip_swap_n}개면 바로 추천대로 교체' },
        { key: 'r_flip_auto', name: '조합 % 자동 조정', short: '조합 % 자동', sent: '확실히 나을 때만 바꾸고\n바꾸면 {flip_auto_hold}분 유지' },
    ] },
    // [사용자 요청 2026-12-22] 전환 방식마다 그 방식에 딸린 것만 아래로 (화살표 / 조합 % / 모양 / 리시버일 때 공통)
    { id: 'flip', title: '리시버 전환', color: '#b46bff', master: 'r_flip', flipCard: true,
      sections: [
        { head: 'r_arrow', note: '먼저 씀 · 켜져 있으면 아래 모양·조합 % 전환은 쉬어요', kids: [] },
        { head: 'r_shape', note: '화살표가 꺼져 있을 때만 씀', kids: [] },
        { head: 'r_flip', title: '조합 % 전환 (예전 방식)', note: '화살표·모양 전환이 다 꺼져 있을 때만 씀', card: true, kids: ['r_flip_line'] },
        { title: '전환 공통 · 리시버일 때', kids: ['r_flip_shake', 'r_lose_recv', 'r_pong_rest', 'r_bet21', 'r_bet_all_same', 'r_off_reset'] },
      ],
      items: [
        { key: 'r_arrow', name: '조합 화살표 전환 (정상 분석기)', short: '화살표 전환', sent: '조합 %가 100판 평균보다 {arrow_pct}% 넘게 ↘ → 리시버 ON\n{arrow_pct}% 넘게 ↗ → 리시버 OFF · 켜면 모양 전환 대신 씀' },
        { key: 'r_lose_recv', name: '연패·퐁당 분석기는 리시버 고정', short: '연패=리시버 고정' },
        { key: 'r_shape', name: '모양 따라 전환 (정상 분석기)', short: '모양 전환', sent: '같은 색 {shape_k}장 이상 이어지면 → 정상\n아니면(퐁당·줄 끊김) → 리시버 · 켜면 정상 분석기에선 조합 % 대신 이걸 씀' },
        { key: 'r_flip_shake', name: '흔들리면 잠깐 쉼', short: '흔들림 쉼', sent: '최근 {shake_n}판 안에 {shake_k}번 바뀌면\n→ {shake_rest}판 쉼' },
        { key: 'r_flip_line', flipOnly: true, name: '긴 줄 많으면 정상', short: '긴 줄 정상', sent: '최근 {line_n}장 중 {line_len}장 이상 줄이\n{line_pct}% 넘으면 → 정상', sent2: '풀림: 퐁당 나오거나 최근 {line_recent}장에 긴 줄 없을 때' },
        { key: 'r_pong_rest', name: '긴 퐁당이면 쉼', short: '긴 퐁당 쉼', sent: '리시버 ON일 때\n직전 {r_pong_k}장이 번갈아 나오면 쉼' },
        { key: 'r_bet21', name: '2:1로 갈려도 걸기', short: '2:1 걸기' },
        { key: 'r_bet_all_same', name: '5개 전부 같아도 걸기', short: '전부 같아도 걸기' },
        { key: 'r_off_reset', name: '리시버 끄면 사망·연패 초기화', short: '끄면 초기화' },
    ] },
    { id: 'rest', title: '쉬는 규칙', color: '#ffd23f', items: [
        { key: 'chop_rest', special: 'chop', name: '구간쉼', short: '구간쉼', sent: '최근 {chop_n}번 안에 정상·리시버 둘 다\n{chop_k}연패 이상이면 쉼' },
        { key: 'c_line_guard', name: '줄 역배팅 쉼', short: '줄 역배팅 {line_guard_k}장', sent: '같은 색 {line_guard_k}장 이상 줄에 반대 색이면\n줄 끝날 때까지 쉼' },
        { key: 'c_long_line', name: '장줄 쉼', short: '장줄 {long_line_k}장', sent: '같은 색 {long_line_k}장 이상 줄이면 타든 꺾든 안 걸고\n줄 끝난 뒤 {long_line_after}장 더 쉼 · 그동안 가상 승 안 셈' },
        { key: 'c_time_rest_am', name: '시간 쉼 · 아침 08:00~09:00', short: '아침 8시 쉼', sent: '가장 나빴던 한 시간은 안 걸고\n끝나면 그대로 이어서' },
        { key: 'c_time_rest_noon', name: '시간 쉼 · 낮 12:00~12:30', short: '낮 12:00 쉼', sent: '꾸준히 나빴던 30분은 안 걸고\n끝나면 그대로 이어서' },
        { key: 'c_time_rest_eve', name: '시간 쉼 · 저녁 18:00~19:00', short: '저녁 6시 쉼', sent: '가장 나빴던 한 시간은 안 걸고\n끝나면 그대로 이어서' },
        { key: 'c_time_rest_night', name: '시간 쉼 · 밤 23:30~00:00', short: '밤 23:30 쉼', sent: '꾸준히 나빴던 30분은 안 걸고\n끝나면 그대로 이어서' },
        { key: 'c_time_rest_after_martin', name: '시간 쉼은 부스트 끝난 뒤', short: '부스트 끝나고 시간 쉼', sent: '쉬는 시간이 돼도 부스트 중이면\n그 부스트가 끝난 뒤에 쉼' },
        { key: 'c_whip_rest', name: '엇박자 쉼', short: '엇박자 {whip_n}블록 {whip_k}번', sent: '최근 {whip_n}블록 안에 정방향↔역방향이\n{whip_k}번 이상 바뀌면 쉼 · 줄면 이어서' },
        { key: 'c_whip_cold', name: '엇박자 강화 쉼', short: '강화 {whip_cold_n}번 중 {whip_cold_k}↓', sent: '최근 {whip_cold_n}번 가상 신호 중\n성공이 {whip_cold_k}번 이하면 쉼 · 늘면 이어서' },
        { key: 'c_pong_zone', name: '긴 교차 쉼', short: '긴 교차 {pong_zone_n}장', sent: '1~2장 짧은 줄만 {pong_zone_n}장 이어지면\n{pong_zone_rest}블록 쉼 (주의 표시는 항상)' },
        { key: 'c_warmup', name: '연패 교체 직후 쉼', short: '교체 직후 {c_warmup_n}번', sent: '연패 분석기로 바꾼 직후 {c_warmup_n}번 쉼' },
        { key: 'c_pong_only', name: '퐁당 분석기는 퐁당일 때만', short: '퐁당일 때만', sent: '직전 {c_pong_k}장이 번갈아 나온 판만 픽' },
    ] },
    { id: 'pick', title: '종합 픽 규칙', color: '#2bff88', items: [
        { key: 'c_line_ride', name: '분석기 각각 줄 타기', short: '줄 타기', sent: '정상 분석기 5개 각각: 꺾으려다 졌고 줄이 {line_ride_k}장 이상이면\n→ 그 분석기는 줄 끝날 때까지 줄 따라감' },
        { key: 'n_skip21', short: '2:1 쉼' },
        { key: 'n_all_same', short: '전부 같으면 쉼' },
        { key: 'n_cold', short: '{n_cold_n}연패 빼기', sent: '{n_cold_n}연패 중인 조합은 종합에서 뺌' },
        { key: 'n_dead', short: '사망 빼기' },
        { key: 'n_regime', short: '2장 줄 구간 빼기' },
    ] },
    { id: 'adv', title: '고급', color: '#9aa0c0', dashed: true, items: [
        { key: 'sentry', special: 'sentry', name: '승률감지', short: '승률감지', sent: '리시버 ON: 조합 {recv_stop}% 넘으면 멈춤\n리시버 OFF: 조합 {norm_stop}% 밑이면 멈춤' },
    ] },
];
const SPECIAL_NUM = {
    recv_stop: { name: '승률감지 · 리시버 ON 멈춤 %', min: 30, max: 70, def: 55, unit: '%' },
    norm_stop: { name: '승률감지 · 리시버 OFF 멈춤 %', min: 30, max: 70, def: 45, unit: '%' },
};
const MODE = { normal: '정상 분석기', lose: '연패 분석기', pong: '퐁당 분석기' };
const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

let ctx = { pollPick: async () => {} };
let model = null;        // { tog: {key:{on,def,name,desc}}, num: {key:{value,def,min,max,unit,name,desc}} }
let open = {};
let busy = false;
let reco = { at: 0, changes: [], shape: null, loading: false };
let prevVal = {};
try { open = JSON.parse(localStorage.getItem('m-set-open') || '{}') || {}; } catch (e) { open = {}; }

function buildModel(ox) {
    const tog = {}; const num = {};
    (ox.rules || []).forEach((r) => {
        if (r.type === 'num') num[r.key] = { value: r.value, def: r.default, min: r.min, max: r.max, unit: r.unit || '', name: r.name, desc: r.desc };
        else tog[r.key] = { on: !!r.on, def: !!r.default, name: r.name, desc: r.desc };
    });
    const se = ox.sentry || {};
    tog.sentry = { on: !!se.on, def: false, name: '승률감지', desc: '' };
    tog.chop_rest = { on: !!(ox.chop_rest || {}).on, def: false, name: '구간쉼', desc: '' };
    num.recv_stop = { ...SPECIAL_NUM.recv_stop, value: se.recv_stop ?? 55 };
    num.norm_stop = { ...SPECIAL_NUM.norm_stop, value: se.norm_stop ?? 45 };
    return { tog, num };
}
const keysIn = (s) => [...String(s || '').matchAll(/\{(\w+)\}/g)].map((m) => m[1]);
const numChanged = (k) => model.num[k] && model.num[k].value !== model.num[k].def;
const itemChanged = (it) => {
    const t = model.tog[it.key];
    return (t && t.on !== t.def) || keysIn(`${it.sent || ''} ${it.sent2 || ''}`).some(numChanged);
};
function fill(s) {
    // 숫자 칸과 바로 뒤 글자(판·장·% 등)는 한 덩어리로 (줄바꿈 때 떨어지지 않게), \n 은 줄바꿈
    return esc(s).replace(/\{(\w+)\}(\S*)/g, (_m, k, tail) => {
        const n = model.num[k];
        if (!n) return '?';
        return `<span class="st-nw"><button type="button" class="st-n${numChanged(k) ? ' ch' : ''}" data-st-num="${k}" aria-label="${esc(n.name)} ${n.value}${esc(n.unit)}">${n.value}</button>${tail}</span>`;
    }).replace(/\n/g, '<br>');
}
const plain = (s) => String(s || '').replace(/\{(\w+)\}/g, (_m, k) => (model.num[k] ? model.num[k].value : '?')).replace(/\n/g, ' ');
function sw(key, on, label) {
    return `<button type="button" class="st-sw${on ? ' on' : ''}" data-st-tog="${key}" aria-pressed="${on}" aria-label="${esc(label)}"><span></span></button>`;
}
function itemHtml(it, dim) {
    const t = model.tog[it.key];
    if (!t) return '';
    const name = it.name || t.name;
    const off = !t.on;
    return `<div class="st-item${dim ? ' dim' : ''}">`
        + `<div class="st-row"><div class="st-txt"><b>${esc(name)}${itemChanged(it) ? ' <i class="st-dot">●</i>' : ''}</b>`
        + `${!it.sent && t.desc ? `<small>${esc(t.desc)}</small>` : ''}</div>${sw(it.key, t.on, name)}</div>`
        + (it.sent ? `<p class="st-sent${off ? ' off' : ''}">${fill(it.sent)}</p>` : '')
        + (it.sent2 ? `<p class="st-sent sub${off ? ' off' : ''}">${fill(it.sent2)}</p>` : '')
        + '</div>';
}
function flipCard() {
    const lo = model.num.flip_on; const hi = model.num.flip_off;
    if (!lo || !hi) return '';
    const fr = (reco.changes || []).find((c) => c.key === 'flip');
    return '<div class="st-flip"><div class="st-flip-h"><b>조합 %</b>'
        + (fr ? `<span class="st-chip-c">추천 ${fr.to[0]} / ${fr.to[1]}</span>` : '') + '</div>'
        + `<div class="st-bar"><span class="a" style="width:${lo.value}%"></span><span class="m" style="width:${Math.max(0, hi.value - lo.value)}%"></span><span class="b"></span></div>`
        + '<div class="st-bar-l"><span>0%</span><span>유지</span><span>100%</span></div>'
        + '<div class="st-flip-g">'
        + `<div class="st-fbox a"><small>이하면 리시버 <b>ON</b></small><span>${fill('{flip_on}')}%</span></div>`
        + `<div class="st-fbox b"><small>이상이면 리시버 <b>OFF</b></small><span>${fill('{flip_off}')}%</span></div>`
        + `</div><p class="st-flip-n">${lo.value}과 ${hi.value} 사이에서는 지금 상태를 그대로 둬요</p></div>`;
}
function groupSummary(g) {
    const ons = g.items.filter((it) => model.tog[it.key]?.on);
    if (g.id === 'flip') {
        const m = model.tog.r_flip;
        const ar = model.tog.r_arrow && model.tog.r_arrow.on ? `화살표 ${model.num.arrow_pct?.value}% · ` : '';
        return ar + (m && m.on ? `조합 % 전환 ON · ${model.num.flip_on?.value}% ↓ ON · ${model.num.flip_off?.value}% ↑ OFF` : '조합 % 전환 OFF');
    }
    if (!ons.length) return '모두 OFF';
    return ons.slice(0, 3).map((it) => plain(it.short || it.name || model.tog[it.key].name)).join(' · ');
}
function groupHtml(g) {
    const items = g.items.filter((it) => model.tog[it.key]);
    const onN = items.filter((it) => model.tog[it.key].on).length;
    const isOpen = !!open[g.id];
    const ch = items.some(itemChanged) || (g.flipCard && (numChanged('flip_on') || numChanged('flip_off')))
        || (g.master && model.tog[g.master] && model.tog[g.master].on !== model.tog[g.master].def);
    const master = g.master && model.tog[g.master];
    let body = '';
    if (isOpen) {
        body = '<div class="st-body">';
        if (g.sections) {
            // 방식마다 한 덩어리: 머리(켜기·끄기) + 그 방식에 딸린 것만 아래로 들여서
            const byKey = Object.fromEntries(g.items.map((it) => [it.key, it]));
            body += g.sections.map((sec) => {
                const head = sec.head ? (byKey[sec.head] || { key: sec.head, name: sec.title }) : null;
                const ht = head && model.tog[head.key];
                if (sec.head && !ht) return '';
                const headOff = ht ? !ht.on : false;
                let h = `<div class="st-sec${headOff ? ' off' : ''}">`;
                if (head) {
                    h += sec.title
                        ? `<div class="st-master"><div class="st-txt"><b>${esc(sec.title)}</b><small>${esc(sec.note || '')}</small></div>${sw(head.key, ht.on, sec.title)}</div>`
                        : itemHtml(head, false) + (sec.note ? `<p class="st-sec-note">${esc(sec.note)}</p>` : '');
                } else {
                    h += `<p class="st-sec-t">${esc(sec.title)}</p>`;
                }
                const kids = (sec.card ? flipCard() : '') + sec.kids.map((k) => byKey[k] && model.tog[k] ? itemHtml(byKey[k], headOff) : '').join('');
                if (kids) h += `<div class="${head ? 'st-kids' : ''}">${kids}</div>`;
                return h + '</div>';
            }).join('');
        } else {
            if (master) {
                body += `<div class="st-master"><div class="st-txt"><b>조합 % 전환 (예전 방식)</b><small>화살표와 따로 움직여요</small></div>${sw(g.master, master.on, '조합 % 전환')}</div>`;
            }
            if (g.flipCard) body += flipCard();
            body += items.map((it) => itemHtml(it, master && !master.on && it.flipOnly)).join('');
        }
        body += `<div class="st-gfoot"><button type="button" class="st-greset" data-st-greset="${g.id}">이 그룹 기본값</button></div></div>`;
    }
    return `<section class="st-group${g.dashed ? ' dashed' : ''}${isOpen ? ' open' : ''}">`
        + `<button type="button" class="st-gh" data-st-open="${g.id}" aria-expanded="${isOpen}">`
        + `<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="${g.color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICON[g.id]}</svg>`
        + `<span class="st-gt"><b>${g.title}${ch ? ' <i class="st-dot">●</i>' : ''}</b><small>${esc(groupSummary(g))}</small></span>`
        + `<span class="st-cnt">${onN + (master && master.on ? 1 : 0)}/${items.length + (master ? 1 : 0)}</span>`
        + `<svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#9aa0c0" stroke-width="2"><path d="${isOpen ? 'M6 15l6-6 6 6' : 'M6 9l6 6 6-6'}"></path></svg>`
        + `</button>${body}</section>`;
}
function recoHtml() {
    if (reco.loading && !reco.at) return '<div class="st-reco"><p class="st-reco-h">추천 셋팅 계산 중…</p></div>';
    const ch = reco.changes || [];
    if (!ch.length) return `<div class="st-reco ok"><p class="st-reco-h">지금 바꿀 옵션 없음 ✅</p><small>${reco.at ? `${new Date(reco.at).toTimeString().slice(0, 5)} 계산` : ''}</small></div>`;
    return `<div class="st-reco"><div class="st-reco-t"><b>지금 바꾸면 좋은 것 ${ch.length}개</b><small>${new Date(reco.at).toTimeString().slice(0, 5)} 계산</small></div>`
        + ch.map((c) => {
            const from = c.key === 'flip' ? `${model.num.flip_on?.value}/${model.num.flip_off?.value}` : (model.tog[c.key]?.on ? 'ON' : 'OFF');
            const to = c.key === 'flip' ? `${c.to[0]}/${c.to[1]}` : c.text;
            return `<div class="st-reco-r"><div class="st-txt"><b>${esc(c.label)}</b><small>${esc(c.why || '')}</small></div><span class="st-ft">${from} <i>→</i> <em>${to}</em></span></div>`;
        }).join('')
        + '<button type="button" class="st-reco-go" data-st-apply="1">추천대로 셋팅</button></div>';
}
function chipsHtml(ox) {
    const rv = ox.receiver || {};
    const lm = ox.line_mode || {};
    const out = [`<span>${MODE[ox.daily_mode] || '정상 분석기'}</span>`, `<span>리시버 ${rv.on ? 'ON' : 'OFF'}</span>`,
        `<span>조합 % ${model.num.flip_on?.value ?? '-'} / ${model.num.flip_off?.value ?? '-'}</span>`];
    if (reco.shape && reco.shape.label && reco.shape.label !== '판 부족') out.push(`<span class="y">${esc(reco.shape.label)}</span>`);
    if (lm.on) out.push('<span class="y">긴 줄 모드</span>');
    return out.join('');
}
async function loadReco(force) {
    if (reco.loading || (!force && Date.now() - reco.at < 60000)) return;
    reco.loading = true;
    try {
        const d = await (await fetch('/api/option-reco', { cache: 'no-store' })).json();
        reco = { at: Date.now(), changes: d.changes || [], shape: d.shape || null, loading: false };
    } catch (e) { reco.loading = false; reco.at = Date.now(); }
    lastSig = '';
    if (lastState) renderSettings(lastState);
}
let lastSig = '';
let lastState = null;
export function renderSettings(state) {
    lastState = state;
    const ox = state.prediction?.ox_panels;
    const pane = document.querySelector('[data-desk-pane="rules"]');
    if (!ox || !Array.isArray(ox.rules) || !pane || busy) return;
    if (!pane.hidden) loadReco(false);
    model = buildModel(ox);
    const sig = JSON.stringify([model, open, reco.at, reco.changes, ox.daily_mode, ox.receiver?.on, ox.line_mode?.on]);
    if (sig === lastSig) return;
    lastSig = sig;
    const chips = pane.querySelector('#st-chips');
    const rc = pane.querySelector('#st-reco');
    const gs = pane.querySelector('#st-groups');
    if (chips) chips.innerHTML = chipsHtml(ox);
    if (rc) rc.innerHTML = recoHtml();
    if (gs) gs.innerHTML = GROUPS.map(groupHtml).join('');
}
async function post(url, body) {
    busy = true;
    try { await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }); } catch (e) { /* 다음 갱신 때 맞춰짐 */ }
    busy = false;
    lastSig = '';
    reco.at = 0;
    await ctx.pollPick();
}
function setNum(key, v) {
    if (key === 'recv_stop' || key === 'norm_stop') return post('/api/sentry', { [key]: v });
    return post('/api/rules', { rules: { [key]: v } });
}
function setTog(key, on) {
    if (key === 'chop_rest') return post('/api/chop-rest', { on });
    if (key === 'sentry') return post('/api/sentry', { on });
    return post('/api/rules', { rules: { [key]: on } });
}
// 숫자 입력 시트
function openSheet(key) {
    const n = model?.num[key];
    if (!n) return;
    let sheet = document.getElementById('st-sheet');
    if (!sheet) {
        sheet = document.createElement('div');
        sheet.id = 'st-sheet';
        sheet.className = 'st-sheet';
        document.body.appendChild(sheet);
    }
    const fr = (reco.changes || []).find((c) => c.key === 'flip');
    const recV = fr ? (key === 'flip_on' ? fr.to[0] : key === 'flip_off' ? fr.to[1] : null) : null;
    const prev = prevVal[key];
    sheet.innerHTML = '<div class="st-sheet-bg" data-sh="x"></div>'
        + `<div class="st-sheet-box" role="dialog" aria-label="${esc(n.name)} 바꾸기"><span class="st-grab"></span>`
        + `<b class="st-sh-t">${esc(n.name)}</b><small class="st-sh-d">${esc(n.desc || '')} (${n.min}~${n.max}${esc(n.unit)})</small>`
        + '<div class="st-sh-in"><button type="button" data-sh="-" aria-label="1 빼기">−</button>'
        + `<label><input type="number" inputmode="numeric" min="${n.min}" max="${n.max}" value="${n.value}" aria-label="${esc(n.name)}"><i>${esc(n.unit)}</i></label>`
        + '<button type="button" data-sh="+" aria-label="1 더하기">+</button></div>'
        + `<input type="range" min="${n.min}" max="${n.max}" value="${n.value}" aria-label="${esc(n.name)} 슬라이더">`
        + `<div class="st-sh-r"><span>${n.min}</span><span>${n.max}</span></div>`
        + '<div class="st-sh-q">'
        + `<button type="button" data-sh-v="${n.def}">기본 ${n.def}</button>`
        + (recV != null ? `<button type="button" class="rec" data-sh-v="${recV}">추천 ${recV}</button>` : '')
        + (prev != null && prev !== n.value ? `<button type="button" data-sh-v="${prev}">이전 ${prev}</button>` : '')
        + '</div><div class="st-sh-b"><button type="button" data-sh="x">취소</button><button type="button" class="go" data-sh="ok">저장</button></div></div>';
    sheet.hidden = false;
    const inp = sheet.querySelector('input[type=number]');
    const rng = sheet.querySelector('input[type=range]');
    const clamp = (v) => Math.max(n.min, Math.min(n.max, Math.round(Number(v) || 0)));
    const put = (v) => { const c = clamp(v); inp.value = String(c); rng.value = String(c); };
    rng.addEventListener('input', () => { inp.value = rng.value; });
    inp.addEventListener('change', () => put(inp.value));
    sheet.onclick = async (e) => {
        const a = e.target.closest('[data-sh]');
        const q = e.target.closest('[data-sh-v]');
        if (q) { put(q.dataset.shV); return; }
        if (!a) return;
        if (a.dataset.sh === '-') put(Number(inp.value) - 1);
        else if (a.dataset.sh === '+') put(Number(inp.value) + 1);
        else if (a.dataset.sh === 'x') sheet.hidden = true;
        else if (a.dataset.sh === 'ok') {
            const v = clamp(inp.value);
            sheet.hidden = true;
            if (v !== n.value) { prevVal[key] = n.value; await setNum(key, v); }
        }
    };
}
function confirmTwice(btn, label) {
    if (btn.dataset.arm === '1') { btn.dataset.arm = ''; btn.textContent = label; return true; }
    btn.dataset.arm = '1'; btn.textContent = '한 번 더 누르면 적용';
    setTimeout(() => { btn.dataset.arm = ''; btn.textContent = label; }, 3000);
    return false;
}
function defaultsPatch(groupIds) {
    const rules = {};
    GROUPS.filter((g) => !groupIds || groupIds.includes(g.id)).forEach((g) => {
        const keys = g.items.map((it) => it.key).concat(g.master ? [g.master] : []);
        keys.forEach((k) => { if (model.tog[k] && !['chop_rest', 'sentry'].includes(k)) rules[k] = model.tog[k].def; });
        const sents = g.items.map((it) => `${it.sent || ''} ${it.sent2 || ''}`).join(' ') + (g.flipCard ? ' {flip_on} {flip_off}' : '');
        keysIn(sents).forEach((k) => { if (model.num[k] && !SPECIAL_NUM[k]) rules[k] = model.num[k].def; });
    });
    return rules;
}
export function initSettings(opts) {
    ctx = { ...ctx, ...(opts || {}) };
    const pane = document.querySelector('[data-desk-pane="rules"]');
    if (!pane) return;
    pane.addEventListener('click', async (e) => {
        const nb = e.target.closest('[data-st-num]');
        if (nb) { openSheet(nb.dataset.stNum); return; }
        const tg = e.target.closest('[data-st-tog]');
        if (tg) {
            const on = tg.getAttribute('aria-pressed') !== 'true';
            tg.classList.toggle('on', on); tg.setAttribute('aria-pressed', String(on));
            await setTog(tg.dataset.stTog, on);
            return;
        }
        const op = e.target.closest('[data-st-open]');
        if (op) {
            open[op.dataset.stOpen] = !open[op.dataset.stOpen];
            try { localStorage.setItem('m-set-open', JSON.stringify(open)); } catch (err) { /* 무시 */ }
            lastSig = '';
            if (lastState) renderSettings(lastState);
            return;
        }
        const ap = e.target.closest('[data-st-apply]');
        if (ap) {
            ap.disabled = true; ap.textContent = '적용 중…';
            busy = true;
            try { await fetch('/api/option-reco/apply', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }); } catch (err) { /* 무시 */ }
            busy = false; reco.at = 0; lastSig = '';
            await ctx.pollPick();
            loadReco(true);
            return;
        }
        const gr = e.target.closest('[data-st-greset]');
        if (gr) {
            if (!confirmTwice(gr, '이 그룹 기본값')) return;
            await post('/api/rules', { rules: defaultsPatch([gr.dataset.stGreset]) });
            return;
        }
        const all = e.target.closest('[data-st-allreset]');
        if (all) {
            if (!confirmTwice(all, '기본값으로')) return;
            await post('/api/rules', { reset: '' });
        }
    });
    // 규칙 탭을 열 때 추천 다시 계산
    document.querySelector('[data-desk-tab="rules"]')?.addEventListener('click', () => { setTimeout(() => loadReco(true), 50); });
}
