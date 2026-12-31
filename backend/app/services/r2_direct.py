"""S3-compatible (Cloudflare R2 & Tencent Cloud COS) SigV4 presigned URL generator for HTTP 302 direct playback.

Pure Python standard library implementation (no boto3 overhead on 1C1G servers).
Maps files under `R2_MOUNT_PREFIX` (e.g. `/media-r2/...`) or `COS_MOUNT_PREFIX` (e.g. `/media-cos/...`)
to time-limited signed HTTPS URLs so video traffic bypasses the app server.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional, Tuple
from urllib.parse import quote, urlparse

from ..core.config import settings


def _hmac_sha256(key: bytes, msg: str) -> bytes:
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def _rfc3986_quote(val: str) -> str:
    return quote(str(val), safe="-_.~")


def _encode_s3_path(bucket: str, object_key: str, *, virtual_hosted: bool = False) -> str:
    segs = []
    if not virtual_hosted:
        segs.append(_rfc3986_quote(bucket.strip("/")))
    for part in object_key.lstrip("/").split("/"):
        if part == "":
            continue
        segs.append(_rfc3986_quote(part))
    return "/" + "/".join(segs)


def presign_s3_get(
    *,
    endpoint: str,
    bucket: str,
    object_key: str,
    access_key: str,
    secret_key: str,
    region: str = "auto",
    virtual_hosted: bool = False,
    content_type: str = "",
    expires: int = 7200,
) -> str:
    """Return an AWS SigV4 presigned GET URL for an S3-compatible object (R2 or Tencent COS)."""
    endpoint = (endpoint or "").strip().rstrip("/")
    bucket = (bucket or "").strip().strip("/")
    access_key = (access_key or "").strip()
    secret_key = (secret_key or "").strip()
    region = (region or "auto").strip() or "auto"
    if not (endpoint and bucket and access_key and secret_key):
        raise ValueError("S3 credentials/endpoint incomplete")

    parsed = urlparse(endpoint)
    scheme = parsed.scheme or "https"
    host = parsed.netloc
    if not host:
        raise ValueError("Invalid S3 endpoint")

    ttl = max(60, min(int(expires or 7200), 604800))

    now = datetime.now(timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    date_stamp = now.strftime("%Y%m%d")
    service = "s3"
    credential_scope = f"{date_stamp}/{region}/{service}/aws4_request"

    canonical_uri = _encode_s3_path(bucket, object_key, virtual_hosted=virtual_hosted)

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


def presign_r2_get(
    object_key: str,
    *,
    content_type: str = "",
    expires: Optional[int] = None,
) -> str:
    """Return an AWS SigV4 presigned GET URL for an object in the configured Cloudflare R2 bucket."""
    return presign_s3_get(
        endpoint=settings.R2_ENDPOINT,
        bucket=settings.R2_BUCKET,
        object_key=object_key,
        access_key=settings.R2_ACCESS_KEY_ID,
        secret_key=settings.R2_SECRET_ACCESS_KEY,
        region="auto",
        virtual_hosted=False,
        content_type=content_type,
        expires=int(expires if expires is not None else (settings.R2_PRESIGN_TTL or 7200)),
    )


def presign_cos_get(
    object_key: str,
    *,
    content_type: str = "",
    expires: Optional[int] = None,
) -> str:
    """Return an AWS SigV4 presigned GET URL for an object in the configured Tencent Cloud COS bucket."""
    bucket = (settings.COS_BUCKET or "").strip().strip("/")
    region = (settings.COS_REGION or "").strip()
    endpoint = (settings.COS_ENDPOINT or "").strip().rstrip("/")
    if not endpoint and bucket and region:
        endpoint = f"https://{bucket}.cos.{region}.myqcloud.com"
    return presign_s3_get(
        endpoint=endpoint,
        bucket=bucket,
        object_key=object_key,
        access_key=settings.COS_SECRET_ID,
        secret_key=settings.COS_SECRET_KEY,
        region=region,
        virtual_hosted=True,
        content_type=content_type,
        expires=int(expires if expires is not None else (settings.COS_PRESIGN_TTL or 7200)),
    )


def _norm_posix(p: str) -> str:
    return (p or "").replace("\\", "/").rstrip("/")


def _extract_relative_key(file_path: Path | str, prefix: str) -> Optional[str]:
    norm_prefix = _norm_posix(prefix)
    if not norm_prefix:
        return None
    full = _norm_posix(str(file_path))
    if not full.startswith(norm_prefix + "/"):
        return None
    key = full[len(norm_prefix) + 1 :].lstrip("/")
    return key or None


def resolve_direct_url(
    file_path: Path | str,
    *,
    content_type: str = "",
) -> Tuple[Optional[str], str]:
    """Return (presigned_url, provider) for R2 or Tencent COS if enabled and path matches."""
    # 1. Cloudflare R2
    if getattr(settings, "R2_DIRECT_ENABLED", False) and (
        (settings.R2_ENDPOINT or "").strip()
        and (settings.R2_BUCKET or "").strip()
        and (settings.R2_ACCESS_KEY_ID or "").strip()
        and (settings.R2_SECRET_ACCESS_KEY or "").strip()
    ):
        key = _extract_relative_key(file_path, getattr(settings, "R2_MOUNT_PREFIX", "/media-r2"))
        if key:
            return presign_r2_get(key, content_type=content_type), "r2"

    # 2. Tencent Cloud COS
    if getattr(settings, "COS_DIRECT_ENABLED", False) and (
        (settings.COS_BUCKET or "").strip()
        and (settings.COS_REGION or "").strip()
        and (settings.COS_SECRET_ID or "").strip()
        and (settings.COS_SECRET_KEY or "").strip()
    ):
        key = _extract_relative_key(file_path, getattr(settings, "COS_MOUNT_PREFIX", "/media-cos"))
        if key:
            return presign_cos_get(key, content_type=content_type), "cos"

    return None, ""


def resolve_r2_direct_url(
    file_path: Path | str,
    *,
    content_type: str = "",
) -> Optional[str]:
    """Backward-compatible wrapper returning URL only."""
    url, _ = resolve_direct_url(file_path, content_type=content_type)
    return url
