from asyncio import Lock
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import botocore.config
from aioboto3.session import Session
from botocore.exceptions import ClientError
from loguru import logger

from backend.app.core.config import Settings


class S3:
    """Асинхронный клиент S3-compatible object storage."""

    def __init__(self, settings: Settings) -> None:
        self.bucket = settings.s3_bucket
        self.endpoint_url = settings.s3_endpoint_url
        self.access_key = settings.s3_access_key.get_secret_value()
        self.secret_key = settings.s3_secret_key.get_secret_value()
        self.region = settings.s3_region
        self.use_ssl = urlparse(self.endpoint_url).scheme == "https"
        self.config = botocore.config.Config(
            s3={"addressing_style": "path"},
            connect_timeout=2,
            read_timeout=4,
            retries={"total_max_attempts": 2, "mode": "standard"},
        )
        self.session = Session()
        self._context = None
        self._client = None
        self._lock = Lock()

    async def init(self) -> "S3":
        async with self._lock:
            if self._client is not None:
                return self
            context = self.session.client(
                "s3",
                endpoint_url=self.endpoint_url,
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                region_name=self.region,
                use_ssl=self.use_ssl,
                config=self.config,
            )
            self._client = await context.__aenter__()
            self._context = context
        return self

    async def close(self) -> None:
        if self._context is None:
            return

        await self._context.__aexit__(
            None,
            None,
            None,
        )

        self._context = None
        self._client = None

    async def __aenter__(self) -> "S3":
        return await self.init()

    async def __aexit__(
        self,
        exc_type,
        exc_val,
        exc_tb,
    ) -> None:
        await self.close()

    async def _get_client(self):
        if self._client is None:
            await self.init()

        return self._client

    async def delete_file(
        self,
        key: str,
    ) -> None:
        client = await self._get_client()

        await client.delete_object(
            Bucket=self.bucket,
            Key=key,
        )

    async def get_object(
        self,
        key: str,
    ) -> dict:
        client = await self._get_client()

        return await client.get_object(
            Bucket=self.bucket,
            Key=key,
        )

    async def file_exists(
        self,
        key: str,
    ) -> bool:
        client = await self._get_client()

        try:
            await client.head_object(Bucket=self.bucket, Key=key)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
        return True

    async def head_object(
        self,
        key: str,
    ) -> dict:
        client = await self._get_client()

        return await client.head_object(
            Bucket=self.bucket,
            Key=key,
        )

    async def read_file(
        self,
        key: str,
    ) -> bytes:
        client = await self._get_client()

        response = await client.get_object(
            Bucket=self.bucket,
            Key=key,
        )

        async with response["Body"] as stream:
            body = await stream.read()

        logger.bind(
            s3_operation="read_file",
            bucket=self.bucket,
            key=key,
            body_bytes=len(body),
            content_length=response.get("ContentLength"),
            etag=response.get("ETag"),
        ).debug("Чтение объекта S3 завершено")
        return body

    async def download(
        self,
        key: str,
        path: Path | None = None,
        overwrite: bool = False,
    ) -> Path:
        target = path or Path(Path(key).name)

        if target.is_file() and not overwrite:
            return target

        target.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        data = await self.read_file(
            key,
        )

        target.write_bytes(
            data,
        )

        return target

    async def upload(
        self,
        key: str | Path,
        path: Path | str,
    ) -> str:
        return await self.save_file(
            key=key,
            data=Path(path).read_bytes(),
        )

    async def download_to_path(
        self,
        key: str,
        path: Path | str,
    ) -> Path:
        """Скачивает объект потоково на диск без загрузки всего файла в RAM."""
        client = await self._get_client()
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        await client.download_file(self.bucket, key, str(target))
        return target

    async def upload_path(
        self,
        key: str | Path,
        path: Path | str,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Загружает большой файл потоково, минуя Python bytes payload."""
        client = await self._get_client()
        # Один PUT с файловым потоком вместо загрузки всего файла в память.
        with open(path, "rb") as stream:
            await client.put_object(
                Bucket=self.bucket,
                Key=str(key),
                Body=stream,
                ContentType=content_type,
            )
        return str(key)

    async def save_file(
        self,
        key: str | Path,
        data: bytes | BytesIO,
        content_type: str = "application/octet-stream",
        make_temp_url: bool = False,
        expires_in: int = 0,
    ) -> str:
        if make_temp_url and expires_in <= 0:
            raise ValueError("expires_in должен быть положительным")
        client = await self._get_client()
        key = str(key)

        body = data.getvalue() if isinstance(data, BytesIO) else data

        response = await client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=body,
            ContentType=content_type,
        )

        logger.bind(
            s3_operation="save_file",
            bucket=self.bucket,
            key=key,
            body_bytes=len(body),
            etag=response.get("ETag"),
        ).debug("Запись объекта S3 завершена")

        if make_temp_url:
            return await self.generate_presigned_url(
                key=key,
                expires_in=expires_in,
            )

        return key

    async def check_bucket(self) -> None:
        """Проверяет доступ к приватному бакету без перечисления объектов."""
        client = await self._get_client()
        await client.head_bucket(Bucket=self.bucket)

    async def get_file_size(
        self,
        key: str,
    ) -> int:
        response = await self.head_object(
            key,
        )

        return int(
            response.get(
                "ContentLength",
                0,
            )
        )

    async def generate_presigned_url(
        self,
        key: str,
        expires_in: int = 3600,
    ) -> str:
        client = await self._get_client()

        return await client.generate_presigned_url(
            ClientMethod="get_object",
            Params={
                "Bucket": self.bucket,
                "Key": key,
            },
            ExpiresIn=expires_in,
        )

    async def stream_file(
        self,
        key: str,
        chunk_size: int = 64 * 1024,
    ):
        client = await self._get_client()

        response = await client.get_object(
            Bucket=self.bucket,
            Key=key,
        )

        async with response["Body"] as stream:
            # Для разных S3-транспортов поток доступен напрямую или через content.
            reader = getattr(stream, "content", stream)
            while True:
                chunk = await reader.read(chunk_size)
                if not chunk:
                    break
                yield chunk
