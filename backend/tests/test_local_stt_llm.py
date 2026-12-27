"""Проверки декодирования локальной диктовки и ретраев LLM без платных ключей."""

import asyncio
import io
import shutil
import wave
from unittest.mock import Mock

import pytest
from aiohttp import web

from backend.app.integrations.llm.service import LLMError, LLMService
from backend.app.integrations.speech.local_stt import LocalSTTProvider


@pytest.fixture
async def gateway():
    """Настоящий HTTP-сервер с управляемой последовательностью ответов."""
    calls = []
    statuses = []

    async def complete(request):
        calls.append((await request.json(), request.headers.get("Authorization")))
        status = statuses.pop(0)
        if status != 200:
            return web.json_response({"error": "test"}, status=status)
        return web.json_response({"choices": [{"message": {"content": "Готово"}}]})

    app = web.Application()
    app.router.add_post("/v1/chat/completions", complete)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = runner.addresses[0][1]
    try:
        yield LLMService(f"http://127.0.0.1:{port}/v1", "test-key", "test/model"), calls, statuses
    finally:
        await runner.cleanup()


async def test_llm_three_attempts(gateway):
    service, calls, statuses = gateway
    statuses.extend([503, 429, 200])
    assert await service.complete("system", "user", max_tokens=50) == "Готово"
    assert len(calls) == 3
    assert all(body["model"] == "eng-chat" and body["stream"] is False for body, _ in calls)
    assert all(body["max_tokens"] == 50 and key == "Bearer test-key" for body, key in calls)


async def test_llm_exhausted_and_invalid_key(gateway):
    service, calls, statuses = gateway
    statuses.extend([500, 500, 500])
    with pytest.raises(LLMError, match="трёх попыток"):
        await service.complete("system", "user", max_tokens=50)
    assert len(calls) == 3
    statuses.append(401)
    with pytest.raises(LLMError, match="401"):
        await service.complete("system", "user", max_tokens=50)
    assert len(calls) == 4


def wav(seconds):
    output = io.BytesIO()
    with wave.open(output, "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(16000)
        stream.writeframes(b"\0" * (seconds * 16000 * 2))
    return output.getvalue()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="Для проверки декодера нужен FFmpeg")
async def test_stt_decode_and_limits(tmp_path):
    provider = LocalSTTProvider(tmp_path)
    provider._recognize = Mock(return_value="Добрый день")
    try:
        assert await provider.transcribe(wav(1), language="ru", mime="audio/wav") == "Добрый день"
        assert len(provider._recognize.call_args.args[0]) == 32000
        with pytest.raises(ValueError):
            await provider.transcribe(wav(12), language="ru", mime="audio/wav")
        with pytest.raises(ValueError):
            await provider.transcribe(b"not audio", language="ru", mime="audio/webm")
        with pytest.raises(ValueError):
            await provider.transcribe(wav(1), language="ru", mime="text/plain")
        provider._recognize.assert_called_once()
    finally:
        provider.close()


async def test_stt_busy(tmp_path):
    provider = LocalSTTProvider(tmp_path)
    wait = asyncio.Event()

    async def decode(*args):
        await wait.wait()
        return b"pcm"

    provider._decode = decode
    provider._recognize = Mock(return_value="Тест")
    task = asyncio.create_task(provider.transcribe(b"audio", language="ru", mime="audio/wav"))
    try:
        await asyncio.sleep(0)
        with pytest.raises(RuntimeError, match="занят"):
            await provider.transcribe(b"audio", language="ru", mime="audio/wav")
        wait.set()
        assert await task == "Тест"
    finally:
        provider.close()
