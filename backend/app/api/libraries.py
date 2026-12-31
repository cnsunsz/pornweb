import os
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from pydantic import BaseModel
from typing import Optional, List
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
