import os
import logging
from pathlib import Path

logger = logging.getLogger("creatoros.migrations")

LOCK_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "var", "migration.lock")


def _acquire_lock():
    os.makedirs(os.path.dirname(LOCK_FILE), exist_ok=True)
    f = open(LOCK_FILE, "w")
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (OSError, IOError):
        f.close()
        return None
    return f


def run_migrations():
    """Apply pending Alembic migrations. Returns (ok, message)."""
    lock = _acquire_lock()
    if lock is None:
        logger.info("Another process is running migrations; skipping.")
        return True, "skipped (locked)"
    try:
        from alembic.config import Config
        from alembic import command
        ini_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "alembic.ini")
        # alembic.ini is at backend root; adjust
        backend_root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        ini_path = os.path.join(backend_root, "alembic.ini")
        cfg = Config(ini_path)
        cfg.set_main_option("script_location", os.path.join(backend_root, "alembic"))
        cfg.set_main_option("sqlalchemy.url", __import__("app.config", fromlist=["settings"]).settings.DATABASE_URL)
        command.upgrade(cfg, "head")
        logger.info("Database migrations applied successfully.")
        return True, "ok"
    except Exception as e:
        logger.exception("Migration failed: %s", e)
        return False, str(e)
    finally:
        try:
            lock.close()
        except Exception:
            pass
        try:
            os.remove(LOCK_FILE)
        except OSError:
            pass
