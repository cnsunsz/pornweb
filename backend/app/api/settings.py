import asyncio
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
import re
import subprocess
import threading
import time
import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from ..core.config import settings, _ENV_PATH, APP_VERSION
from ..models.user import User
from .deps import get_current_admin

router = APIRouter(prefix="/api/settings", tags=["settings"])

KEYS = ("HTTP_PORT", "BIND_HOST", "PUBLIC_PORT", "MEDIA_ROOT", "APP_NAME",
        "AUTO_SCAN_ENABLED", "AUTO_SCAN_INTERVAL_MINUTES",
        "SCRAPER_PREFER_LOCAL", "SCRAPER_INTERNET_ENABLED",
        "SCRAPER_METADATA_LANGUAGE", "SCRAPER_SAVE_ARTWORK",
        "SCRAPER_DOUBAN_ENABLED", "SCRAPER_TMDB_ENABLED", "SCRAPER_JAVDB_ENABLED",
        "TMDB_API_KEY", "SCRAPER_ORDER",
        "SCRAPER_DOUBAN_COOKIE", "SCRAPER_JAVDB_COOKIE", "SCRAPER_PROXY",
        "SCRAPER_TIMEOUT_SECONDS",
        "USDT_PAY_ENABLED", "USDT_PAY_SERVER")
_BACKEND_ENV = Path("/www/mediavault/backend/.env")
def _nginx_vhost() -> Path:
    """Resolve mediavault nginx vhost: system sites-* first, Baota as fallback."""
    for p in (
        Path("/etc/nginx/sites-available/mediavault"),
        Path("/etc/nginx/sites-enabled/mediavault"),
    ):
        try:
            if p.exists() and p.is_file() and p.stat().st_size > 0:
                return p.resolve() if p.is_symlink() else p
        except OSError:
            continue
    d = Path("/www/server/panel/vhost/nginx")
    for name in ("html_mediavault.conf", "mediavault.conf"):
        c = d / name
        if c.exists() and c.stat().st_size > 0:
            return c
    if d.is_dir():
        hits = sorted(d.glob("*mediavault*.conf"))
        for c in hits:
            if c.stat().st_size > 0:
                return c
    return Path("/etc/nginx/sites-available/mediavault")


def _resolve_nginx_bin() -> Path:
    """Prefer system nginx (which /usr/sbin), then Baota binary."""
    from shutil import which
    found = which("nginx")
    if found:
        return Path(found)
    for cand in (Path("/usr/sbin/nginx"), Path("/www/server/nginx/sbin/nginx")):
        if cand.exists():
            return cand
    return Path("/usr/sbin/nginx")


def _has_listen(text: str, port: int) -> bool:
    """True if a listen directive already covers this port (IPv4/IPv6, with flags)."""
    pat = rf"(?m)^\s*listen\s+(?:\[[^\]]+\]:)?{int(port)}(?:\s|;)"
    return bool(re.search(pat, text))


def _open_firewall_port(port: int) -> None:
    """Open TCP port: ufw if present, else iptables (+ netfilter-persistent save)."""
    from shutil import which
    if which("ufw"):
        subprocess.run(["ufw", "allow", f"{port}/tcp"], check=False, capture_output=True)
        return
    if which("iptables"):
        check = subprocess.run(
            ["iptables", "-C", "INPUT", "-p", "tcp", "--dport", str(port), "-j", "ACCEPT"],
            capture_output=True,
        )
        if check.returncode != 0:
            subprocess.run(
                ["iptables", "-I", "INPUT", "-p", "tcp", "--dport", str(port), "-j", "ACCEPT"],
                check=False,
                capture_output=True,
            )
        if which("netfilter-persistent") or Path("/usr/sbin/netfilter-persistent").exists():
            subprocess.run(["netfilter-persistent", "save"], check=False, capture_output=True)


