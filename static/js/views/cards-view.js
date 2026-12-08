// 최근 카드 15장. index 0(최신)부터 순서대로 그려 맨 왼쪽이 최신 회차.
const CARD_COUNT = 15;

function tagFor(card) {
    if (card.joker) return ['조커', 'joker'];
    if (card.hi && card.lo) return ['=', ''];
    if (card.hi) return ['HI', 'hi'];
    if (card.lo) return ['LO', 'lo'];
    return null;
}

function matchHtml(match) {
    if (match === true) return '<span class="jung-text">정</span>';
    if (match === false) return '<span class="kkeok-text">꺽</span>';
    return '';
}

function cardHtml(card, index) {
    const face = card.joker
        ? '<div class="card joker"><span class="suit">J</span><span class="num">K</span></div>'
        : `<div class="card ${card.color === 'RED' ? 'red' : 'black'}">
               <span class="suit">${card.suit || ''}</span><span class="num">${card.label}</span>
           </div>`;
    const tag = tagFor(card);
    return `<div class="card-wrap${index === 0 ? ' newest' : ''}" title="${card.gameID}회차">
        ${face}
        ${tag ? `<span class="tag ${tag[1]}">${tag[0]}</span>` : '<span class="tag none"></span>'}
        ${matchHtml(card.match) || '<span></span>'}
        <span class="card-round">${String(card.gameID).slice(-3)}</span>
    </div>`;
}

export function fitTopbar() {
    const bar = document.querySelector('.topbar');
    if (!bar) return;
    if (window.innerWidth > 640) {
        document.documentElement.style.removeProperty('--topbar-h');
        return;
    }
    document.documentElement.style.setProperty('--topbar-h', `${bar.offsetHeight}px`);
}

export function renderCards(state) {
    const html = state.results.slice(0, CARD_COUNT).map(cardHtml).join('');
    document.getElementById('cards').innerHTML = html;
    const bar = document.getElementById('cards-bar');
    if (bar) bar.innerHTML = html;
    fitTopbar();
}

window.addEventListener('resize', fitTopbar);
