"""Реальная локальная транскрибация эталонной записи Vosk в четырёх форматах."""

import asyncio
import sys
from pathlib import Path

from backend.app.integrations.speech.local_stt import LocalSTTProvider


async def main():
    provider = LocalSTTProvider(Path(sys.argv[1]))
    source = Path(sys.argv[2]).read_bytes()
    try:
        formats = (
            ("audio/wav", "pcm_s16le", "wav", []),
            ("audio/webm", "libopus", "webm", []),
            ("audio/ogg", "libopus", "ogg", []),
            ("audio/mp4", "aac", "mp4", ["-movflags", "frag_keyframe+empty_moov"]),
        )
        for mime, encoder, format_name, extra in formats:
            proc = await asyncio.create_subprocess_exec(
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "wav",
                "-i",
                "pipe:0",
                "-c:a",
                encoder,
                *extra,
                "-f",
                format_name,
                "pipe:1",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
            )
            data, _ = await proc.communicate(source)
            assert proc.returncode == 0
            text = await provider.transcribe(data, language="ru", mime=mime)
            # Эталон test.wav из официальной публикации модели, не синтетическая речь.
            assert "вершок" in text and "давно" in text, (mime, text)
            print(f"Vosk: {mime} — распознана контрольная запись")
    finally:
        provider.close()


if __name__ == "__main__":
    asyncio.run(main())
