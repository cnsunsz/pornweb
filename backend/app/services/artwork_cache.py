"""Local SSD artwork cache (WebP thumbnails + ETag/304) for posters, fanart, and actor photos.

Avoids repeatedly reading multi-MB images over rclone/FUSE or proxying remote URLs on every list load.
Gracefully falls back to raw cached bytes if Pillow is not installed.
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import logging
import os
import threading
import uuid
from pathlib import Path
from typing import Dict, Optional, Tuple

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, Response

logger = logging.getLogger("pornweb.artwork_cache")

CACHE_DIR = Path(
    os.environ.get(
        "MV_ARTWORK_CACHE_DIR",
        str(Path(__file__).resolve().parents[2] / "data" / "artwork_cache"),
    )
)

_MAX_WIDTH = {
    "poster": 600,
    "fanart": 1280,
    "actor": 360,
}

_WEBP_QUALITY = 82

# Single-flight locks keyed by "{kind}_{safe_id}_{src_hash}" so concurrent requests
# for the same uncached poster build it once instead of racing on disk/rclone.
_INFLIGHT_LOCKS: Dict[str, asyncio.Lock] = {}


def _get_lock(key: str) -> asyncio.Lock:
    lock = _INFLIGHT_LOCKS.get(key)
    if lock is None:
        if len(_INFLIGHT_LOCKS) > 2048:
            # Prune unlocked entries to bound memory on 1C1G hosts
            for k in [k for k, v in _INFLIGHT_LOCKS.items() if not v.locked()]:
                _INFLIGHT_LOCKS.pop(k, None)
        lock = asyncio.Lock()
        _INFLIGHT_LOCKS[key] = lock
    return lock

_MIME_MAP = {
    ".webp": "image/webp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".bmp": "image/bmp",
    ".gif": "image/gif",
}

try:
    from PIL import Image, ImageOps

    _HAS_PIL = True
except Exception:
    Image = None  # type: ignore
    ImageOps = None  # type: ignore
    _HAS_PIL = False


def _source_hash(source: str) -> str:
    return hashlib.sha1((source or "").encode("utf-8", errors="replace")).hexdigest()[:14]


def _safe_id(raw_id: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in str(raw_id))
    return cleaned[:48] or "item"


def _find_cached(kind: str, item_id: str, src_hash: str) -> Optional[Path]:
    prefix = f"{kind}_{_safe_id(item_id)}_{src_hash}."
    if not CACHE_DIR.is_dir():
        return None
    for ext in ("webp", "jpg", "jpeg", "png", "gif"):
        p = CACHE_DIR / f"{prefix}{ext}"
        if p.is_file() and p.stat().st_size > 0:
            return p
    return None


def invalidate_media_artwork(media_id: int) -> None:
    """Remove cached poster/fanart files for a media item after re-scrape or delete."""
    if not CACHE_DIR.is_dir():
        return
    prefixes = (f"poster_{media_id}_", f"fanart_{media_id}_")
    try:
        for p in CACHE_DIR.iterdir():
            if p.is_file() and p.name.startswith(prefixes):
                try:
                    p.unlink()
                except OSError:
                    pass
    except OSError:
        pass


def invalidate_actor_artwork(name: str) -> None:
    if not CACHE_DIR.is_dir():
        return
    key = hashlib.sha1((name or "").strip().lower().encode("utf-8", errors="replace")).hexdigest()[:14]
    prefix = f"actor_{key}_"
    try:
        for p in CACHE_DIR.iterdir():
            if p.is_file() and p.name.startswith(prefix):
                try:
                    p.unlink()
                except OSError:
                    pass
    except OSError:
        pass


def _encode_image_bytes(raw: bytes, kind: str, fallback_ext: str = ".jpg") -> Tuple[bytes, str]:
    if not _HAS_PIL:
        ext = fallback_ext if fallback_ext in _MIME_MAP else ".jpg"
        return raw, ext
    try:
        with Image.open(io.BytesIO(raw)) as im:
            im = ImageOps.exif_transpose(im)
            max_w = _MAX_WIDTH.get(kind, 600)
            if im.width > max_w and im.width > 0:
                new_h = max(1, int(im.height * (max_w / float(im.width))))
                im = im.resize((max_w, new_h), Image.Resampling.LANCZOS)
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGB")
            buf = io.BytesIO()
            im.save(buf, format="WEBP", quality=_WEBP_QUALITY, method=4)
            out = buf.getvalue()
            if out:
                return out, ".webp"
    except Exception as exc:
        logger.debug("PIL convert failed (%s), using raw bytes: %s", kind, exc)
    ext = fallback_ext if fallback_ext in _MIME_MAP else ".jpg"
    return raw, ext


def _write_cache_atomic(kind: str, item_id: str, src_hash: str, data: bytes, ext: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    ext = ext if ext.startswith(".") else f".{ext}"
    dest = CACHE_DIR / f"{kind}_{_safe_id(item_id)}_{src_hash}{ext}"
    tmp = CACHE_DIR / f".{dest.name}.{os.getpid()}.{threading.get_ident()}.{uuid.uuid4().hex[:8]}.tmp"
    try:
        tmp.write_bytes(data)
        os.replace(tmp, dest)
    except Exception:
        try:
            if tmp.exists():
                tmp.unlink()
        except OSError:
            pass
        raise
    return dest


def _read_and_cache_local(local_path: Path, kind: str, item_id: str, src_hash: str) -> Optional[Path]:
    cached = _find_cached(kind, item_id, src_hash)
    if cached is not None:
        return cached
    if not local_path.is_file():
        return None
    raw = local_path.read_bytes()
    if not raw:
        return None
    data, ext = _encode_image_bytes(raw, kind, fallback_ext=local_path.suffix.lower() or ".jpg")
    return _write_cache_atomic(kind, item_id, src_hash, data, ext)


async def get_or_build_local(
    local_path: Path,
    kind: str,
    item_id: str,
    source_key: str,
) -> Optional[Path]:
    src_hash = _source_hash(source_key)
    cached = _find_cached(kind, item_id, src_hash)
    if cached is not None:
        return cached
    key = f"{kind}_{_safe_id(item_id)}_{src_hash}"
    async with _get_lock(key):
        cached = _find_cached(kind, item_id, src_hash)
        if cached is not None:
            return cached
        return await asyncio.to_thread(_read_and_cache_local, local_path, kind, item_id, src_hash)


def _ext_from_content_type(ctype: str) -> str:
    c = (ctype or "").lower()
    if "webp" in c:
        return ".webp"
    if "png" in c:
        return ".png"
    if "gif" in c:
        return ".gif"
    return ".jpg"


async def get_or_build_remote(
    url: str,
    kind: str,
    item_id: str,
    referer: str = "",
) -> Optional[Path]:
    src_hash = _source_hash(url)
    cached = _find_cached(kind, item_id, src_hash)
    if cached is not None:
        return cached

    key = f"{kind}_{_safe_id(item_id)}_{src_hash}"
    async with _get_lock(key):
        cached = _find_cached(kind, item_id, src_hash)
        if cached is not None:
            return cached

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            ),
            "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        }
        if referer:
            headers["Referer"] = referer

        try:
            async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
                r = await client.get(url, headers=headers)
                if r.status_code != 200 or not r.content:
                    return None
                raw = r.content
                fallback_ext = _ext_from_content_type(r.headers.get("content-type") or "")
        except Exception:
            return None

        def _convert_and_save() -> Path:
            data, ext = _encode_image_bytes(raw, kind, fallback_ext=fallback_ext)
            return _write_cache_atomic(kind, item_id, src_hash, data, ext)

        return await asyncio.to_thread(_convert_and_save)


def cached_file_response(
    request: Request,
    path: Path,
    *,
    max_age: int = 86400,
) -> Response:
    if not path or not path.is_file():
        raise HTTPException(status_code=404, detail="图片不存在")
    st = path.stat()
    etag = f'"{path.name}-{st.st_size}-{int(st.st_mtime)}"'
    inm = (request.headers.get("if-none-match") or "").strip()
    headers = {
        "ETag": etag,
        "Cache-Control": f"private, max-age={max_age}",
    }
    if inm and (inm == etag or inm == f"W/{etag}"):
        return Response(status_code=304, headers=headers)
    mt = _MIME_MAP.get(path.suffix.lower(), "image/webp")
    return FileResponse(str(path), media_type=mt, headers=headers)
