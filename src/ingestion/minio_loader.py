import io
import logging
import tempfile
from pathlib import Path
from typing import Generator

from minio import Minio
from minio.error import S3Error

from src.config import settings

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".docx", ".pptx", ".md"}


class MinIOLoader:
    def __init__(self):
        self.client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        self.bucket = settings.minio_bucket

    def ensure_bucket(self) -> None:
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)
            logger.info("Created bucket: %s", self.bucket)

    def list_objects(self, prefix: str = "") -> list[dict]:
        objects = []
        try:
            for obj in self.client.list_objects(self.bucket, prefix=prefix, recursive=True):
                ext = Path(obj.object_name).suffix.lower()
                if ext in SUPPORTED_EXTENSIONS:
                    objects.append({
                        "name": obj.object_name,
                        "size": obj.size,
                        "last_modified": obj.last_modified,
                        "etag": obj.etag,
                    })
        except S3Error as e:
            logger.error("Failed to list objects: %s", e)
            raise
        return objects

    def download_object(self, object_name: str) -> tuple[str, dict]:
        """Download an object to a temp file and return (file_path, metadata)."""
        ext = Path(object_name).suffix.lower()
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
            try:
                response = self.client.get_object(self.bucket, object_name)
                tmp.write(response.read())
                tmp.flush()
                metadata = {
                    "source": object_name,
                    "bucket": self.bucket,
                    "file_type": ext.lstrip("."),
                }
                logger.info("Downloaded: %s -> %s", object_name, tmp.name)
                return tmp.name, metadata
            except S3Error as e:
                logger.error("Failed to download %s: %s", object_name, e)
                raise

    def upload_object(self, file_path: str, object_name: str, content_type: str = "application/octet-stream") -> None:
        """Upload a local file to MinIO."""
        self.ensure_bucket()
        self.client.fput_object(self.bucket, object_name, file_path, content_type=content_type)
        logger.info("Uploaded %s -> %s/%s", file_path, self.bucket, object_name)

    def upload_bytes(self, data: bytes, object_name: str, content_type: str = "text/plain") -> None:
        """Upload raw bytes to MinIO."""
        self.ensure_bucket()
        self.client.put_object(
            self.bucket,
            object_name,
            io.BytesIO(data),
            length=len(data),
            content_type=content_type,
        )
        logger.info("Uploaded bytes -> %s/%s", self.bucket, object_name)
