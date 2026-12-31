import os
import asyncio
import json
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import StreamingResponse, FileResponse, Response, JSONResponse, RedirectResponse
from sqlalchemy.orm import Session
from sqlalchemy import select, func, or_, desc
from pydantic import BaseModel
from typing import Optional, List
from ..core.database import get_db
from ..core.config import settings
from ..models.media import MediaItem
from ..models.user import User
from ..models.progress import PlaybackProgress
from .deps import get_current_user, get_current_admin, require_media_access, assert_media_access
from ..services.library_acl import apply_media_acl_filter, assert_media_library_access, media_allowed
from ..services.scanner import scan_directory
from ..services.subtitles import (
    resolve_video_path,
    list_tracks as subtitle_list_tracks,
    find_track as subtitle_find_track,
    track_to_vtt,
    track_status as subtitle_track_status,
    prepare_track as subtitle_prepare_track,
    set_extract_yield_to_video as subtitle_set_extract_yield,
)
from ..services.avprobe import probe_file, probe_file_cached, schedule_background_probe
from ..services.web_remux import iter_web_remux, ffmpeg_available
from ..services.r2_direct import resolve_direct_url
from ..services.artwork_cache import (
    get_or_build_local as artwork_get_local,
    get_or_build_remote as artwork_get_remote,
    cached_file_response as artwork_file_response,
    invalidate_media_artwork,
)

router = APIRouter(prefix="/api/media", tags=["media"])

class MediaResponse(BaseModel):
    id: int
    title: str
    original_title: str
    plot: str
    year: Optional[int]
    genre: str
    rating: Optional[float]
    director: str
    cast_list: str
    poster_url: str
    fanart_url: str
    category: str
    filename: str
    file_path: str = ""
    file_size: int
    folder: str
    created_at: str
    extra_files: list = []
    duration: float = 0
    progress: float = 0
    progress_part: int = 0
    # Web playback hints (filled on detail; list may leave defaults)
    container: str = ""
    video_codec: str = ""
    audio_codec: str = ""
    audio_channels: int = 0
    needs_audio_remux: bool = False
    
    class Config:
        from_attributes = True

class MediaListResponse(BaseModel):
    items: List[MediaResponse]
    total: int
    page: int
    page_size: int

class ScanRequest(BaseModel):
    folder: str = ""

class ScanResponse(BaseModel):
    added: int = 0
    updated: int = 0
    total: int = 0
    removed: int = 0
    error: Optional[str] = None
    status: Optional[str] = None
    job_id: Optional[int] = None
    library_id: Optional[int] = None
    found: int = 0
    processed: int = 0
    message: Optional[str] = None
    phase: Optional[str] = None
    current: Optional[str] = None

def _parts(item: MediaItem) -> list:
    try:
        data = json.loads(item.extra_files or "[]")
        return data if isinstance(data, list) else []
    except Exception:
        return []

def _public_poster_url(item: MediaItem) -> str:
    """Always expose same-origin poster API path so browsers avoid Douban/TMDB hotlink blocks."""
    if (item.poster_url or "").strip():
        return f"/api/media/poster/{item.id}"
    return ""


def _public_fanart_url(item: MediaItem) -> str:
    if (item.fanart_url or "").strip():
        return f"/api/media/fanart/{item.id}"
    return ""



def _player_duration_plausible(item: MediaItem, player_dur: float) -> bool:
    """Reject HTML5/fMP4 garbage durations that would poison media_items.duration.

    Web remux (empty_moov fMP4 pipe) often reports a few seconds early on; writing
    that into media_items makes the progress bar stick at 0:06 forever.
    """
    try:
        d = float(player_dur or 0)
    except (TypeError, ValueError):
        return False
    if d <= 0 or not (d == d) or d == float("inf"):  # NaN/inf
        return False
    existing = float(item.duration or 0)
    # Never shrink a longer known duration
    if existing > 0 and d + 1.0 < existing:
        return False
    size = int(item.file_size or 0)
    # Large files cannot be a few seconds
    if size >= 50 * 1024 * 1024 and d < 60:
        return False
    # Reject absurd average bitrate (> ~200 Mbps for whole file)
    if size >= 1024 * 1024 and d > 0:
        min_sec = (size * 8.0) / 200_000_000.0
        if d < min_sec:
            return False
    return True


