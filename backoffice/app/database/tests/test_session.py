from sqlalchemy import text

from app.database.session import engine, get_db, is_sqlite


def test_engine_uses_sqlite():
    assert engine.url.get_backend_name() == "sqlite"
    assert is_sqlite is True


def test_engine_connects():
    with engine.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar() == 1


def test_foreign_keys_enabled():
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1


def test_get_db_gives_working_session():
    generator = get_db()
    db = next(generator)
    assert db.execute(text("SELECT 1")).scalar() == 1
    generator.close()
