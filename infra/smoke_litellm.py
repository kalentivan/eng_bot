"""Проверка настоящего LiteLLM через локальный тестовый OpenAI API без ключей."""

import asyncio
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from backend.app.integrations.llm.service import LLMService


class Upstream(BaseHTTPRequestHandler):
    attempts = 0

    def log_message(self, *_):
        pass

    def do_POST(self):
        assert self.path == "/v1/chat/completions"
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        assert body["model"] == "gpt-4o-mini" and not body.get("stream")
        Upstream.attempts += 1
        if Upstream.attempts < 3:
            status = 503
            response = {"error": {"message": "temporary", "type": "server_error"}}
        else:
            status = 200
            response = {
                "id": "chatcmpl-smoke",
                "object": "chat.completion",
                "created": 1,
                "model": "gpt-4o-mini",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "Готово"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {"prompt_tokens": 2, "completion_tokens": 1, "total_tokens": 3},
            }
        data = json.dumps(response).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    upstream = ThreadingHTTPServer(("127.0.0.1", 0), Upstream)
    thread = threading.Thread(target=upstream.serve_forever, daemon=True)
    thread.start()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    key = "sk-local-smoke-not-real"
    env = dict(os.environ)
    for name in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "DATABASE_URL",
    ):
        env.pop(name, None)
    env.update(
        LITELLM_MASTER_KEY=key,
        LLM_MODEL="openai/gpt-4o-mini",
        LLM_API_BASE=f"http://127.0.0.1:{upstream.server_port}/v1",
        LLM_API_KEY="not-real",
        LITELLM_LOCAL_MODEL_COST_MAP="True",
    )
    command = [
        shutil.which("uv") or "uv",
        "run",
        "--no-project",
        "--python",
        "3.12",
        "--with",
        "litellm[proxy]==1.112.3",
        "litellm",
        "--config",
        str(Path(__file__).parent / "litellm/config.yaml"),
        "--host",
        "127.0.0.1",
        "--port",
        str(port),
    ]
    with tempfile.TemporaryFile(mode="w+") as log:
        process = subprocess.Popen(command, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            for _ in range(60):
                if process.poll() is not None:
                    raise RuntimeError("LiteLLM завершился при запуске")
                try:
                    with urllib.request.urlopen(
                        f"http://127.0.0.1:{port}/health/liveliness", timeout=1
                    ):
                        break
                except OSError:
                    time.sleep(1)
            else:
                raise TimeoutError("LiteLLM не готов")
            service = LLMService(f"http://127.0.0.1:{port}/v1", key, "openai/gpt-4o-mini")
            answer = asyncio.run(service.complete("Выведи ответ", "Тест", max_tokens=50))
            assert answer == "Готово" and Upstream.attempts == 3
            print("LiteLLM: настоящий прокси, один алиас, два отказа и успешная третья попытка")
        except Exception:
            log.seek(0)
            print(log.read()[-8000:])
            raise
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
            upstream.shutdown()
            upstream.server_close()


if __name__ == "__main__":
    main()