def _maybe_backfill_duration(db: Session, item: MediaItem, probe: Optional[dict]) -> float:
    """Prefer ffprobe duration when DB duration is missing or poisoned short."""
    probe = probe or {}
    try:
        probed = float(probe.get("duration") or 0)
    except (TypeError, ValueError):
        probed = 0.0
    cur = float(item.duration or 0)
    size = int(item.file_size or 0)
    poisoned = cur > 0 and cur < 60 and size >= 50 * 1024 * 1024
    if probed > 1 and (cur <= 0 or poisoned or (cur > 0 and probed > cur * 1.5 and cur < 120)):
        item.duration = probed
        try:
            db.commit()
            db.refresh(item)
        except Exception:
            try:
                db.rollback()
            except Exception:
                pass
            item.duration = probed
        return probed
    return cur


def _to_response(item: MediaItem, progress=None, probe: Optional[dict] = None) -> MediaResponse:
    probe = probe or {}
    # Heuristic for list cards: MKV without probe → prefer web remux path
    needs = bool(probe.get("needs_audio_remux"))
    if not probe.get("probed"):
        name = (item.filename or item.file_path or "").lower()
        if name.endswith(".mkv"):
            needs = True
    return MediaResponse(
        id=item.id, title=item.title or item.filename,
        original_title=item.original_title or "", plot=item.plot or "",
        year=item.year, genre=item.genre or "", rating=item.rating,
        director=item.director or "", cast_list=item.cast_list or "[]",
        poster_url=_public_poster_url(item), fanart_url=_public_fanart_url(item),
        category=item.category or "movie", filename=item.filename,
        file_path=item.file_path or "",
        file_size=item.file_size or 0, folder=item.folder or "/",
        created_at=item.created_at.isoformat() if item.created_at else "",
        extra_files=_parts(item),
        duration=float(item.duration or 0),
        progress=float(progress.position) if progress else 0,
        progress_part=int(progress.part) if progress else 0,
        container=str(probe.get("container") or ""),
        video_codec=str(probe.get("video_codec") or ""),
        audio_codec=str(probe.get("audio_codec") or ""),
        audio_channels=int(probe.get("audio_channels") or 0),
        needs_audio_remux=needs,
    )

@router.get("/list", response_model=MediaListResponse)
async def list_media(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: Optional[str] = None,
    search: Optional[str] = None,
    genre: Optional[str] = None,
    folder: Optional[str] = None,
    sort: str = Query("newest"),
    db: Session = Depends(get_db),
    user: User = Depends(require_media_access)
):
    # 媒体库按用户 ACL 过滤（管理员见全部）
    query = select(MediaItem)
    count_query = select(func.count(MediaItem.id))
    query = apply_media_acl_filter(query, db, user)
    count_query = apply_media_acl_filter(count_query, db, user)

    if category:
        query = query.where(MediaItem.category == category)
        count_query = count_query.where(MediaItem.category == category)
    
    if search:
        search_filter = or_(
            MediaItem.title.ilike(f"%{search}%"),
            MediaItem.filename.ilike(f"%{search}%"),
            MediaItem.director.ilike(f"%{search}%")
        )
        query = query.where(search_filter)
        count_query = count_query.where(search_filter)
    
    if genre:
        query = query.where(MediaItem.genre.ilike(f"%{genre}%"))
        count_query = count_query.where(MediaItem.genre.ilike(f"%{genre}%"))
    
    if folder:
        # 兼容 D:\foo 与 D:/foo
        folder_fwd = folder.replace("\\", "/")
        folder_bwd = folder.replace("/", "\\")
        query = query.where(or_(
            MediaItem.folder.startswith(folder),
            MediaItem.folder.startswith(folder_fwd),
            MediaItem.folder.startswith(folder_bwd),
        ))
        count_query = count_query.where(or_(
            MediaItem.folder.startswith(folder),
            MediaItem.folder.startswith(folder_fwd),
            MediaItem.folder.startswith(folder_bwd),
        ))
    
    if sort == "newest":
        query = query.order_by(desc(MediaItem.created_at))
    elif sort == "title":
        query = query.order_by(MediaItem.title)
    elif sort == "rating":
        query = query.order_by(desc(MediaItem.rating))
    elif sort == "year":
        query = query.order_by(desc(MediaItem.year))
    
    total_result = db.execute(count_query)
    total = total_result.scalar()
    
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = db.execute(query)
    items = result.scalars().all()
    prog_rows = db.execute(select(PlaybackProgress).where(PlaybackProgress.user_id == user.id))
    pmap = {p.media_id: p for p in prog_rows.scalars()}
    return MediaListResponse(
        items=[_to_response(i, pmap.get(i.id)) for i in items],
        total=total, page=page, page_size=page_size
    )

