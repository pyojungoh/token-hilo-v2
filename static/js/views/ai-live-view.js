// 상단: AI 가 지금 도는지, 무엇을 하는지. 계산은 서버 상태를 그대로 보여 준다.
const HOW = '연속으로 세 번 지면 AI가 분석기 조합을 바꿉니다. 그게 자주 나오면 더 빨리 바꿉니다.';

function busyText(p) {
    const bits = [];
    if (p?.llm_status?.busy) bits.push('분석기 조합을 바꾸는 중');
    if (p?.research?.status?.busy) bits.push('새 규칙을 찾는 중');
    if (p?.review?.status?.busy) bits.push('연패 이유를 살피는 중');
    return bits.join(' · ');
}

function senseText(p) {
    const r = p?.next?.regime;
    if (!r || r.name === '보통') return '';
    const color = r.color === 'RED' ? '빨강' : r.color === 'BLACK' ? '검정' : '';
    if (r.name === '연속줄') {
        return color
            ? `지금 긴 줄이 이어져 ${color} 쪽을 보고 있습니다.`
            : '지금 긴 줄이 이어지는 흐름입니다.';
    }
    if (r.name === '규칙') {
        return color
            ? `같은 그림이 여러 번 나와 ${color}으로 보고 있습니다.`
            : '같은 그림이 여러 번 나와 규칙을 만드는 중입니다.';
    }
    if (r.name === '그림') {
        return color
            ? `익숙한 그림이 나와 ${color} 쪽을 보고 있습니다.`
            : '익숙한 그림이 나오고 있습니다.';
    }
    return '';
}

export function renderAiLive(state) {
    const el = document.getElementById('ai-live');
    if (!el) return;
    const p = state.prediction;
    const llm = p?.llm_status;
    const work = busyText(p);
    const sense = senseText(p);
    if (!p || !llm) {
        el.innerHTML = '<b>AI 확인 중</b><small>예측이 오면 여기에 상태를 보여 줍니다.</small>';
        return;
    }
    if (!llm.enabled) {
        el.innerHTML = `<b class="off">AI 꺼짐</b><small>${llm.reason || '지금은 AI를 부를 수 없습니다'}</small>`;
        return;
    }
    const how = sense ? `${sense} ${HOW}` : HOW;
    if (work) {
        el.innerHTML = `<b class="busy">AI 일하는 중</b><small>${work}. ${how}</small>`;
        return;
    }
    el.innerHTML = `<b class="on">AI 준비됨</b><small>${how}</small>`;
}
