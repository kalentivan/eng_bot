"""Проверки структурированных логов и публикации приватных снимков."""

import asyncio
import json
import logging
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from botocore.exceptions import ClientError

from backend.app.core.config import Settings
from backend.app.core.logging import configure_logging, log_context, logger
from backend.app.integrations.s3 import S3
from backend.app.integrations.s3.curriculum import publish_curriculum

ROOT = Path(__file__).resolve().parents[2]


def test_logging_json(capsys, monkeypatch):
    monkeypatch.setenv("HEALTH_LOG_MODE", "off")
    configure_logging("test", level="DEBUG", log_format="json")
    capsys.readouterr()
    trace = str(uuid4())
    with log_context(trace_id=trace):
        logger.bind(user_id="internal", token="private-value").info(
            "Тест Bearer hidden-value; JWT eyJabc123.part2.part3; Telegram 123456789:abcdefghijklmnopqrstuvwxyz"
        )
        logging.getLogger("test.integration").warning("Стандартный logging")
        logger.bind(http_path="/ready", status_code=200).info("HTTP-запрос завершён")
        logger.bind(http_path="/ready", status_code=503).warning("HTTP-запрос завершён")
        private_value = "private answer text"
        try:
            raise RuntimeError(private_value)
        except RuntimeError:
            logger.exception("Ошибка проверки")
    messages = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(messages) == 4
    assert messages[0]["trace_id"] == trace
    assert messages[0]["service"] == "test"
    assert messages[0]["user_id"] == "internal"
    assert messages[0]["token"] == "***"
    assert "hidden-value" not in messages[0]["message"]
    assert "eyJabc123.part2.part3" not in messages[0]["message"]
    assert "123456789:abcdefghijklmnopqrstuvwxyz" not in messages[0]["message"]
    assert messages[1]["trace_id"] == trace
    assert messages[2]["status_code"] == 503
    assert messages[3]["exception_type"] == "RuntimeError"
    # Даже текст строки исходника не должен раскрывать значение исключения.
    assert "private answer text" not in json.dumps(messages[3])


@pytest.mark.asyncio
async def test_context_isolated():
    async def work(trace):
        with log_context(trace_id=trace):
            await asyncio.sleep(0)
            from backend.app.core.logging import current_context

            assert current_context()["trace_id"] == trace

    await asyncio.gather(work("a"), work("b"))


@pytest.mark.asyncio
async def test_curriculum_version():
    storage = AsyncMock()
    storage.bucket = "eng-materials"
    version = await publish_curriculum(storage, ROOT / "content")
    again = await publish_curriculum(storage, ROOT / "content")
    assert version == again
    calls = storage.save_file.await_args_list
    assert len(calls) == 6
    assert calls[0].args[0] == f"curriculum/{version}/course.json"
    assert calls[2].args[0] == "curriculum/current.json"
    manifest = json.loads(calls[2].args[1])
    assert manifest["version"] == version
    assert manifest["files"]["words.json"] == f"curriculum/{version}/words.json"


@pytest.mark.asyncio
async def test_s3_error_propagation():
    storage = S3(Settings(session_secret="s" * 32))
    storage._client = AsyncMock()
    assert await storage.file_exists("object")
    storage._client.head_object.side_effect = ClientError({"Error": {"Code": "404"}}, "HeadObject")
    assert not await storage.file_exists("object")
    storage._client.head_object.side_effect = ClientError({"Error": {"Code": "403"}}, "HeadObject")
    with pytest.raises(ClientError):
        await storage.file_exists("object")
    await storage.check_bucket()
    storage._client.head_bucket.assert_awaited_once_with(Bucket="eng-materials")


@pytest.mark.asyncio
async def test_tts_cache():
    from backend.app.integrations.speech.service import TTSService

    provider = AsyncMock()
    provider.version = "test"
    provider.synthesize.return_value = b"RIFF-test"
    service = TTSService(provider)
    assert await service.audio("hello", "en") == b"RIFF-test"
    assert await service.audio("hello", "en") == b"RIFF-test"
    provider.synthesize.assert_awaited_once_with("hello", language="en")
    await service.audio("hello", "ru")
    assert provider.synthesize.await_count == 2


@pytest.mark.parametrize(
    "svg",
    [
        '<svg viewBox="0 0 10 10"><script>alert(1)</script></svg>',
        '<svg viewBox="0 0 10 10" onload="alert(1)"/>',
        '<svg viewBox="0 0 10 10"><rect fill="url(https://evil.example/x)"/></svg>',
        '<svg viewBox="0 0 10 10"><foreignObject/></svg>',
        '<!DOCTYPE svg [<!ENTITY x SYSTEM "file:///etc/passwd">]><svg viewBox="0 0 10 10">&x;</svg>',
    ],
)
def test_svg_safety(svg):
    from backend.app.integrations.ai.svg import sanitize_svg

    with pytest.raises(ValueError):
        sanitize_svg(svg)