def _close_firewall_port(port: int) -> None:
    """Best-effort remove TCP allow for a port (ufw or iptables). Never raises."""
    from shutil import which
    try:
        if which("ufw"):
            subprocess.run(
                ["ufw", "delete", "allow", f"{port}/tcp"],
                check=False,
                capture_output=True,
            )
            return
        if which("iptables"):
            # Remove every matching ACCEPT rule (iptables -D one at a time)
            while True:
                check = subprocess.run(
                    [
                        "iptables", "-C", "INPUT", "-p", "tcp",
                        "--dport", str(port), "-j", "ACCEPT",
                    ],
                    capture_output=True,
                )
                if check.returncode != 0:
                    break
                subprocess.run(
                    [
                        "iptables", "-D", "INPUT", "-p", "tcp",
                        "--dport", str(port), "-j", "ACCEPT",
                    ],
                    check=False,
                    capture_output=True,
                )
            if which("netfilter-persistent") or Path("/usr/sbin/netfilter-persistent").exists():
                subprocess.run(["netfilter-persistent", "save"], check=False, capture_output=True)
    except Exception:
        pass


def _listen_ports(text: str) -> set:
    """Ports referenced by listen directives (IPv4/IPv6)."""
    found = set()
    for m in re.finditer(r"(?m)^\s*listen\s+(?:\[[^\]]+\]:)?(\d+)(?:\s|;)", text):
        found.add(int(m.group(1)))
    return found


def _rewrite_public_listens(conf: str, port: int) -> str:
    """Keep only listen {port} (+ default_server iff port==80). No fixed extra port."""
    # Drop every listen line; re-insert the desired set after server {
    # Use [ \t]* not \s* after ';' so we do not swallow the next line's indent/newline
    # in a way that breaks ^ matching for subsequent listen lines.
    conf2 = re.sub(r"(?m)^\s*listen\s+[^;]+;[ \t]*\n?", "", conf)
    lines = []
    if int(port) == 80:
        lines.append(f"    listen {int(port)} default_server;")
    else:
        lines.append(f"    listen {int(port)};")
    block = "\n".join(lines) + "\n"
    if "server {" not in conf2:
        raise ValueError("no server block")
    return conf2.replace("server {", f"server {{\n{block}", 1)


_NGINX_VHOST = _nginx_vhost()
_NGINX_BIN = _resolve_nginx_bin()
_UNIT = Path("/etc/systemd/system/mediavault.service")
_RESERVED = {22, 25, 888}


class ServerSettings(BaseModel):
    app_name: str = "PornWeb"
    http_port: int = Field(8099, ge=1, le=65535)
    bind_host: str = "127.0.0.1"
    public_port: int = Field(80, ge=1, le=65535)
    media_root: str = ""
    auto_scan_enabled: bool = True
    auto_scan_interval_minutes: int = Field(15, ge=1, le=1440)
    # Metadata (Emby/Jellyfin-style; admin-only configure)
    scraper_prefer_local: bool = True
    scraper_internet_enabled: bool = True
    scraper_metadata_language: str = "zh-CN"
    scraper_save_artwork: bool = False
    scraper_douban_enabled: bool = False
    scraper_tmdb_enabled: bool = False
    scraper_javdb_enabled: bool = False
    tmdb_api_key: str = ""
    scraper_order: str = "nfo,tmdb,douban,javdb"
    scraper_douban_cookie: str = ""
    scraper_javdb_cookie: str = ""
    scraper_proxy: str = ""
    scraper_timeout_seconds: float = Field(8.0, ge=2.0, le=30.0)
    # USDT renewal (admin-tunable; hot-applied, no restart)
    usdt_pay_enabled: bool = True
    usdt_pay_server: str = ""
    app_version: str = APP_VERSION
    env_file: str = ""
    restart_required: bool = False


class UpdateCheckResponse(BaseModel):
    status: str  # "available" | "up_to_date" | "no_release"
    current_version: str
    latest_version: Optional[str] = None
    tag_name: Optional[str] = None
    release_name: Optional[str] = None
    has_update: bool = False
    release_notes: str = ""
    published_at: Optional[str] = None
    prerelease: bool = False
    html_url: str
    releases_url: str
    checked_at: str
    cached: bool = False


