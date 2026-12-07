// Cursor AI 한 번 묻기 (Windows 에서 Python SDK 대신 사용).
// 입력(stdin): {"prompt", "model", "cwd"} JSON. 키는 환경변수 CURSOR_API_KEY.
// 출력(stdout): {"status", "result", "duration_ms", "error"} JSON 한 줄.
import { Agent } from '@cursor/sdk';

async function readStdin() {
    const chunks = [];
    for await (const c of process.stdin) chunks.push(c);
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
}

const out = (o) => process.stdout.write(JSON.stringify(o) + '\n');

try {
    const req = await readStdin();
    const result = await Agent.prompt(req.prompt, {
        apiKey: process.env.CURSOR_API_KEY,
        model: { id: req.model },
        local: { cwd: req.cwd },
        tools: [],
    });
    out({
        status: result.status,
        result: result.result ?? '',
        duration_ms: result.durationMs ?? null,
        error: result.status === 'finished' ? null : (result.errorMessage ?? result.errorCode ?? null),
    });
} catch (e) {
    out({ status: 'startup_error', result: '', duration_ms: null, error: String(e?.message ?? e).slice(0, 500) });
    process.exitCode = 1;
}
