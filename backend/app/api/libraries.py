import asyncio
import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional, List
from ..core.config import settings
from ..core.database import get_db
from ..models.library import MediaLibrary
from ..models.media import MediaItem
from ..models.user import User
from .deps import get_current_user, get_current_admin, require_media_access
from ..services.library_acl import allowed_library_ids
from ..services.scanner import delete_media_by_folder
from ..services.scan_runner import (
    start_scan, get_latest_job, job_to_dict, running_jobs_by_library, cancel_scans_for_library,
)
from ..services.library_watcher import forget_library_watch
from ..models.user_library_access import UserLibraryAccess
from ..models.scan_job import ScanJob

router = APIRouter(prefix="/api/libraries", tags=["libraries"])


class LibraryIn(BaseModel):
    name: str
    path: str
    type: str = "movie"


class LibraryOut(BaseModel):
    id: int
    name: str
    path: str
    type: str
    count: int = 0
    poster_id: Optional[int] = None
    scan_status: Optional[str] = None
    scan_message: Optional[str] = None
    scan_found: int = 0


def _norm(p: str) -> str:
    if not p:
        return ""
    return str(Path(p)).replace("/", os.sep).rstrip("\\/")


def _to_out(
    lib: MediaLibrary,
    count: int = 0,
    poster_id: Optional[int] = None,
    scan_status: Optional[str] = None,
    scan_message: Optional[str] = None,
    scan_found: int = 0,
) -> LibraryOut:
    return LibraryOut(
        id=lib.id, name=lib.name, path=lib.path, type=lib.type,
        count=count, poster_id=poster_id,
        scan_status=scan_status, scan_message=scan_message, scan_found=scan_found,
    )


class DirEntryOut(BaseModel):
    name: str
    path: str


class RootEntryOut(BaseModel):
    label: str
    path: str


class BrowseOut(BaseModel):
    path: str
    parent: Optional[str] = None
    roots: List[RootEntryOut] = []
    dirs: List[DirEntryOut] = []
    video_count: int = 0


_BROWSE_SKIP_ROOT = {"proc", "sys", "dev", "run", "boot", "snap", "lost+found"}
_VIDEO_EXTS = {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".ts", ".m4v", ".webm"}


def _collect_roots(db_lib_paths: List[str]) -> List[dict]:
    candidates = [
        ("Cloudflare R2", "/media-r2"),
        ("腾讯云 COS", "/media-cos"),
        ("123 网盘", "/media"),
        ("默认媒体目录", settings.MEDIA_ROOT or ""),
        ("挂载目录 /mnt", "/mnt"),
        ("根目录 /", "/"),
    ]
    for lp in db_lib_paths:
        if lp:
            candidates.append((Path(lp).name or lp, lp))

    seen = set()
    roots: List[dict] = []
    for label, raw in candidates:
        p = (raw or "").strip()
        if not p:
            continue
        norm = "/" if p == "/" else p.rstrip("/\\")
        key = norm.lower()
        if key in seen:
            continue
        try:
            if Path(norm).is_dir():
                seen.add(key)
                roots.append({"label": label, "path": norm})
        except OSError:
            continue
    return roots


def _browse_dir_sync(target: str, db_lib_paths: List[str]) -> dict:
    roots = _collect_roots(db_lib_paths)
    raw = (target or "").strip()
    if not raw:
        raw = roots[0]["path"] if roots else (settings.MEDIA_ROOT or "/")

    p = Path(raw)
    try:
        resolved = p.resolve() if p.exists() else p
    except OSError:
        resolved = p

    if not resolved.exists() or not resolved.is_dir():
        raise FileNotFoundError(str(raw))

    cur_str = "/" if str(resolved) == "/" else str(resolved).rstrip("/\\")
    parent_str = None
    if resolved.parent != resolved:
        ps = str(resolved.parent)
        parent_str = "/" if ps == "/" else ps.rstrip("/\\")

    dirs: List[dict] = []
    video_count = 0
    is_root = cur_str == "/"
    try:
        with os.scandir(resolved) as it:
            for entry in it:
                name = entry.name
                if name.startswith(".") or name in ("$RECYCLE.BIN", "System Volume Information"):
                    continue
                if is_root and name in _BROWSE_SKIP_ROOT:
                    continue
                try:
                    if entry.is_dir(follow_symlinks=True):
                        full = "/" + name if is_root else f"{cur_str}/{name}"
                        dirs.append({"name": name, "path": full})
                    elif entry.is_file(follow_symlinks=True):
                        if Path(name).suffix.lower() in _VIDEO_EXTS:
                            video_count += 1
                except OSError:
                    continue
    except PermissionError:
        raise PermissionError(cur_str)

    dirs.sort(key=lambda d: d["name"].lower())
    return {
        "path": cur_str,
        "parent": parent_str,
        "roots": roots,
        "dirs": dirs,
        "video_count": video_count,
    }