@router.get("/detail/{media_id}", response_model=MediaResponse)
async def get_detail(
    media_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_media_access)
):
    result = db.execute(
        select(MediaItem).where(MediaItem.id == media_id)
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="媒体不存在")
    assert_media_library_access(db, user, item)
    prow = db.execute(select(PlaybackProgress).where(
        PlaybackProgress.user_id == user.id, PlaybackProgress.media_id == media_id))
    probe = {}
    try:
        video = _resolve_media_video(item, 0)
        cached_probe = await asyncio.to_thread(probe_file_cached, video)
        if cached_probe:
            probe = cached_probe
            _maybe_backfill_duration(db, item, probe)
        else:
            # Never block detail page 10s+ waiting on rclone ffprobe; probe in background
            mid = item.id

            def _bg_backfill(res: dict) -> None:
                from ..core.database import SessionLocal
                s = SessionLocal()
                try:
                    row = s.execute(select(MediaItem).where(MediaItem.id == mid)).scalar_one_or_none()
                    if row:
                        _maybe_backfill_duration(s, row, res)
                finally:
                    s.close()

            schedule_background_probe(video, on_done=_bg_backfill)
    except Exception:
        probe = {}
    return _to_response(item, prow.scalar_one_or_none(), probe=probe)

async def _auth_user(request: Request, token: Optional[str], db: Session) -> Optional[User]:
    from ..core.security import decode_token
    user = None
    auth_header = request.headers.get("authorization", "")
    raw = None
    if auth_header.startswith("Bearer "):
        raw = auth_header[7:]
    elif token:
        raw = token
    if not raw:
        return None
    payload = decode_token(raw)
    if not payload:
        return None
    uid = payload.get("sub")
    if not uid:
        return None
    result = db.execute(select(User).where(User.id == int(uid)))
    return result.scalar_one_or_none()


def _guess_referer(url: str) -> str:
    u = (url or "").lower()
    if "douban" in u or "doubanio" in u:
        return "https://movie.douban.com/"
    if "tmdb" in u or "themoviedb" in u:
        return "https://www.themoviedb.org/"
    return "https://www.google.com/"


async def _proxy_remote_image(url: str, referer: str = ""):
    """Fetch remote artwork server-side and stream to client (avoids hotlink 418/blank)."""
    import httpx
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
                raise HTTPException(status_code=404, detail="远程海报不可用")
            ctype = (r.headers.get("content-type") or "image/jpeg").split(";")[0].strip()
            if not ctype.startswith("image/"):
                ctype = "image/jpeg"
            return StreamingResponse(
                iter([r.content]),
                media_type=ctype,
                headers={"Cache-Control": "public, max-age=86400"},
            )
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=404, detail="远程海报拉取失败")


@router.get("/poster/{media_id}")
async def get_poster(
    media_id: int,
    request: Request,
    token: str = Query(None),
    db: Session = Depends(get_db),
):
    user = await _auth_user(request, token, db)
    if not user:
        raise HTTPException(status_code=401, detail="未授权")
    assert_media_access(user)
    result = db.execute(
        select(MediaItem).where(MediaItem.id == media_id)
    )
    item = result.scalar_one_or_none()
    if not item or not item.poster_url:
        raise HTTPException(status_code=404, detail="海报不存在")
    assert_media_library_access(db, user, item)

    poster = item.poster_url.strip()
    if poster.startswith("http"):
        cached = await artwork_get_remote(
            poster, "poster", str(media_id), referer=_guess_referer(poster)
        )
        if cached:
            return artwork_file_response(request, cached)
        return await _proxy_remote_image(poster, referer=_guess_referer(poster))

    local_path = Path(poster) if os.path.isabs(poster) else (Path(settings.MEDIA_ROOT) / poster)
    cached = await artwork_get_local(local_path, "poster", str(media_id), poster)
    if cached:
        return artwork_file_response(request, cached)

    raise HTTPException(status_code=404, detail="海报文件不存在")