class ServerSettingsUpdate(BaseModel):
    app_name: Optional[str] = None
    http_port: Optional[int] = Field(None, ge=1, le=65535)
    bind_host: Optional[str] = None
    public_port: Optional[int] = Field(None, ge=1, le=65535)
    media_root: Optional[str] = None
    auto_scan_enabled: Optional[bool] = None
    auto_scan_interval_minutes: Optional[int] = Field(None, ge=1, le=1440)
    scraper_prefer_local: Optional[bool] = None
    scraper_internet_enabled: Optional[bool] = None
    scraper_metadata_language: Optional[str] = None
    scraper_save_artwork: Optional[bool] = None
    scraper_douban_enabled: Optional[bool] = None
    scraper_tmdb_enabled: Optional[bool] = None
    scraper_javdb_enabled: Optional[bool] = None
    tmdb_api_key: Optional[str] = None
    scraper_order: Optional[str] = None
    scraper_douban_cookie: Optional[str] = None
    scraper_javdb_cookie: Optional[str] = None
    scraper_proxy: Optional[str] = None
    scraper_timeout_seconds: Optional[float] = Field(None, ge=2.0, le=30.0)
    usdt_pay_enabled: Optional[bool] = None
    usdt_pay_server: Optional[str] = None



def _env_bool(val, default=True) -> bool:
    if val is None:
        return default
    s = str(val).strip().lower()
    if s in ("1", "true", "yes", "on"):
        return True
    if s in ("0", "false", "no", "off"):
        return False
    return default


