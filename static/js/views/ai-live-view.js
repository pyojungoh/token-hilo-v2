// 상단: AI 가 지금 도는지, 새 규칙·전략·흐름·분석기를 짧게 보여 준다.
const HOW = '연속으로 세 번 지면 AI가 분석기 조합을 바꿉니다. 그게 자주 나오면 더 빨리 바꿉니다.';
const HOW_SHORT = '3연패면 분석기 조합을 바꿉니다.';

function isMobile() {
    return typeof window !== 'undefined' && window.matchMedia('(max-width: 640px)').matches;
}

function busyText(p) {
    const bits = [];
    if (p?.llm_status?.busy) bits.push('분석기 조합을 바꾸는 중');
    if (p?.research?.status?.busy) bits.push('새 규칙을 찾는 중');
    if (p?.review?.status?.busy) bits.push('연패 이유를 살피는 중');
    return bits.join(' · ');
}

function senseText(p, short) {
    const r = p?.next?.regime;
    if (!r || r.name === '보통') return '';
    const color = r.color === 'RED' ? '빨강' : r.color === 'BLACK' ? '검정' : '';
    if (r.name === '연속줄') {
        if (short) return color ? `긴 줄 · ${color}` : '긴 줄 흐름';
        return color
            ? `지금 긴 줄이 이어져 ${color} 쪽을 보고 있습니다.`
            : '지금 긴 줄이 이어지는 흐름입니다.';
    }
    if (r.name === '규칙') {
        if (short) return color ? `같은 그림 · ${color}` : '같은 그림 규칙';
        return color
            ? `같은 그림이 여러 번 나와 ${color}으로 보고 있습니다.`
            : '같은 그림이 여러 번 나와 규칙을 만드는 중입니다.';
    }
    if (r.name === '그림') {
        if (short) return color ? `익숙한 그림 · ${color}` : '익숙한 그림';
        return color
            ? `익숙한 그림이 나와 ${color} 쪽을 보고 있습니다.`
            : '익숙한 그림이 나오고 있습니다.';
    }
    return '';
}

function planText(p, short) {
    const L = p?.research?.latest;
    if (!L) return '';
    if (!short) {
        if (L.topbar) return L.topbar;
        return [L.flow, L.strategy && `전략: ${L.strategy}`, L.agents && `분석기: ${L.agents}`, L.rules_short]
            .filter(Boolean)
            .join(' | ');
    }
    // 모바일: 흐름 한 조각 + 전략/분석기/규칙 중 하나만 (화면 2줄 이내)
    const flow = (L.flow || '').split(' · ').slice(0, 2).join(' · ');
    let second = '';
    if (L.strategy) second = `전략: ${String(L.strategy).slice(0, 28)}`;
    else if (L.agents) second = `분석기: ${L.agents.split(' · ').slice(0, 2).join(' · ')}`;
    else if (L.rules_short) second = String(L.rules_short).slice(0, 36);
    return [flow, second].filter(Boolean).join(' · ');
}

function esc(text) {
    return String(text ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
}

export function renderAiLive(state) {
    const el = document.getElementById('ai-live');
    if (!el) return;
    const p = state.prediction;
    const llm = p?.llm_status;
    const mobile = isMobile();
    const work = busyText(p);
    const sense = senseText(p, mobile);
    const plan = planText(p, mobile);
    if (!p || !llm) {
        el.innerHTML = '<b>AI 확인 중</b><small>예측이 오면 상태를 보여 줍니다.</small>';
        return;
    }
    // AI 는 셋으로 나뉜다: 감독(연패 시 분석기 재배치 질문) · 연구(규칙 찾기) · 복기(연패 원인).
    // 감독만 꺼져 있고 연구·복기가 켜져 있으면 'AI 꺼짐'이 아니다.
    const researchOn = !!p?.research?.status?.enabled;
    const reviewOn = !!p?.review?.status?.enabled;
    if (!llm.enabled && !researchOn && !reviewOn) {
        el.innerHTML = `<b class="off">AI 꺼짐</b><small>${esc(llm.reason || '지금은 AI를 부를 수 없습니다')}</small>`;
        return;
    }
    const parts = [];
    if (researchOn) parts.push('연구');
    if (reviewOn) parts.push('복기');
    if (llm.enabled) parts.push('감독');
    const onList = parts.join('·');
    const how = llm.enabled ? (mobile ? HOW_SHORT : HOW) : (mobile ? `${onList} 켜짐` : `${onList} 켜짐 · 감독 질문은 꺼져 있습니다.`);
    const detail = plan || (sense ? (mobile ? sense : `${sense} ${how}`) : how);
    if (work) {
        const tip = mobile ? work : `${work}. ${detail}`;
        el.innerHTML = `<b class="busy">AI 일하는 중</b><small>${esc(tip)}</small>`;
        return;
    }
    el.innerHTML = `<b class="on">AI 준비됨</b><small>${esc(detail)}</small>`;
}
