import os
from functools import lru_cache

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import HTTPException

from app.models.inventory import Reconciliation


@lru_cache(maxsize=1)
def s3_client():
    return boto3.client("s3", config=Config(signature_version="s3v4", connect_timeout=3, read_timeout=5))


def archive_reconciliation(record: Reconciliation, payload: bytes) -> str:
    bucket = os.getenv("ITAM_ARCHIVE_BUCKET")
    if not bucket:
        raise HTTPException(503, "Reconciliation archive is unavailable")
    key = f"reconciliations/{record.id}.json"
    try:
        client = s3_client()
        client.put_object(
            Bucket=bucket, Key=key, Body=payload, ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        return client.generate_presigned_url(
            "get_object",
            Params={
                "Bucket": bucket, "Key": key,
                "ResponseContentDisposition": f'attachment; filename="{record.id}.json"',
            },
            ExpiresIn=300,
        )
    except (BotoCoreError, ClientError) as exc:
        raise HTTPException(502, "Reconciliation archive storage is unavailable") from exc
