import { loadFullLog } from './desk-log.js';

async function reload() {
    const rows = await loadFullLog(reload);
    const count = document.getElementById('log-count');
    if (count) count.textContent = `${rows.length}줄`;
}

reload();
