"""Cloudflare R2 (S3-compatible) SigV4 presigned URL generator for HTTP 302 direct playback.

Pure Python standard library implementation (no boto3 overhead on 1C1G servers).
Maps files under `R2_MOUNT_PREFIX` (e.g. `/media-r2/...`) to time-limited signed R2 URLs.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import quote, urlparse

from ..core.config import settings


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _rfc3986_quote(val: str) -> str:
    return quote(str(val), safe="-_.~")


def _encode_s3_path(bucket: str, object_key: str) -> str:
    segs = [_rfc3986_quote(bucket.strip("/"))]
    for part in object_key.lstrip("/").split("/"):
        if part == "":
            continue
        segs.append(_rfc3986_quote(part))
    return "/" + "/".join(segs)


def presign_r2_get(
    object_key: str,
    *,
    content_type: str = "",
    expires: Optional[int] = None,
) -> str:
    """Return an AWS SigV4 presigned GET URL for an object in the configured R2 bucket."""
    endpoint = (settings.R2_ENDPOINT or "").strip().rstrip("/")
    bucket = (settings.R2_BUCKET or "").strip().strip("/")
    access_key = (settings.R2_ACCESS_KEY_ID or "").strip()
    secret_key = (settings.R2_SECRET_ACCESS_KEY or "").strip()
    if not (endpoint and bucket and access_key and secret_key):
        raise ValueError("R2 credentials/endpoint incomplete")

    parsed = urlparse(endpoint)
    scheme = parsed.scheme or "https"
    host = parsed.netloc
    if not host:
        raise ValueError("Invalid R2_ENDPOINT")

    ttl = int(expires if expires is not None else (settings.R2_PRESIGN_TTL or 7200))
    ttl = max(60, min(ttl, 604800))

    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    region = "auto"
    service = "s3"
    credential_scope = f"{date_stamp}/{region}/{service}/aws4_request"

    canonical_uri = _encode_s3_path(bucket, object_key)

    query_params = [
        ("X-Amz-Algorithm", "AWS4-HMAC-SHA256"),
        ("X-Amz-Credential", f"{access_key}/{credential_scope}"),
        ("X-Amz-Date", amz_date),
        ("X-Amz-Expires", str(ttl)),
        ("X-Amz-SignedHeaders", "host"),
    ]
    if content_type:
        query_params.append(("response-content-type", content_type))
    query_params.sort(key=lambda kv: kv[0])

    canonical_querystring = "&".join(
        f"{_rfc3986_quote(k)}={_rfc3986_quote(v)}" for k, v in query_params
    )
    canonical_headers = f"host:{host}\n"
    signed_headers = "host"
    payload_hash = "UNSIGNED-PAYLOAD"

    canonical_request = "\n".join(
        [
            "GET",
            canonical_uri,
            canonical_querystring,
            canonical_headers,
            signed_headers,
            payload_hash,
        ]
    )

    string_to_sign = "\n".join(
        [
            "AWS4-HMAC-SHA256",
            amz_date,
            credential_scope,
            hashlib.sha256(canonical_request.encode("utf-8")).hexdigest(),
        ]
    )

    k_date = _hmac_sha256(("AWS4" + secret_key).encode("utf-8"), date_stamp)
    k_region = _hmac_sha256(k_date, region)
    k_service = _hmac_sha256(k_region, service)
    k_signing = _hmac_sha256(k_service, "aws4_request")
    signature = hmac.new(k_signing, string_to_sign.encode("utf-8"), hashlib.sha256).hexdigest()

    return f"{scheme}://{host}{canonical_uri}?{canonical_querystring}&X-Amz-Signature={signature}"


def _norm_posix(p: str) -> str:
    return (p or "").replace("\\", "/").rstrip("/")


def resolve_r2_direct_url(
    file_path: Path | str,
    *,
    content_type: str = "",
) -> Optional[str]:
    """If R2 direct playback is enabled and file_path sits under R2_MOUNT_PREFIX, return signed URL."""
    if not getattr(settings, "R2_DIRECT_ENABLED", False):
        return None
    if not (
        (settings.R2_ENDPOINT or "").strip()
        and (settings.R2_BUCKET or "").strip()
        and (settings.R2_ACCESS_KEY_ID or "").strip()
        and (settings.R2_SECRET_ACCESS_KEY or "").strip()
    ):
        return None

    prefix = _norm_posix(getattr(settings, "R2_MOUNT_PREFIX", "/media-r2"))
    if not prefix:
        return None

    full = _norm_posix(str(file_path))
    if not full.startswith(prefix + "/"):
        return None

    object_key = full[len(prefix) + 1 :].lstrip("/")
    if not object_key:
        return None

    return presign_r2_get(object_key, content_type=content_type)