@router.get("/fanart/{media_id}")
async def get_fanart(
    media_id: int,
    request: Request,
    token: str = Query(None),
    db: Session = Depends(get_db),
):
    user = await _auth_user(request, token, db)
    if not user:
        raise HTTPException(status_code=401, detail="未授权")
    assert_media_access(user)
    result = db.execute(
        select(MediaItem).where(MediaItem.id == media_id)
    )
    item = result.scalar_one_or_none()
    if not item or not item.fanart_url:
        raise HTTPException(status_code=404, detail="背景图不存在")
    assert_media_library_access(db, user, item)

    fanart = item.fanart_url.strip()
    if fanart.startswith("http"):
        cached = await artwork_get_remote(
            fanart, "fanart", str(media_id), referer=_guess_referer(fanart)
        )
        if cached:
            return artwork_file_response(request, cached)
        return await _proxy_remote_image(fanart, referer=_guess_referer(fanart))

    local_path = Path(fanart) if os.path.isabs(fanart) else (Path(settings.MEDIA_ROOT) / fanart)
    cached = await artwork_get_local(local_path, "fanart", str(media_id), fanart)
    if cached:
        return artwork_file_response(request, cached)

    raise HTTPException(status_code=404, detail="背景图不存在")


class SubtitleTrack(BaseModel):
    id: str
    label: str
    language: str
    format: str
    source: str
    index: Optional[int] = None
    supported: bool = True
    unsupported_reason: Optional[str] = None
    cached: bool = False


class SubtitleStatusResponse(BaseModel):
    status: str
    cached: bool = False
    track_id: str = ""
    error: Optional[str] = None


class SubtitleListResponse(BaseModel):
    tracks: List[SubtitleTrack]


def _resolve_media_video(item: MediaItem, part: int = 0) -> Path:
    return resolve_video_path(
        item.file_path or "",
        settings.MEDIA_ROOT,
        _parts(item),
        part=part,
    )


