"""S3 or Cloudflare R2 storage (MinIO locally), through boto3 run in a thread.

Phase: 3
"""

import asyncio
from typing import Any

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings
from app.core.storage_urls import public_url
from app.integrations.storage.base import Storage

PRIVATE_PREFIX = "private/"


class S3Storage(Storage):
    def __init__(self, bucket: str | None = None) -> None:
        s = get_settings()
        self.bucket = bucket or s.S3_PUBLIC_BUCKET
        self.private_bucket = s.S3_PRIVATE_BUCKET
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=s.S3_ENDPOINT,
            aws_access_key_id=s.S3_ACCESS_KEY,
            aws_secret_access_key=s.S3_SECRET_KEY,
            region_name=s.S3_REGION,
            config=Config(signature_version="s3v4"),
        )

    def _bucket(self, key: str) -> str:
        """Keys under private/ never go to the public bucket."""
        return self.private_bucket if key.startswith(PRIVATE_PREFIX) else self.bucket

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        await asyncio.to_thread(
            self._client.put_object,
            Bucket=self._bucket(key),
            Key=key,
            Body=data,
            ContentType=content_type,
        )

    async def get(self, key: str) -> bytes | None:
        def read() -> bytes | None:
            try:
                body: bytes = self._client.get_object(Bucket=self._bucket(key), Key=key)[
                    "Body"
                ].read()
                return body
            except ClientError:
                return None

        return await asyncio.to_thread(read)

    async def size(self, key: str) -> int | None:
        def head() -> int | None:
            try:
                return int(
                    self._client.head_object(Bucket=self._bucket(key), Key=key)["ContentLength"]
                )
            except ClientError:
                return None

        return await asyncio.to_thread(head)

    async def delete(self, key: str) -> None:
        await asyncio.to_thread(self._client.delete_object, Bucket=self._bucket(key), Key=key)

    async def presign_put(self, key: str, content_type: str, expires_seconds: int) -> str:
        url: str = await asyncio.to_thread(
            self._client.generate_presigned_url,
            "put_object",
            Params={"Bucket": self._bucket(key), "Key": key, "ContentType": content_type},
            ExpiresIn=expires_seconds,
        )
        return url

    async def get_url(self, key: str) -> str:
        return public_url(key) or key

    async def presign_get(self, key: str, expires_seconds: int, filename: str) -> str:
        url: str = await asyncio.to_thread(
            self._client.generate_presigned_url,
            "get_object",
            Params={
                "Bucket": self._bucket(key),
                "Key": key,
                "ResponseContentDisposition": f'attachment; filename="{filename}"',
            },
            ExpiresIn=expires_seconds,
        )
        return url
