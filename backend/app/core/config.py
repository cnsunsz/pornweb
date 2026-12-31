from pydantic_settings import BaseSettings
from typing import List
from pathlib import Path

_CANDIDATES = [
    Path("/etc/mediavault/mediavault.env"),
    Path(__file__).resolve().parents[2] / ".env",
]
_ENV_PATH = next((p for p in _CANDIDATES if p.exists()), _CANDIDATES[-1])
APP_VERSION = "2.1.34"

class Settings(BaseSettings):
    APP_NAME: str = "PornWeb"
    SECRET_KEY: str = "change-me-in-env"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours
    DATABASE_URL: str = "sqlite:///./data/mediavault.db"
    CORS_ORIGINS: List[str] = ["*"]
    MEDIA_ROOT: str = "/var/lib/mediavault/media"
    HTTP_PORT: int = 8099
    BIND_HOST: str = "127.0.0.1"
    PUBLIC_PORT: int = 80
    # Emby-style auto library scan (watchdog + periodic safety net for rclone FUSE)
    AUTO_SCAN_ENABLED: bool = True
    AUTO_SCAN_INTERVAL_MINUTES: int = 15
    # Optional cloud metadata (Emby/Jellyfin-style: prefer local NFO, soft-fail providers)
    SCRAPER_PREFER_LOCAL: bool = True
    SCRAPER_INTERNET_ENABLED: bool = True
    SCRAPER_METADATA_LANGUAGE: str = "zh-CN"
    SCRAPER_SAVE_ARTWORK: bool = False  # stub: not yet writing posters beside media files
    SCRAPER_DOUBAN_ENABLED: bool = False
    SCRAPER_TMDB_ENABLED: bool = False
    SCRAPER_JAVDB_ENABLED: bool = False
    TMDB_API_KEY: str = ""
    SCRAPER_ORDER: str = "nfo,tmdb,douban,javdb"
    SCRAPER_DOUBAN_COOKIE: str = ""
    SCRAPER_JAVDB_COOKIE: str = ""
    SCRAPER_PROXY: str = ""
    SCRAPER_TIMEOUT_SECONDS: float = 8.0
    # External USDT (TRC20) payment service (usdt-pay).
    # Real value lives in /etc/mediavault/mediavault.env (or backend/.env) — do not commit server IPs.
    USDT_PAY_ENABLED: bool = True  # admin can toggle; false hides usdt from methods
    USDT_PAY_SERVER: str = "http://127.0.0.1:3000"
    # Public site origin for PayPal return/cancel URLs (no trailing slash).
    PUBLIC_BASE_URL: str = "https://web.cnsz.kdns.fr"
    # PayPal Orders API v2 — leave blank to disable PayPal (USDT still works).
    PAYPAL_CLIENT_ID: str = ""
    PAYPAL_CLIENT_SECRET: str = ""
    PAYPAL_MODE: str = "sandbox"  # sandbox | live
    PAYPAL_WEBHOOK_ID: str = ""  # optional; enables webhook verification
    # Cloudflare R2 direct 302 playback (SigV4 presigned URLs for paths under R2_MOUNT_PREFIX).
    R2_DIRECT_ENABLED: bool = False
    R2_MOUNT_PREFIX: str = "/media-r2"
    R2_ENDPOINT: str = ""
    R2_BUCKET: str = ""
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_PRESIGN_TTL: int = 7200  # seconds (2 hours)
    # Tencent Cloud COS direct 302 playback (SigV4 presigned URLs for paths under COS_MOUNT_PREFIX).
    COS_DIRECT_ENABLED: bool = False
    COS_MOUNT_PREFIX: str = "/media-cos"
    COS_REGION: str = ""
    COS_BUCKET: str = ""
    COS_ENDPOINT: str = ""  # optional; defaults to https://{COS_BUCKET}.cos.{COS_REGION}.myqcloud.com
    COS_SECRET_ID: str = ""
    COS_SECRET_KEY: str = ""
    COS_PRESIGN_TTL: int = 7200  # seconds (2 hours)

    class Config:
        env_file = str(_ENV_PATH)
        env_file_encoding = "utf-8"

settings = Settings()