@router.get("/browse", response_model=BrowseOut)
async def browse_directories(
    path: str = Query("", description="Directory path to list"),
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin),
):
    """Admin-only server directory picker for creating media libraries."""
    lib_paths = [
        x for (x,) in db.execute(select(MediaLibrary.path).order_by(MediaLibrary.id)).all() if x
    ]
    try:
        data = await asyncio.to_thread(_browse_dir_sync, path, lib_paths)
    except FileNotFoundError:
        raise HTTPException(404, f"目录不存在: {path}")
    except PermissionError:
        raise HTTPException(403, f"无权限访问目录: {path}")
    except OSError as exc:
        raise HTTPException(400, f"无法读取目录: {exc}")
    return BrowseOut(**data)


@router.get("/", response_model=List[LibraryOut])
async def list_libraries(
    db: Session = Depends(get_db),
    user: User = Depends(require_media_access)
):
    result = db.execute(select(MediaLibrary).order_by(MediaLibrary.id))
    libs = list(result.scalars().all())
    allow = allowed_library_ids(db, user)
    if allow is not None:
        libs = [x for x in libs if x.id in allow]
    media_rows = db.execute(
        select(MediaItem.id, MediaItem.folder, MediaItem.poster_url)
    ).all()
    jobs = running_jobs_by_library(db)

    out = []
    for lib in libs:
        npath = _norm(lib.path).lower()
        count = 0
        poster_id = None
        for mid, mfolder, mposter in media_rows:
            folder = _norm(mfolder or "").lower()
            if folder == npath or folder.startswith(npath + os.sep.lower()) or folder.startswith(npath + "/"):
                count += 1
                if poster_id is None and mposter:
                    poster_id = mid
        job = jobs.get(lib.id)
        out.append(_to_out(
            lib, count, poster_id,
            scan_status=job.status if job else None,
            scan_message=job.message if job else None,
            scan_found=(job.found or 0) if job else 0,
        ))
    return out


@router.post("/", response_model=LibraryOut)
async def create_library(
    req: LibraryIn,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    name = (req.name or "").strip()
    path = _norm(req.path.strip())
    if not path:
        raise HTTPException(400, "路径不能为空")
    if not name:
        name = Path(path).name or path
    if not Path(path).exists():
        raise HTTPException(400, f"路径不存在: {path}")
    if req.type not in ("movie", "tvshow", "mixed"):
        raise HTTPException(400, "类型无效")

    exists = db.execute(select(MediaLibrary))
    for lib in exists.scalars():
        if _norm(lib.path).lower() == path.lower():
            raise HTTPException(400, "该路径已添加过媒体库")

    lib = MediaLibrary(name=name, path=path, type=req.type)
    db.add(lib)
    db.commit()
    db.refresh(lib)
    return _to_out(lib)


@router.delete("/{lib_id}")
async def delete_library(
    lib_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    result = db.execute(select(MediaLibrary).where(MediaLibrary.id == lib_id))
    lib = result.scalar_one_or_none()
    if not lib:
        raise HTTPException(404, "媒体库不存在")
    lib_path = lib.path

    # 1. Drop pending watcher debounce & cancel any running scans BEFORE deleting rows
    forget_library_watch(lib.id, lib_path)
    cancel_scans_for_library(lib.id, lib_path)

    # 2. Remove library + ACL + scan_jobs first so no concurrent scan can re-discover it
    for row in db.execute(select(UserLibraryAccess).where(UserLibraryAccess.library_id == lib.id)).scalars().all():
        db.delete(row)
    for row in db.execute(select(ScanJob).where(ScanJob.library_id == lib.id)).scalars().all():
        db.delete(row)
    db.delete(lib)
    db.commit()

    # 3. Delete all media items (plus playback progress & artwork cache) under this library
    removed = delete_media_by_folder(lib_path, db)
    return {"message": f"已删除媒体库，清理 {removed} 个条目", "removed": removed}


@router.post("/{lib_id}/scan")
async def scan_library(
    lib_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    result = db.execute(select(MediaLibrary).where(MediaLibrary.id == lib_id))
    lib = result.scalar_one_or_none()
    if not lib:
        raise HTTPException(404, "媒体库不存在")
    return start_scan(
        admin.id, lib.path, library_id=lib.id, category_hint=lib.type or ""
    )


@router.get("/{lib_id}/scan-status")
async def scan_status(
    lib_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_media_access)
):
    result = db.execute(select(MediaLibrary).where(MediaLibrary.id == lib_id))
    lib = result.scalar_one_or_none()
    if not lib:
        raise HTTPException(404, "媒体库不存在")
    job = get_latest_job(db, library_id=lib_id)
    payload = job_to_dict(job)
    if payload.get("status") == "idle":
        payload["library_id"] = lib_id
    return payload


class LibraryPatch(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None


@router.put("/{lib_id}", response_model=LibraryOut)
async def update_library(
    lib_id: int,
    req: LibraryPatch,
    db: Session = Depends(get_db),
    admin: User = Depends(get_current_admin)
):
    result = db.execute(select(MediaLibrary).where(MediaLibrary.id == lib_id))
    lib = result.scalar_one_or_none()
    if not lib:
        raise HTTPException(404, "媒体库不存在")
    if req.name is not None:
        name = req.name.strip()
        if not name:
            raise HTTPException(400, "名称不能为空")
        lib.name = name
    if req.type is not None:
        if req.type not in ("movie", "tvshow", "mixed"):
            raise HTTPException(400, "类型无效")
        lib.type = req.type
    db.commit()
    db.refresh(lib)
    return _to_out(lib)
