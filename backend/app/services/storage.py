"""S3 / MinIO object storage client for CSV uploads."""

import boto3
from botocore.client import Config
from botocore.exceptions import ClientError

from app.core.config import get_settings

settings = get_settings()


def get_s3_client():
    """Return a boto3 S3 client. Works with both MinIO and real AWS S3."""
    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,  # None => real AWS
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        config=Config(signature_version="s3v4"),
    )


def ensure_bucket() -> None:
    """Create the upload bucket if it does not exist (idempotent)."""
    client = get_s3_client()
    try:
        client.head_bucket(Bucket=settings.s3_bucket)
    except ClientError:
        client.create_bucket(Bucket=settings.s3_bucket)


def upload_csv(key: str, body: bytes, content_type: str = "text/csv") -> None:
    """Upload raw bytes to the bucket under the given key."""
    upload_object(key, body, content_type)


def upload_object(key: str, body: bytes, content_type: str = "application/octet-stream") -> None:
    """Upload raw bytes to the bucket under the given key (any content type).

    Used for both CSV uploads and agent-generated artifacts (figure JSON,
    generated CSVs).
    """
    client = get_s3_client()
    client.put_object(
        Bucket=settings.s3_bucket,
        Key=key,
        Body=body,
        ContentType=content_type,
    )


def download_object(key: str) -> bytes:
    """Fetch the raw bytes stored under the given key."""
    client = get_s3_client()
    return client.get_object(Bucket=settings.s3_bucket, Key=key)["Body"].read()


def delete_object(key: str) -> None:
    client = get_s3_client()
    client.delete_object(Bucket=settings.s3_bucket, Key=key)
