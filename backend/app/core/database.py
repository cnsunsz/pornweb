from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Session
from .config import settings

def _sync_url(url: str) -> str:
    return (url or "").replace("sqlite+aiosqlite", "sqlite")

_URL = _sync_url(settings.DATABASE_URL)
_connect = {"check_same_thread": False} if _URL.startswith("sqlite") else {}
engine = create_engine(_URL, echo=False, connect_args=_connect, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)

if _URL.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, connection_record):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA temp_store=MEMORY")
        cur.execute("PRAGMA cache_size=-16000")
        cur.execute("PRAGMA busy_timeout=8000")
        cur.close()

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def _migrate_media_columns(sync_conn):
    """Additive SQLite ALTERs; tolerate multi-worker races (duplicate column)."""
    try:
        rows = sync_conn.execute(text("PRAGMA table_info(media_items)")).fetchall()
    except Exception:
        return
    cols = {r[1] for r in rows}
    alters = []
    if "extra_files" not in cols:
        alters.append("ALTER TABLE media_items ADD COLUMN extra_files TEXT DEFAULT '[]'")
    if "duration" not in cols:
        alters.append("ALTER TABLE media_items ADD COLUMN duration FLOAT DEFAULT 0")
    if "nfo_mtime" not in cols:
        alters.append("ALTER TABLE media_items ADD COLUMN nfo_mtime FLOAT")
    for sql in alters:
        try:
            sync_conn.execute(text(sql))
        except Exception as exc:
            # Another uvicorn worker may have added the column first.
            if "duplicate column" not in str(exc).lower():
                raise

def _migrate_access_columns(sync_conn):
    """Add membership / invite duration columns. Existing users keep NULL = permanent."""
    try:
        user_cols = {r[1] for r in sync_conn.execute(text("PRAGMA table_info(users)")).fetchall()}
    except Exception:
        user_cols = set()
    if user_cols and "access_expires_at" not in user_cols:
        try:
            sync_conn.execute(text("ALTER TABLE users ADD COLUMN access_expires_at DATETIME"))
        except Exception as exc:
            if "duplicate column" not in str(exc).lower():
                raise
    try:
        inv_cols = {r[1] for r in sync_conn.execute(text("PRAGMA table_info(invite_codes)")).fetchall()}
    except Exception:
        inv_cols = set()
    if inv_cols and "duration_days" not in inv_cols:
        try:
            sync_conn.execute(text("ALTER TABLE invite_codes ADD COLUMN duration_days INTEGER"))
        except Exception as exc:
            if "duplicate column" not in str(exc).lower():
                raise


def _migrate_library_acl(sync_conn):
    """Create user_library_access if needed; seed ALL libs for every existing user (once)."""
    # Table created via metadata.create_all; seed only when empty for existing users.
    try:
        sync_conn.execute(text(
            """
            CREATE TABLE IF NOT EXISTS user_library_access (
                id INTEGER NOT NULL PRIMARY KEY,
                user_id INTEGER NOT NULL,
                library_id INTEGER NOT NULL,
                created_at DATETIME,
                CONSTRAINT uq_user_library_access UNIQUE (user_id, library_id),
                FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY(library_id) REFERENCES media_libraries (id) ON DELETE CASCADE
            )
            """
        ))
    except Exception:
        pass
    try:
        n = sync_conn.execute(text("SELECT COUNT(*) FROM user_library_access")).scalar()
    except Exception:
        return
    if n and int(n) > 0:
        return  # already seeded / in use
    try:
        users = [r[0] for r in sync_conn.execute(text("SELECT id FROM users")).fetchall()]
        libs = [r[0] for r in sync_conn.execute(text("SELECT id FROM media_libraries")).fetchall()]
    except Exception:
        return
    if not users or not libs:
        return
    for uid in users:
        for lid in libs:
            try:
                sync_conn.execute(
                    text(
                        "INSERT OR IGNORE INTO user_library_access (user_id, library_id, created_at) "
                        "VALUES (:u, :l, CURRENT_TIMESTAMP)"
                    ),
                    {"u": uid, "l": lid},
                )
            except Exception:
                pass

def _migrate_payment_columns(sync_conn):
    """Add method / provider_order_id for PayPal; existing rows stay usdt."""
    try:
        cols = {r[1] for r in sync_conn.execute(text("PRAGMA table_info(payment_orders)")).fetchall()}
    except Exception:
        return
    if not cols:
        return
    alters = []
    if "method" not in cols:
        alters.append("ALTER TABLE payment_orders ADD COLUMN method VARCHAR(16) DEFAULT 'usdt'")
    if "provider_order_id" not in cols:
        alters.append("ALTER TABLE payment_orders ADD COLUMN provider_order_id VARCHAR(64) DEFAULT ''")
    for sql in alters:
        try:
            sync_conn.execute(text(sql))
        except Exception as exc:
            if "duplicate column" not in str(exc).lower():
                raise


def _migrate_indexes(sync_conn):
    """Create hot-path indexes for listing, sorting, and continue-watching."""
    stmts = [
        "CREATE INDEX IF NOT EXISTS ix_media_items_created_at ON media_items (created_at DESC)",
        "CREATE INDEX IF NOT EXISTS ix_media_items_folder ON media_items (folder)",
        "CREATE INDEX IF NOT EXISTS ix_media_items_category ON media_items (category)",
        "CREATE INDEX IF NOT EXISTS ix_playback_progress_user_updated ON playback_progress (user_id, updated_at DESC)",
    ]
    for sql in stmts:
        try:
            sync_conn.execute(text(sql))
        except Exception:
            pass


def init_db():
    from ..models import User, MediaItem, MediaLibrary, PlaybackProgress, ScanJob, ActorPhoto, InviteCode, UserLibraryAccess, PaymentOrder  # noqa: F401
    try:
        Base.metadata.create_all(bind=engine)
    except Exception as exc:
        if "already exists" not in str(exc).lower():
            raise
    with engine.begin() as conn:
        _migrate_media_columns(conn)
        _migrate_access_columns(conn)
        _migrate_library_acl(conn)
        _migrate_payment_columns(conn)
        _migrate_indexes(conn)
