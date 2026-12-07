// 서버 Socket.IO 연결과 이벤트 → store 반영.
import { apply } from './store.js';

export function connect({ onConnectionChange }) {
    const socket = window.io({ transports: ['websocket', 'polling'] });

    socket.on('connect', () => onConnectionChange('ok'));
    socket.on('disconnect', () => onConnectionChange('down'));
    socket.on('connect_error', () => onConnectionChange('down'));

    socket.on('snapshot', (data) => apply(data));
    socket.on('results', (data) => apply(data));
    socket.on('timing', (data) => apply({ timing: data, server_time: data.server_time }));
    socket.on('status', (data) => apply({ status: data, server_time: data.server_time }));
    socket.on('totals', (data) => apply({ totals: data, server_time: data.server_time }));
    socket.on('sources', (data) => apply({ sources: data, server_time: data.server_time }));
    socket.on('prediction', (data) => apply({ prediction: data, server_time: data.server_time }));

    return socket;
}
