"""Cursor AI 호출. 빈 작업 폴더 + 내장 도구 없음(tools=[]) → 파일을 읽거나 바꾸지 못하고 답만 한다.
- Windows: Python SDK 가 Windows 파이프를 지원하지 않아 Node 스크립트(llm_node/ask.mjs, TypeScript SDK)로 호출.
- 그 외(Linux, Railway): Python SDK 직접 호출."""
import json
import os
import shutil
import subprocess
import threading

from config import CURSOR_API_KEY, LLM_MODEL, LLM_SANDBOX_DIR, LLM_TIMEOUT

NODE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'llm_node')
NODE_SCRIPT = os.path.join(NODE_DIR, 'ask.mjs')


def _use_node():
    return os.name == 'nt'


def available():
    if not CURSOR_API_KEY:
        return False, 'CURSOR_API_KEY 없음'
    if _use_node():
        if not shutil.which('node'):
            return False, 'Node.js 없음'
        if not os.path.isdir(os.path.join(NODE_DIR, 'node_modules', '@cursor', 'sdk')):
            return False, 'llm_node 에서 npm install 필요'
        return True, ''
    try:
        import cursor_sdk  # noqa: F401
    except ImportError:
        return False, 'cursor-sdk 미설치'
    return True, ''


def _ask_node(prompt, timeout):
    req = json.dumps({'prompt': prompt, 'model': LLM_MODEL, 'cwd': LLM_SANDBOX_DIR}, ensure_ascii=False)
    proc = subprocess.run(['node', NODE_SCRIPT], input=req.encode('utf-8'), capture_output=True, cwd=NODE_DIR,
                          timeout=timeout + 30, env=dict(os.environ, CURSOR_API_KEY=CURSOR_API_KEY))
    lines = [ln for ln in proc.stdout.decode('utf-8', 'replace').splitlines() if ln.strip().startswith('{')]
    if not lines:
        raise RuntimeError(f"node 실행 실패: {proc.stderr.decode('utf-8', 'replace')[-300:]}")
    res = json.loads(lines[-1])
    if res['status'] != 'finished':
        raise RuntimeError(f"{res['status']}: {res.get('error') or ''}")
    return res['result'], res.get('duration_ms')


def _ask_python(prompt):
    from cursor_sdk import Agent, AgentOptions, LocalAgentOptions

    result = Agent.prompt(prompt, AgentOptions(
        api_key=CURSOR_API_KEY,
        model=LLM_MODEL,
        local=LocalAgentOptions(cwd=LLM_SANDBOX_DIR),
        tools=[],
    ))
    if result.status != 'finished':
        raise RuntimeError(f'{result.status}: {result.error_message or result.error_code or ""}')
    return result.result, result.duration_ms


_call_lock = threading.Lock()


def ask(prompt, timeout=LLM_TIMEOUT):
    """→ (답 텍스트, 걸린 ms). 지휘·연구·복기가 같은 키를 동시에 부르지 않는다."""
    os.makedirs(LLM_SANDBOX_DIR, exist_ok=True)
    with _call_lock:
        return _ask_node(prompt, timeout) if _use_node() else _ask_python(prompt)
