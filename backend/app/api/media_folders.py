from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select
from pathlib import Path
import os
from ..core.database import get_db
from ..models.library import MediaLibrary
from ..models.media import MediaItem
from ..models.user import User
from .deps import require_media_access
from ..services.library_acl import allowed_library_ids

router = APIRouter(prefix="/api/media", tags=["folders"])


def _norm(p: str) -> str:
    if not p:
        return ""
    return str(Path(p)).replace("/", os.sep).rstrip("\\/")


@router.get("/folders")
async def list_folders(
    db: Session = Depends(get_db),
    user: User = Depends(require_media_access)
):
    """List libraries from the persisted library table (Jellyfin-style names)."""
    result = db.execute(select(MediaLibrary).order_by(MediaLibrary.id))
    libs = list(result.scalars().all())
    allow = allowed_library_ids(db, user)
    if allow is not None:
        libs = [x for x in libs if x.id in allow]
    media_rows = db.execute(
        select(MediaItem.id, MediaItem.folder, MediaItem.poster_url)
    ).all()

    if libs:
        folders = []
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
            folders.append({
                "id": lib.id,
                "path": lib.path,
                "name": lib.name,
                "count": count,
                "poster_id": poster_id,
                "type": lib.type,
            })
        return folders

    # Fallback: no library rows yet — group by parent of each movie folder
    lib_map = {}
    for mid, mfolder, mposter in media_rows:
        folder = _norm(mfolder or "")
        parent = str(Path(folder).parent) if folder else folder
        key = parent.lower()
        if key not in lib_map:
            lib_map[key] = {"path": parent, "count": 0, "poster_id": None}
        lib_map[key]["count"] += 1
        if not lib_map[key]["poster_id"] and mposter:
            lib_map[key]["poster_id"] = mid
    folders = []
    for info in lib_map.values():
        display = Path(info["path"]).name or info["path"]
        folders.append({
            "id": None,
            "path": info["path"],
            "name": display,
            "count": info["count"],
            "poster_id": info["poster_id"],
            "type": "movie",
        })
    return folders
