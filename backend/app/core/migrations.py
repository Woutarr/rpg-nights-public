"""Apply Alembic migrations for the development server."""
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.engine.url import make_url

from app.core.config import settings

logger = logging.getLogger("uvicorn.error")

_TEST_DATABASE_SUFFIX = "_test"


def should_migrate_on_startup() -> bool:
    """Migrate the dev database when the API reloads. Never touch a test database."""
    if not settings.DEBUG:
        return False
    name = make_url(settings.DATABASE_URL).database or ""
    return not name.endswith(_TEST_DATABASE_SUFFIX)


def upgrade_head() -> None:
    """Upgrade the configured database to the current Alembic head."""
    backend_root = Path(__file__).resolve().parents[2]
    cfg = Config(str(backend_root / "alembic.ini"))
    # ConfigParser treats % as interpolation.
    cfg.set_main_option("sqlalchemy.url", settings.DATABASE_URL.replace("%", "%%"))
    logger.info("Applying database migrations")
    command.upgrade(cfg, "head")
