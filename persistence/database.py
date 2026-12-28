"""Database connection and migration helpers."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import psycopg

DEFAULT_MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


@dataclass(frozen=True)
class DatabaseConfig:
    """PostgreSQL connection settings loaded from environment variables."""

    host: str = "localhost"
    port: int = 5432
    dbname: str = "xml_parallel"
    user: str = "postgres"
    password: str = "postgres"

    @classmethod
    def from_env(cls) -> DatabaseConfig:
        """Build configuration from standard DATABASE_* environment variables."""
        return cls(
            host=os.getenv("DATABASE_HOST", "localhost"),
            port=int(os.getenv("DATABASE_PORT", "5432")),
            dbname=os.getenv("DATABASE_NAME", "xml_parallel"),
            user=os.getenv("DATABASE_USER", "postgres"),
            password=os.getenv("DATABASE_PASSWORD", "postgres"),
        )

    def dsn(self) -> str:
        """Return a libpq connection string."""
        return (
            f"host={self.host} port={self.port} dbname={self.dbname} "
            f"user={self.user} password={self.password}"
        )


def get_connection(config: DatabaseConfig | None = None) -> psycopg.Connection:
    """Open a new PostgreSQL connection with autocommit disabled."""
    cfg = config or DatabaseConfig.from_env()
    return psycopg.connect(cfg.dsn(), autocommit=False)


def apply_migrations(
    conn: psycopg.Connection,
    migrations_dir: Path = DEFAULT_MIGRATIONS_DIR,
) -> list[str]:
    """Execute SQL migration files in lexical order inside a transaction."""
    applied: list[str] = []
    sql_files = sorted(migrations_dir.glob("*.sql"))
    with conn.transaction():
        with conn.cursor() as cur:
            for sql_file in sql_files:
                cur.execute(sql_file.read_text(encoding="utf-8"))
                applied.append(sql_file.name)
    return applied