def _read_env(path: Path) -> dict:
    data = {}
    if not path.exists():
        return data
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def _write_env(path: Path, updates: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = _read_env(path)
    data.update(updates)
    lines = [f"{k}={v}" for k, v in data.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_env_all(updates: dict):
    seen = set()
    for path in (_ENV_PATH, _BACKEND_ENV):
        key = str(path)
        if key in seen:
            continue
        seen.add(key)
        if path == _ENV_PATH or path.exists():
            _write_env(path, updates)


def _apply_public_port(port: int):
    """Self-serve PUBLIC_PORT: rewrite nginx to listen ONLY on {port}, firewall, reload.

    - Ensures listen N (default_server only when N==80).
    - Removes every other public listen line (no fixed special port).
    - Does not touch backend HTTP_PORT / BIND_HOST.
    """
    port = int(port)
    if port in _RESERVED:
        raise HTTPException(400, f"端口 {port} 不可用作对外 HTTP")
    vhost = _nginx_vhost()
    if not vhost.exists():
        raise HTTPException(500, "未找到 Nginx 站点配置")
    conf = vhost.read_text(encoding="utf-8")
    if "server {" not in conf:
        raise HTTPException(500, "Nginx 站点配置格式异常")
    old_ports = _listen_ports(conf)
    try:
        new_conf = _rewrite_public_listens(conf, port)
    except ValueError:
        raise HTTPException(500, "Nginx 站点配置格式异常")
    # Backup then write; restore on nginx -t failure
    backup = conf
    vhost.write_text(new_conf, encoding="utf-8")
    _open_firewall_port(port)
    nginx = _resolve_nginx_bin()
    if not nginx.exists():
        vhost.write_text(backup, encoding="utf-8")
        raise HTTPException(500, "未找到 Nginx")
    test = subprocess.run([str(nginx), "-t"], capture_output=True, text=True)
    if test.returncode != 0:
        vhost.write_text(backup, encoding="utf-8")
        err = (test.stderr or test.stdout).strip()
        raise HTTPException(500, f"Nginx 配置失败: {err}")
    rel = subprocess.run([str(nginx), "-s", "reload"], capture_output=True, text=True)
    if rel.returncode != 0:
        # Fallback for system nginx managed by systemd
        rel2 = subprocess.run(["systemctl", "reload", "nginx"], capture_output=True, text=True)
        if rel2.returncode != 0:
            vhost.write_text(backup, encoding="utf-8")
            # best-effort re-test/reload previous config
            subprocess.run([str(nginx), "-t"], capture_output=True, text=True)
            subprocess.run([str(nginx), "-s", "reload"], capture_output=True, text=True)
            err = (rel.stderr or rel.stdout or rel2.stderr or rel2.stdout).strip()
            raise HTTPException(500, f"Nginx 重载失败: {err}")
    # Optionally drop firewall allows for ports no longer listened
    keep = {port} | _RESERVED
    # Never close backend HTTP_PORT (8099) or bind-related; read from env best-effort
    try:
        env = _read_env(_ENV_PATH)
        hp = int(env.get("HTTP_PORT") or 8099)
        keep.add(hp)
    except Exception:
        keep.add(8099)
    for p in sorted(old_ports - keep):
        _close_firewall_port(p)


def _apply_bind(host: str, http_port: int):
    if host not in ("127.0.0.1", "0.0.0.0"):
        raise HTTPException(400, "监听地址无效")
    if shutil_which("ufw"):
        if host == "0.0.0.0":
            subprocess.run(["ufw", "allow", f"{http_port}/tcp"], check=False, capture_output=True)
        else:
            subprocess.run(["ufw", "delete", "allow", f"{http_port}/tcp"], check=False, capture_output=True)


def shutil_which(name: str) -> bool:
    from shutil import which
    return which(name) is not None


def _schedule_backend_restart():
    if not _UNIT.exists():
        return
    def _go():
        subprocess.run(["systemctl", "restart", "mediavault"], check=False, capture_output=True)
    threading.Timer(1.0, _go).start()



def _timeout_seconds(env: dict) -> float:
    raw = env.get("SCRAPER_TIMEOUT_SECONDS")
    try:
        v = float(raw) if raw not in (None, "") else float(
            getattr(settings, "SCRAPER_TIMEOUT_SECONDS", 8.0) or 8.0
        )
    except (TypeError, ValueError):
        v = 8.0
    return max(2.0, min(30.0, v))


def _current() -> ServerSettings:
    env = _read_env(_ENV_PATH)
    interval = env.get("AUTO_SCAN_INTERVAL_MINUTES")
    try:
        interval_i = int(interval) if interval not in (None, "") else int(
            getattr(settings, "AUTO_SCAN_INTERVAL_MINUTES", 15) or 15
        )
    except (TypeError, ValueError):
        interval_i = 15
    return ServerSettings(
        app_name=env.get("APP_NAME") or settings.APP_NAME,
        http_port=int(env.get("HTTP_PORT") or settings.HTTP_PORT),
        bind_host=env.get("BIND_HOST") or settings.BIND_HOST,
        public_port=int(env.get("PUBLIC_PORT") or settings.PUBLIC_PORT),
        media_root=env.get("MEDIA_ROOT") or settings.MEDIA_ROOT,
        auto_scan_enabled=_env_bool(
            env.get("AUTO_SCAN_ENABLED"),
            bool(getattr(settings, "AUTO_SCAN_ENABLED", True)),
        ),
        auto_scan_interval_minutes=max(1, min(1440, interval_i)),
        scraper_prefer_local=_env_bool(
            env.get("SCRAPER_PREFER_LOCAL"),
            bool(getattr(settings, "SCRAPER_PREFER_LOCAL", True)),
        ),
        scraper_internet_enabled=_env_bool(
            env.get("SCRAPER_INTERNET_ENABLED"),
            bool(getattr(settings, "SCRAPER_INTERNET_ENABLED", True)),
        ),
        scraper_metadata_language=(
            env.get("SCRAPER_METADATA_LANGUAGE")
            or getattr(settings, "SCRAPER_METADATA_LANGUAGE", None)
            or "zh-CN"
        ),
        scraper_save_artwork=_env_bool(
            env.get("SCRAPER_SAVE_ARTWORK"),
            bool(getattr(settings, "SCRAPER_SAVE_ARTWORK", False)),
        ),
        scraper_douban_enabled=_env_bool(
            env.get("SCRAPER_DOUBAN_ENABLED"),
            bool(getattr(settings, "SCRAPER_DOUBAN_ENABLED", False)),
        ),
        scraper_tmdb_enabled=_env_bool(
            env.get("SCRAPER_TMDB_ENABLED"),
            bool(getattr(settings, "SCRAPER_TMDB_ENABLED", False)),
        ),
        scraper_javdb_enabled=_env_bool(
            env.get("SCRAPER_JAVDB_ENABLED"),
            bool(getattr(settings, "SCRAPER_JAVDB_ENABLED", False)),
        ),
        tmdb_api_key=env.get("TMDB_API_KEY")
            if env.get("TMDB_API_KEY") is not None
            else (getattr(settings, "TMDB_API_KEY", "") or ""),
        scraper_order=(
            env.get("SCRAPER_ORDER")
            or getattr(settings, "SCRAPER_ORDER", None)
            or "nfo,tmdb,douban,javdb"
        ),
        scraper_douban_cookie=env.get("SCRAPER_DOUBAN_COOKIE")
            if env.get("SCRAPER_DOUBAN_COOKIE") is not None
            else (getattr(settings, "SCRAPER_DOUBAN_COOKIE", "") or ""),
        scraper_javdb_cookie=env.get("SCRAPER_JAVDB_COOKIE")
            if env.get("SCRAPER_JAVDB_COOKIE") is not None
            else (getattr(settings, "SCRAPER_JAVDB_COOKIE", "") or ""),
        scraper_proxy=env.get("SCRAPER_PROXY")
            if env.get("SCRAPER_PROXY") is not None
            else (getattr(settings, "SCRAPER_PROXY", "") or ""),
        scraper_timeout_seconds=_timeout_seconds(env),
        usdt_pay_enabled=_env_bool(
            env.get("USDT_PAY_ENABLED"),
            bool(getattr(settings, "USDT_PAY_ENABLED", True)),
        ),
        usdt_pay_server=(
            env.get("USDT_PAY_SERVER")
            if env.get("USDT_PAY_SERVER") is not None
            else (getattr(settings, "USDT_PAY_SERVER", "") or "")
        ),
        app_version=APP_VERSION,
        env_file=str(_ENV_PATH),
        restart_required=False,
    )


_GITHUB_REPO = "cnsunsz/pornweb"
_LATEST_RELEASE_API = f"https://api.github.com/repos/{_GITHUB_REPO}/releases/latest"
_RELEASES_PAGE_URL = f"https://github.com/{_GITHUB_REPO}/releases"
_UPDATE_CACHE_TTL_SECONDS = 600.0
_UPDATE_CACHE: dict = {"fetched_at": 0.0, "payload": None}
_UPDATE_LOCK_GUARD = threading.Lock()
_UPDATE_LOCK_BY_LOOP: dict = {}


def _get_update_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    with _UPDATE_LOCK_GUARD:
        lock = _UPDATE_LOCK_BY_LOOP.get(loop)
        if lock is None:
            lock = asyncio.Lock()
            _UPDATE_LOCK_BY_LOOP[loop] = lock
        return lock


def _normalize_version(raw: str) -> str:
    return (raw or "").strip().lstrip("vV").strip()


def _compare_versions(remote: str, local: str) -> int:
    def _core_parts(ver: str):
        core = re.split(r"[-+]", _normalize_version(ver), maxsplit=1)[0]
        return [int(x) for x in re.findall(r"\d+", core)]

    r_parts = _core_parts(remote)
    l_parts = _core_parts(local)
    if not r_parts or not l_parts:
        return 0
    max_len = max(len(r_parts), len(l_parts))
    r_parts.extend([0] * (max_len - len(r_parts)))
    l_parts.extend([0] * (max_len - len(l_parts)))
    if r_parts > l_parts:
        return 1
    if r_parts < l_parts:
        return -1
    return 0


def _safe_github_url(url: Optional[str]) -> str:
    u = (url or "").strip()
    if u.startswith("https://github.com/"):
        return u
    return _RELEASES_PAGE_URL


@router.get("/update-check", response_model=UpdateCheckResponse)
async def check_for_updates(
    force: bool = Query(False),
    admin: User = Depends(get_current_admin),
):
    """Proxy GitHub Releases latest check to avoid browser CORS and rate limits (admin only)."""
    now = time.monotonic()
    cached_payload = _UPDATE_CACHE.get("payload")
    if (
        not force
        and cached_payload is not None
        and (now - float(_UPDATE_CACHE.get("fetched_at") or 0.0)) < _UPDATE_CACHE_TTL_SECONDS
    ):
        return UpdateCheckResponse(**{**cached_payload, "cached": True})

    lock = _get_update_lock()
    async with lock:
        now = time.monotonic()
        cached_payload = _UPDATE_CACHE.get("payload")
        if (
            not force
            and cached_payload is not None
            and (now - float(_UPDATE_CACHE.get("fetched_at") or 0.0)) < _UPDATE_CACHE_TTL_SECONDS
        ):
            return UpdateCheckResponse(**{**cached_payload, "cached": True})

        env = _read_env(_ENV_PATH)
        proxy = (
            env.get("SCRAPER_PROXY")
            if env.get("SCRAPER_PROXY") is not None
            else (getattr(settings, "SCRAPER_PROXY", "") or "")
        ).strip() or None
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": f"PornWeb/{APP_VERSION}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        checked_at = datetime.now(timezone.utc).isoformat()
        try:
            async with httpx.AsyncClient(
                timeout=10.0,
                proxy=proxy,
                follow_redirects=True,
            ) as client:
                resp = await client.get(_LATEST_RELEASE_API, headers=headers)
        except Exception:
            raise HTTPException(502, "检查更新失败，请稍后重试")

        if resp.status_code == 404:
            payload = {
                "status": "no_release",
                "current_version": APP_VERSION,
                "latest_version": None,
                "tag_name": None,
                "release_name": None,
                "has_update": False,
                "release_notes": "",
                "published_at": None,
                "prerelease": False,
                "html_url": _RELEASES_PAGE_URL,
                "releases_url": _RELEASES_PAGE_URL,
                "checked_at": checked_at,
                "cached": False,
            }
            _UPDATE_CACHE["fetched_at"] = time.monotonic()
            _UPDATE_CACHE["payload"] = payload
            return UpdateCheckResponse(**payload)

        if resp.status_code == 429 or (
            resp.status_code == 403
            and (
                resp.headers.get("x-ratelimit-remaining") == "0"
                or "rate limit" in (resp.text or "").lower()
            )
        ):
            raise HTTPException(429, "GitHub API 请求频率受限，请稍后再试")

        if resp.status_code >= 400:
            raise HTTPException(502, "检查更新失败，请稍后重试")

        try:
            data = resp.json()
        except Exception:
            raise HTTPException(502, "检查更新失败，请稍后重试")

        tag_name = (data.get("tag_name") or "").strip()
        if not tag_name:
            raise HTTPException(502, "检查更新失败，请稍后重试")

        latest_version = _normalize_version(tag_name)
        release_name = (data.get("name") or tag_name).strip()
        body = (data.get("body") or "").strip()
        if len(body) > 16000:
            body = body[:16000].rstrip() + "\n..."
        prerelease = bool(data.get("prerelease", False))
        has_update = (not prerelease) and (_compare_versions(latest_version, APP_VERSION) > 0)
        payload = {
            "status": "available" if has_update else "up_to_date",
            "current_version": APP_VERSION,
            "latest_version": latest_version,
            "tag_name": tag_name,
            "release_name": release_name,
            "has_update": has_update,
            "release_notes": body,
            "published_at": data.get("published_at") or None,
            "prerelease": prerelease,
            "html_url": _safe_github_url(data.get("html_url")),
            "releases_url": _RELEASES_PAGE_URL,
            "checked_at": checked_at,
            "cached": False,
        }
        _UPDATE_CACHE["fetched_at"] = time.monotonic()
        _UPDATE_CACHE["payload"] = payload
        return UpdateCheckResponse(**payload)


@router.get("/", response_model=ServerSettings)
async def get_settings(admin: User = Depends(get_current_admin)):
    """Server settings including metadata scrapers — admin only."""
    return _current()


@router.put("/", response_model=ServerSettings)
async def update_settings(req: ServerSettingsUpdate, admin: User = Depends(get_current_admin)):
    cur = _current()
    updates = {}
    restart = False
    if req.app_name is not None:
        name = req.app_name.strip() or "PornWeb"
        updates["APP_NAME"] = name
        cur.app_name = name
    if req.http_port is not None:
        if req.http_port in (22, 25, 80, 443, 888):
            raise HTTPException(400, "端口不可用")
        updates["HTTP_PORT"] = str(req.http_port)
        if req.http_port != cur.http_port:
            restart = True
        cur.http_port = req.http_port
    if req.bind_host is not None:
        host = req.bind_host.strip() or "127.0.0.1"
        if host not in ("127.0.0.1", "0.0.0.0"):
            raise HTTPException(400, "监听地址无效")
        updates["BIND_HOST"] = host
        if host != cur.bind_host:
            restart = True
        cur.bind_host = host
    if req.public_port is not None:
        if req.public_port == cur.http_port:
            raise HTTPException(400, "对外端口不能和后端端口相同")
        if req.public_port != cur.public_port:
            _apply_public_port(req.public_port)
        updates["PUBLIC_PORT"] = str(req.public_port)
        cur.public_port = req.public_port
    if req.media_root is not None:
        root = req.media_root.strip()
        if not root:
            raise HTTPException(400, "媒体根目录不能为空")
        updates["MEDIA_ROOT"] = root
        cur.media_root = root
    if req.auto_scan_enabled is not None:
        updates["AUTO_SCAN_ENABLED"] = "true" if req.auto_scan_enabled else "false"
        cur.auto_scan_enabled = req.auto_scan_enabled
    if req.auto_scan_interval_minutes is not None:
        updates["AUTO_SCAN_INTERVAL_MINUTES"] = str(req.auto_scan_interval_minutes)
        cur.auto_scan_interval_minutes = req.auto_scan_interval_minutes
    if req.scraper_prefer_local is not None:
        updates["SCRAPER_PREFER_LOCAL"] = "true" if req.scraper_prefer_local else "false"
        cur.scraper_prefer_local = req.scraper_prefer_local
    if req.scraper_internet_enabled is not None:
        updates["SCRAPER_INTERNET_ENABLED"] = "true" if req.scraper_internet_enabled else "false"
        cur.scraper_internet_enabled = req.scraper_internet_enabled
    if req.scraper_metadata_language is not None:
        lang = (req.scraper_metadata_language or "").strip() or "zh-CN"
        # Keep compact locale tags only
        allowed_lang = {
            "zh-CN", "zh-TW", "en-US", "en", "ja-JP", "ja", "ko-KR", "ko",
            "fr-FR", "de-DE", "es-ES", "pt-BR", "ru-RU",
        }
        if lang not in allowed_lang:
            # accept xx or xx-YY loosely
            if not (2 <= len(lang) <= 8 and lang.replace("-", "").isalnum()):
                raise HTTPException(400, "元数据语言无效")
        updates["SCRAPER_METADATA_LANGUAGE"] = lang
        cur.scraper_metadata_language = lang
    if req.scraper_save_artwork is not None:
        updates["SCRAPER_SAVE_ARTWORK"] = "true" if req.scraper_save_artwork else "false"
        cur.scraper_save_artwork = req.scraper_save_artwork
    if req.scraper_douban_enabled is not None:
        updates["SCRAPER_DOUBAN_ENABLED"] = "true" if req.scraper_douban_enabled else "false"
        cur.scraper_douban_enabled = req.scraper_douban_enabled
    if req.scraper_tmdb_enabled is not None:
        updates["SCRAPER_TMDB_ENABLED"] = "true" if req.scraper_tmdb_enabled else "false"
        cur.scraper_tmdb_enabled = req.scraper_tmdb_enabled
    if req.scraper_javdb_enabled is not None:
        updates["SCRAPER_JAVDB_ENABLED"] = "true" if req.scraper_javdb_enabled else "false"
        cur.scraper_javdb_enabled = req.scraper_javdb_enabled
    if req.tmdb_api_key is not None:
        key = req.tmdb_api_key.strip()
        updates["TMDB_API_KEY"] = key
        cur.tmdb_api_key = key
    if req.scraper_order is not None:
        order = (req.scraper_order or "").strip() or "nfo,tmdb,douban,javdb"
        # Normalize: keep known tokens only, preserve nfo + provider order
        allowed = {"nfo", "tmdb", "douban", "javdb"}
        parts = [p.strip().lower() for p in order.split(",") if p.strip()]
        parts = [p for p in parts if p in allowed]
        if "nfo" not in parts:
            parts = ["nfo"] + parts
        if not any(p != "nfo" for p in parts):
            parts = ["nfo", "tmdb", "douban", "javdb"]
        order = ",".join(parts)
        updates["SCRAPER_ORDER"] = order
        cur.scraper_order = order
    if req.scraper_douban_cookie is not None:
        updates["SCRAPER_DOUBAN_COOKIE"] = req.scraper_douban_cookie.strip()
        cur.scraper_douban_cookie = req.scraper_douban_cookie.strip()
    if req.scraper_javdb_cookie is not None:
        updates["SCRAPER_JAVDB_COOKIE"] = req.scraper_javdb_cookie.strip()
        cur.scraper_javdb_cookie = req.scraper_javdb_cookie.strip()
    if req.scraper_proxy is not None:
        updates["SCRAPER_PROXY"] = req.scraper_proxy.strip()
        cur.scraper_proxy = req.scraper_proxy.strip()
    if req.scraper_timeout_seconds is not None:
        updates["SCRAPER_TIMEOUT_SECONDS"] = str(req.scraper_timeout_seconds)
        cur.scraper_timeout_seconds = float(req.scraper_timeout_seconds)
    if req.usdt_pay_enabled is not None:
        updates["USDT_PAY_ENABLED"] = "true" if req.usdt_pay_enabled else "false"
        cur.usdt_pay_enabled = req.usdt_pay_enabled
    if req.usdt_pay_server is not None:
        url = (req.usdt_pay_server or "").strip().rstrip("/")
        if not url:
            raise HTTPException(400, "USDT 支付地址不能为空")
        if not (url.startswith("http://") or url.startswith("https://")):
            raise HTTPException(400, "USDT 支付地址须以 http:// 或 https:// 开头")
        updates["USDT_PAY_SERVER"] = url
        cur.usdt_pay_server = url
    internet_on = bool(cur.scraper_internet_enabled)
    if internet_on and cur.scraper_tmdb_enabled and not (cur.tmdb_api_key or "").strip():
        raise HTTPException(400, "启用 TMDB 元数据下载时需要填写 TMDB API Key")
    if updates:
        _write_env_all(updates)
        # Hot-apply auto-scan runtime without requiring restart
        try:
            from ..services.library_watcher import configure as _cfg_watcher
            _cfg_watcher(
                enabled=cur.auto_scan_enabled,
                interval_minutes=cur.auto_scan_interval_minutes,
            )
        except Exception:
            pass
        try:
            from ..services.scrapers import apply_live_config
            apply_live_config(updates)
        except Exception:
            pass
        # Hot-apply USDT payment toggles (no restart)
        if "USDT_PAY_ENABLED" in updates:
            settings.USDT_PAY_ENABLED = _env_bool(updates["USDT_PAY_ENABLED"], True)
        if "USDT_PAY_SERVER" in updates:
            settings.USDT_PAY_SERVER = updates["USDT_PAY_SERVER"]
    if restart:
        _apply_bind(cur.bind_host, cur.http_port)
        _schedule_backend_restart()
    cur.env_file = str(_ENV_PATH)
    cur.restart_required = restart and not _UNIT.exists()
    return cur
