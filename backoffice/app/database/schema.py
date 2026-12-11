"""Initialize the app schema and upgrade existing user tables."""

from sqlalchemy import MetaData, Table, inspect, select
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.schema import AddConstraint, DropConstraint

from app.database.models import Base, Branch, User, USER_BRANCH_CONSTRAINT


LEGACY_BRANCH_CONSTRAINT = "ck_users_role_branch"


def initialize_database(engine: Engine) -> None:
    """Create missing tables and allow detached, inactive staff accounts."""
    with engine.begin() as connection:
        if connection.dialect.name == "sqlite":
            # Include SQLite DDL in the transaction and serialize startup.
            connection.exec_driver_sql("BEGIN IMMEDIATE")

        Base.metadata.create_all(connection)
        checks = inspect(connection).get_check_constraints(User.__tablename__)
        if any(check["name"] == LEGACY_BRANCH_CONSTRAINT for check in checks):
            upgrade_user_branch_constraint(connection)


def upgrade_user_branch_constraint(connection: Connection) -> None:
    """Relax the branch requirement for inactive users."""
    if connection.dialect.name == "sqlite":
        rebuild_sqlite_users(connection)
        return

    if connection.dialect.name == "postgresql":
        connection.exec_driver_sql("LOCK TABLE users IN ACCESS EXCLUSIVE MODE")

    users = Table(User.__tablename__, MetaData(), autoload_with=connection)
    legacy = next(
        (
            item
            for item in users.constraints
            if item.name == LEGACY_BRANCH_CONSTRAINT
        ),
        None,
    )
    if legacy is None:
        return

    replacement = next(
        item
        for item in User.__table__.constraints
        if item.name == USER_BRANCH_CONSTRAINT
    )
    connection.execute(DropConstraint(legacy))
    connection.execute(AddConstraint(replacement, isolate_from_table=False))


def rebuild_sqlite_users(connection: Connection) -> None:
    """Copy users into a replacement table with the updated check."""
    old_users = Table(User.__tablename__, MetaData(), autoload_with=connection)
    metadata = MetaData()
    Branch.__table__.to_metadata(metadata)
    users = User.__table__.to_metadata(metadata, name="_users_branch_upgrade")
    users.create(connection)

    columns = users.c.keys()
    connection.execute(
        users.insert().from_select(
            columns, select(*(old_users.c[column] for column in columns))
        )
    )
    old_users.drop(connection)
    connection.exec_driver_sql(
        "ALTER TABLE _users_branch_upgrade RENAME TO users"
    )
