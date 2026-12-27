"""Проверка работающего Compose через публичный frontend, без доступа к БД."""

import io
import json
import os
import time
import urllib.error
import urllib.request
import wave
from uuid import uuid4

WEB = f"http://127.0.0.1:{os.getenv('WEB_PORT', '8080')}"
API = f"http://127.0.0.1:{os.getenv('API_PORT', '8000')}"
token = ""


def request(path, method="GET", body=None, *, base=WEB, binary=False):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        base + path,
        headers=headers,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        data = res.read()
        return data if binary else json.loads(data)


for retry in range(60):
    try:
        assert request("/ready", base=API)["status"] == "ok"
        assert b"<html" in request("/", binary=True).lower()
        break
    except (OSError, ValueError, AssertionError):
        if retry == 59:
            raise
        time.sleep(2)

prefix = "/api/v1"
token = request(prefix + "/auth/dev", "POST", {"device_id": str(uuid4())})["access_token"]
lessons = request(prefix + "/lessons")
assert len(lessons) == 16 and lessons[0]["published"]
lesson = lessons[0]["id"]
exercises = request(f"{prefix}/lessons/{lesson}/exercises")
assert len(exercises) == 15
session = request(prefix + "/training/sessions", "POST")["id"]
exercise = exercises[0]["id"]
ticket = request(
    f"{prefix}/exercises/{exercise}/ticket", "POST",
    {"request_id": str(uuid4()), "session_id": session},
)
result = request(
    f"{prefix}/exercises/{exercise}/attempts", "POST",
    {"request_id": ticket["id"], "session_id": session, "answer": "am"},
)
assert result["status"] == "correct"
word = request(f"{prefix}/lessons/{lesson}/words")[0]["id"]
association = f"{prefix}/words/{word}/association"
image = request(association + "/image", "POST", {"request_id": str(uuid4())})
assert image["text"]
assert b"<svg" in request(f"{prefix}/images/{image['id']}", binary=True)
assert request(association)["image_id"] == image["id"]
assert request(prefix + "/words/personal")[0]["id"] == word
phrase = request(f"{prefix}/training/audio?lesson_id={lesson}")[0]["exercise_id"]
for language in ("ru", "en"):
    path = f"{prefix}/speech/phrases/{phrase}?language={language}"
    wav = request(path, binary=True)
    with wave.open(io.BytesIO(wav)) as audio:
        assert audio.getnframes() > 0
    assert request(path, binary=True) == wav
progress = request(prefix + "/progress")
assert progress["attempts"] == 1 and progress["personal_words"] == 1
print("Compose: frontend, API, БД, S3, задания, словарь, SVG и двуязычная TTS работают")
