"""Keep pytest from dropping the development database."""
import psycopg2
from psycopg2 import sql
from sqlalchemy.engine.url import make_url

DEV_DATABASE_NAME = "structura_ludis"
TEST_DATABASE_NAME = "structura_ludis_test"


def resolve_test_database_url(url: str) -> str:
    """Return a database URL that is safe for drop_all / create_all.

    The dev database name is rewritten to the dedicated test database.
    Any other name (including CI's structuraludis_test) is left unchanged.
    """
    parsed = make_url(url)
    if parsed.database == DEV_DATABASE_NAME:
        parsed = parsed.set(database=TEST_DATABASE_NAME)
    if parsed.database == DEV_DATABASE_NAME:
        raise RuntimeError(
            "Refusing to run tests against the dev database "
            f"{DEV_DATABASE_NAME!r}."
        )
    return parsed.render_as_string(hide_password=False)


def ensure_test_database(url: str) -> None:
    """Create the test database when it does not exist yet."""
    assert_safe_to_reset(url)
    parsed = make_url(url)
    dbname = parsed.database
    if not dbname:
        raise RuntimeError("Test database URL has no database name")

    conn = psycopg2.connect(
        host=parsed.host or "localhost",
        port=parsed.port or 5432,
        user=parsed.username,
        password=parsed.password,
        dbname="postgres",
    )
    conn.autocommit = True
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (dbname,))
            if cur.fetchone():
                return
            cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(dbname)))
    except psycopg2.errors.DuplicateDatabase:
        return
    finally:
        conn.close()


def assert_safe_to_reset(url: str) -> None:
    """Raise if a test is about to wipe the dev database."""
    name = make_url(url).database
    if name == DEV_DATABASE_NAME:
        raise RuntimeError(
            "Refusing to drop tables in the dev database "
            f"{DEV_DATABASE_NAME!r}. Tests must use {TEST_DATABASE_NAME!r}."
        )
