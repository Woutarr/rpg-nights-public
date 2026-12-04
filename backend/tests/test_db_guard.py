"""The test runner must not target the development database."""
from sqlalchemy.engine.url import make_url

from tests.db_guard import (
    DEV_DATABASE_NAME,
    TEST_DATABASE_NAME,
    assert_safe_to_reset,
    resolve_test_database_url,
)


def test_dev_database_is_rewritten_to_test_database():
    url = (
        "postgresql+asyncpg://sl_admin:sl_password@sl-db:5432/"
        f"{DEV_DATABASE_NAME}"
    )
    resolved = resolve_test_database_url(url)
    parsed = make_url(resolved)
    assert parsed.database == TEST_DATABASE_NAME
    assert parsed.username == "sl_admin"
    assert parsed.password == "sl_password"
    assert parsed.host == "sl-db"


def test_localhost_dev_database_is_rewritten():
    url = (
        "postgresql+asyncpg://sl_admin:sl_password@localhost:5432/"
        f"{DEV_DATABASE_NAME}"
    )
    resolved = resolve_test_database_url(url)
    assert make_url(resolved).database == TEST_DATABASE_NAME
    assert make_url(resolved).host == "localhost"


def test_existing_test_database_is_unchanged():
    url = (
        "postgresql+asyncpg://structuraludis:structuraludis@localhost:5432/"
        "structuraludis_test"
    )
    assert resolve_test_database_url(url) == url


def test_assert_safe_to_reset_rejects_dev_database():
    url = f"postgresql+asyncpg://sl_admin:sl_password@sl-db:5432/{DEV_DATABASE_NAME}"
    try:
        assert_safe_to_reset(url)
    except RuntimeError as exc:
        assert DEV_DATABASE_NAME in str(exc)
    else:
        raise AssertionError("dev database reset was allowed")


def test_assert_safe_to_reset_allows_test_database():
    url = f"postgresql+asyncpg://sl_admin:sl_password@sl-db:5432/{TEST_DATABASE_NAME}"
    assert_safe_to_reset(url)


def test_startup_migration_runs_for_dev_database(monkeypatch):
    from app.core import migrations

    monkeypatch.setattr(migrations.settings, "DEBUG", True)
    monkeypatch.setattr(
        migrations.settings,
        "DATABASE_URL",
        f"postgresql+asyncpg://sl_admin:sl_password@sl-db:5432/{DEV_DATABASE_NAME}",
    )
    assert migrations.should_migrate_on_startup() is True


def test_startup_migration_skips_test_databases(monkeypatch):
    from app.core import migrations

    monkeypatch.setattr(migrations.settings, "DEBUG", True)
    monkeypatch.setattr(
        migrations.settings,
        "DATABASE_URL",
        "postgresql+asyncpg://structuraludis:structuraludis@localhost:5432/structuraludis_test",
    )
    assert migrations.should_migrate_on_startup() is False


def test_startup_migration_skips_when_debug_is_off(monkeypatch):
    from app.core import migrations

    monkeypatch.setattr(migrations.settings, "DEBUG", False)
    monkeypatch.setattr(
        migrations.settings,
        "DATABASE_URL",
        f"postgresql+asyncpg://sl_admin:sl_password@sl-db:5432/{DEV_DATABASE_NAME}",
    )
    assert migrations.should_migrate_on_startup() is False
