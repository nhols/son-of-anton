"""Writes files to a Cloudflare R2 bucket."""

from collections.abc import Callable

import boto3

Put = Callable[[str, bytes], object]  # file name, contents


def store(
    endpoint: str,
    key_id: str,
    secret: str,
    bucket: str,
    prefix: str,
    content_type: str,
) -> Put:
    """A function that writes `prefix/name` in the bucket."""
    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=key_id,
        aws_secret_access_key=secret,
        region_name="auto",
    )
    return lambda name, body: client.put_object(
        Bucket=bucket,
        Key=f"{prefix.strip('/')}/{name}",
        Body=body,
        ContentType=content_type,
        CacheControl="no-store",
    )
