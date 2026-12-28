"""Приватные снимки учебных материалов; PostgreSQL остаётся источником данных API."""

import hashlib
import json
from pathlib import Path

from backend.app.core.logging import logger


async def publish_curriculum(storage, path: Path) -> str:
    """Сохраняет неизменяемые версии, затем обновляет указатель на готовый снимок."""
    files = {name: (path / name).read_bytes() for name in ("course.json", "words.json")}
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
    version = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    keys = {name: f"curriculum/{version}/{name}" for name in files}
    for name, data in files.items():
        await storage.save_file(keys[name], data, content_type="application/json")
    manifest = json.dumps({"version": version, "files": keys, "sha256": hashes}, ensure_ascii=False)
    await storage.save_file(
        "curriculum/current.json", manifest.encode(), content_type="application/json"
    )
    logger.bind(bucket=storage.bucket, version=version, object_count=len(files)).info(
        "Снимок курса опубликован в S3"
    )
    return version