@router.get("/subtitles/{media_id}", response_model=SubtitleListResponse)
async def list_subtitles(
    media_id: int,
    request: Request,
    token: str = Query(None),
    part: int = Query(0),
    db: Session = Depends(get_db),
):
    user = await _auth_user(request, token, db)
    if not user:
        raise HTTPException(status_code=401, detail="未授权")
    assert_media_access(user)
    result = db.execute(select(MediaItem).where(MediaItem.id == media_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="媒体不存在")
    assert_media_library_access(db, user, item)
    video = _resolve_media_video(item, part)
    tracks = await asyncio.to_thread(subtitle_list_tracks, video)
    return SubtitleListResponse(tracks=[SubtitleTrack(**t) for t in tracks])


def _subtitle_http_error(detail: str) -> HTTPException:
    code = 415 if "图字幕" in detail else 422
    if "超时" in detail:
        code = 504
    return HTTPException(status_code=code, detail=detail)


@router.get("/subtitles/{media_id}/{track_id}/status", response_model=SubtitleStatusResponse)
async def get_subtitle_status(
    media_id: int,
    track_id: str,
    request: Request,
    token: str = Query(None),
    part: int = Query(0),
    db: Session = Depends(get_db),
):
    """Non-blocking status for seamless subtitle UX (web + Android)."""
    user = await _auth_user(request, token, db)
    if not user:
        raise HTTPException(status_code=401, detail="未授权")
    assert_media_access(user)
    result = db.execute(select(MediaItem).where(MediaItem.id == media_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="媒体不存在")
    assert_media_library_access(db, user, item)
    video = _resolve_media_video(item, part)
    track = await asyncio.to_thread(subtitle_find_track, video, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="字幕轨不存在")
    st = await asyncio.to_thread(subtitle_track_status, track)
    return SubtitleStatusResponse(**st)


@router.get("/subtitles/{media_id}/{track_id}")
async def get_subtitle_track(
    media_id: int,
    track_id: str,
    request: Request,
    token: str = Query(None),
    part: int = Query(0),
    async_mode: int = Query(0, alias="async", description="1=非阻塞：未缓存内嵌返回 202 并后台提取"),
    db: Session = Depends(get_db),
):
    user = await _auth_user(request, token, db)
    if not user:
        raise HTTPException(status_code=401, detail="未授权")
    assert_media_access(user)
    result = db.execute(select(MediaItem).where(MediaItem.id == media_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="媒体不存在")
    assert_media_library_access(db, user, item)
    video = _resolve_media_video(item, part)
    track = await asyncio.to_thread(subtitle_find_track, video, track_id)
    if not track:
        raise HTTPException(status_code=404, detail="字幕轨不存在")
    if track.get("supported") is False:
        raise HTTPException(
            status_code=415,
            detail=track.get("unsupported_reason") or "不支持图字幕（PGS/VobSub），无法转为 WebVTT",
        )

    # Seamless path: never block the player on rclone extract.
    if async_mode:
        st = await asyncio.to_thread(subtitle_prepare_track, track)
        if st.get("status") == "unavailable":
            raise HTTPException(status_code=415, detail=st.get("error") or "不支持该字幕")
        if st.get("status") == "error":
            raise _subtitle_http_error(st.get("error") or "无法转换字幕")
        if st.get("status") != "ready":
            return JSONResponse(
                status_code=202,
                content={
                    "status": "preparing",
                    "cached": False,
                    "track_id": track_id,
                    "error": None,
                    "message": "字幕准备中",
                },
            )
        # fall through to serve cached/external VTT

    vtt, err = await asyncio.to_thread(track_to_vtt, track)
    if err or not vtt:
        detail = err or "无法转换字幕"
        raise _subtitle_http_error(detail)
    return Response(
        content=vtt,
        media_type="text/vtt; charset=utf-8",
        headers={"Cache-Control": "private, max-age=3600"},
    )




@router.post("/subtitles/io-priority")
async def subtitle_io_priority(
    request: Request,
    prefer: str = Query("extract", description="video=pause extract (SIGSTOP); extract=resume"),
    token: str = Query(None),
    db: Session = Depends(get_db),
):
    """When web player @waiting during subtitle prepare, pause extract so Range reads catch up."""
    user = await _auth_user(request, token, db)
    if not user:
        raise HTTPException(status_code=401, detail="未授权")
    assert_media_access(user)
    prefer_video = str(prefer or "").lower() in ("video", "1", "true", "yes", "play")
    return await asyncio.to_thread(subtitle_set_extract_yield, prefer_video)

@router.get("/stream/{media_id}")
async def stream_media(
    media_id: int,
    request: Request,
    token: str = Query(None),
    part: int = Query(0),
    db: Session = Depends(get_db),
):
    user = await _auth_user(request, token, db)
    if not user:
        raise HTTPException(status_code=401, detail="未授权")
    assert_media_access(user)
    
    result = db.execute(
        select(MediaItem).where(MediaItem.id == media_id)
    )
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="媒体不存在")
    assert_media_library_access(db, user, item)

    chosen = item.file_path
    parts = _parts(item)
    if parts:
        idx = part if 0 <= part < len(parts) else 0
        chosen = parts[idx].get("path") or item.file_path

    if os.path.isabs(chosen):
        file_path = Path(chosen)
    else:
        file_path = Path(settings.MEDIA_ROOT) / chosen

    ext = file_path.suffix.lower()
    content_type_map = {
        ".mp4": "video/mp4", ".mkv": "video/x-matroska", ".avi": "video/x-msvideo",
        ".mov": "video/quicktime", ".wmv": "video/x-ms-wmv", ".flv": "video/x-flv",
        ".ts": "video/mp2t", ".m4v": "video/mp4", ".webm": "video/webm",
    }
    content_type = content_type_map.get(ext, "video/mp4")

    # Fast path: 302 redirect directly to Cloudflare R2 / Tencent COS presigned URL (zero proxy traffic)
    direct_url, direct_provider = resolve_direct_url(file_path, content_type=content_type)
    if direct_url:
        return RedirectResponse(
            url=direct_url,
            status_code=302,
            headers={
                "Cache-Control": "no-store",
                "X-PornWeb-Direct": direct_provider,
            },
        )

    def _stat_file(p: Path) -> Optional[int]:
        try:
            if not p.exists():
                return None
            return p.stat().st_size
        except OSError:
            return None

    file_size = await asyncio.to_thread(_stat_file, file_path)
    if file_size is None:
        raise HTTPException(status_code=404, detail="文件不存在")
    
    range_header = request.headers.get("range")
    if range_header and range_header.startswith("bytes="):
        range_spec = range_header.replace("bytes=", "").split(",")[0]
        parts = range_spec.split("-")
        try:
            start = int(parts[0]) if parts[0] else 0
            end = int(parts[1]) if len(parts) > 1 and parts[1] else file_size - 1
        except ValueError:
            start, end = 0, file_size - 1
        start = max(0, start)
        end = min(end, file_size - 1)
        if start > end:
            start, end = 0, file_size - 1
        content_length = end - start + 1
        
        # 1MiB chunks: fewer FUSE/rclone syscalls than 64KiB; better sustained bitrate
        _CHUNK = 1024 * 1024

        def iter_file():
            with open(file_path, "rb") as f:
                f.seek(start)
                remaining = content_length
                while remaining > 0:
                    chunk_size = min(_CHUNK, remaining)
                    chunk = f.read(chunk_size)
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk
        
        return StreamingResponse(
            iter_file(), status_code=206, media_type=content_type,
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(content_length),
                "Cache-Control": "no-store",
            }
        )
    
    _CHUNK = 1024 * 1024

    def iter_file():
        with open(file_path, "rb") as f:
            while chunk := f.read(_CHUNK):
                yield chunk
    
    return StreamingResponse(
        iter_file(), media_type=content_type,
        headers={
            "Accept-Ranges": "bytes",
            "Content-Length": str(file_size),
            "Cache-Control": "no-store",
        }
    )

@router.get("/stream/{media_id}/web")
async def stream_media_web(
    media_id: int,
    request: Request,
    token: str = Query(None),
    part: int = Query(0),
    start: float = Query(0, ge=0),
    audio: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Browser-oriented stream: copy video, transcode audio to AAC, fMP4 pipe.

    Keeps raw `/api/media/stream/{id}` for Android / external players.
    Designed for rclone: ffmpeg reads the path once and pipes; no full-file temp.
    Seeking: pass `start` (seconds); client should reload src on seek when using remux.
    """
    user = await _auth_user(request, token, db)
    if not user:
        raise HTTPException(status_code=401, detail="未授权")
    assert_media_access(user)
    if not ffmpeg_available():
        raise HTTPException(status_code=503, detail="服务器未安装 ffmpeg，无法网页转封装音轨")

    result = db.execute(select(MediaItem).where(MediaItem.id == media_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="媒体不存在")
    assert_media_library_access(db, user, item)

    file_path = _resolve_media_video(item, part)
    exists = await asyncio.to_thread(file_path.exists)
    if not exists:
        raise HTTPException(status_code=404, detail="文件不存在")

    probe = {}
    try:
        probe = await asyncio.to_thread(probe_file, file_path)
    except Exception:
        probe = {}
    audio_index = int(audio or 0)
    audio_mode = "transcode"
    if probe.get("remux_mode") == "copy":
        audio_mode = "copy"
        audio_index = int(probe.get("preferred_audio_index") or 0)
    elif audio_index == 0 and probe.get("preferred_audio_index") is not None:
        # keep requested index; default 0 transcodes first track
        pass

    def gen():
        try:
            yield from iter_web_remux(
                file_path,
                start_sec=float(start or 0),
                audio_index=audio_index,
                audio_mode=audio_mode,
            )
        except FileNotFoundError:
            return
        except RuntimeError as exc:
            logger = __import__("logging").getLogger(__name__)
            logger.warning("web remux: %s", exc)
            return

    # Hint real duration for clients; fMP4 pipe has no Content-Length / moov duration.
    dur_hint = float(item.duration or 0)
    if dur_hint <= 0:
        try:
            dur_hint = float(probe.get("duration") or 0)
        except (TypeError, ValueError):
            dur_hint = 0.0
    headers = {
        "Cache-Control": "no-store",
        "Accept-Ranges": "none",
        "X-PornWeb-Remux": audio_mode,
    }
    if dur_hint > 0:
        headers["X-Media-Duration"] = f"{dur_hint:.3f}"
    return StreamingResponse(
        gen(),
        media_type="video/mp4",
        headers=headers,
    )


@router.post("/scan", response_model=ScanResponse)
async def scan_media(
    req: ScanRequest,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    from ..models.library import MediaLibrary
    from pathlib import Path as _P
    from ..services.scan_runner import start_scan
    folder = (req.folder or "").strip()
    lib_id = None
    hint = ""
    if folder:
        norm = str(_P(folder)).replace("/", os.sep).rstrip("\\/")
        exists = db.execute(select(MediaLibrary))
        already = None
        for lib in exists.scalars():
            if str(_P(lib.path)).replace("/", os.sep).rstrip("\\/").lower() == norm.lower():
                already = lib
                break
        if already is None:
            lib = MediaLibrary(name=_P(norm).name or norm, path=norm, type="movie")
            db.add(lib)
            db.commit()
            db.refresh(lib)
            lib_id = lib.id
            hint = "movie"
        else:
            lib_id = already.id
            hint = already.type or ""
    result = start_scan(admin.id, folder or settings.MEDIA_ROOT, library_id=lib_id, category_hint=hint)
    return ScanResponse(
        added=result.get("added") or 0,
        updated=result.get("updated") or 0,
        total=result.get("total") or 0,
        removed=result.get("removed") or 0,
        error=result.get("error"),
        status=result.get("status"),
        job_id=result.get("job_id"),
        library_id=result.get("library_id") or lib_id,
        found=result.get("found") or 0,
        processed=result.get("processed") or 0,
        message=result.get("message"),
        phase=result.get("phase"),
        current=result.get("current"),
    )

class ProgressIn(BaseModel):
    position: float
    duration: float = 0
    part: int = 0

@router.put("/progress/{media_id}")
async def save_progress(
    media_id: int,
    req: ProgressIn,
    db: Session = Depends(get_db),
    user: User = Depends(require_media_access)
):
    item = (db.execute(select(MediaItem).where(MediaItem.id == media_id))).scalar_one_or_none()
    if not item:
        raise HTTPException(404, "媒体不存在")
    assert_media_library_access(db, user, item)
    row = (db.execute(select(PlaybackProgress).where(
        PlaybackProgress.user_id == user.id, PlaybackProgress.media_id == media_id
    ))).scalar_one_or_none()
    apply_item = _player_duration_plausible(item, req.duration)
    if row:
        row.position = max(0, req.position)
        row.part = max(0, req.part)
        if req.duration > 0:
            # Keep progress.duration for UI resume math, but never poison media_items
            # with remux/HTML5 short readings; only grow when plausible.
            if apply_item or not (row.duration and float(row.duration) > 0):
                if apply_item or float(req.duration) >= float(row.duration or 0):
                    row.duration = req.duration
            if apply_item:
                item.duration = max(float(item.duration or 0), float(req.duration))
    else:
        prog_dur = float(req.duration or 0) if (apply_item or float(req.duration or 0) >= 60) else 0.0
        db.add(PlaybackProgress(
            user_id=user.id, media_id=media_id,
            position=max(0, req.position), duration=prog_dur, part=max(0, req.part)
        ))
        if apply_item:
            item.duration = max(float(item.duration or 0), float(req.duration))
    db.commit()
    return {"ok": True}

@router.get("/continue", response_model=MediaListResponse)
async def continue_watching(
    db: Session = Depends(get_db),
    user: User = Depends(require_media_access)
):
    rows = (db.execute(
        select(PlaybackProgress).where(
            PlaybackProgress.user_id == user.id,
            PlaybackProgress.position > 10
        ).order_by(desc(PlaybackProgress.updated_at))
    )).scalars().all()
    eligible = [p for p in rows if not (p.duration and p.position >= p.duration * 0.95)]
    if not eligible:
        return MediaListResponse(items=[], total=0, page=1, page_size=20)
    mids = [p.media_id for p in eligible]
    media_rows = db.execute(select(MediaItem).where(MediaItem.id.in_(mids))).scalars().all()
    mmap = {m.id: m for m in media_rows}
    items = []
    for p in eligible:
        item = mmap.get(p.media_id)
        if item and media_allowed(db, user, item):
            items.append(_to_response(item, p))
    return MediaListResponse(items=items, total=len(items), page=1, page_size=len(items) or 20)

@router.delete("/library")
async def delete_library(
    path: str = Query(...),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    """Delete a library and all its media items."""
    from ..services.scanner import delete_media_by_folder
    removed = delete_media_by_folder(path, db)
    return {"message": f"已删除 {removed} 个媒体条目", "removed": removed}


class ScrapeRequest(BaseModel):
    """Optional body for POST /api/media/{id}/scrape (Android / Web)."""
    providers: Optional[List[str]] = None  # e.g. ["tmdb","douban","javdb"]
    force: bool = False  # overwrite existing fields when True


class ScrapeResponse(BaseModel):
    ok: bool = True
    skipped: bool = False
    reason: Optional[str] = None
    changed: List[str] = []
    providers_tried: List[str] = []
    providers_used: List[str] = []
    provider: str = ""
    item: Optional[MediaResponse] = None


@router.post("/{media_id}/scrape", response_model=ScrapeResponse)
async def scrape_media(
    media_id: int,
    req: Optional[ScrapeRequest] = None,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Admin-only: identify/refresh metadata via enabled internet providers.

    Soft-fails; prefers filling empty fields (does not replace local media files).
    Body (all optional): `{ "providers": ["tmdb","douban","javdb"], "force": false }`
    When `providers` omitted, uses enabled scrapers in `SCRAPER_ORDER`.
    """
    from ..services.scrapers import scrape_for_item

    item = db.execute(select(MediaItem).where(MediaItem.id == media_id)).scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="媒体不存在")
    body = req or ScrapeRequest()
    try:
        summary = await asyncio.to_thread(
            scrape_for_item,
            item,
            providers=body.providers,
            force=bool(body.force),
        )
        if summary.get("changed"):
            from datetime import datetime, timezone
            item.updated_at = datetime.now(timezone.utc)
            db.commit()
            db.refresh(item)
            invalidate_media_artwork(media_id)
        else:
            try:
                db.rollback()
            except Exception:
                pass
    except Exception as exc:
        try:
            db.rollback()
        except Exception:
            pass
        raise HTTPException(status_code=502, detail=f"刮削失败: {exc}")

    prow = db.execute(select(PlaybackProgress).where(
        PlaybackProgress.user_id == admin.id, PlaybackProgress.media_id == media_id
    )).scalar_one_or_none()
    return ScrapeResponse(
        ok=True,
        skipped=bool(summary.get("skipped")),
        reason=summary.get("reason"),
        changed=list(summary.get("changed") or []),
        providers_tried=list(summary.get("providers_tried") or []),
        providers_used=list(summary.get("providers_used") or []),
        provider=summary.get("provider") or "",
        item=_to_response(item, prow),
    )


@router.delete("/{media_id}")
async def delete_media(
    media_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    result = db.execute(select(MediaItem).where(MediaItem.id == media_id))
    item = result.scalar_one_or_none()
    if not item:
        raise HTTPException(status_code=404, detail="媒体不存在")
    db.delete(item)
    db.commit()
    invalidate_media_artwork(media_id)
    return {"message": "已删除"}

@router.get("/genres")
async def list_genres(
    db: Session = Depends(get_db),
    user: User = Depends(require_media_access)
):
    gq = select(MediaItem.genre).where(MediaItem.genre != "")
    gq = apply_media_acl_filter(gq, db, user)
    result = db.execute(gq)
    genres = set()
    for row in result.scalars():
        for g in row.split(","):
            g = g.strip()
            if g:
                genres.add(g)
    return sorted(genres)
