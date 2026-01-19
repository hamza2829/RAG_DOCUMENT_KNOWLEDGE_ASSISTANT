from __future__ import annotations

import os
from pathlib import Path

import psycopg
from psycopg import errors


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    schema_path = root / "backend" / "db" / "schema.sql"
    if not schema_path.exists():
        raise SystemExit(f"schema.sql not found at: {schema_path}")

    host = os.getenv("POSTGRES_HOST", "localhost")
    port = int(os.getenv("POSTGRES_PORT", "5432"))
    db = os.getenv("POSTGRES_DB", "ragdb")
    user = os.getenv("POSTGRES_USER", "rag")
    password = os.getenv("POSTGRES_PASSWORD", "ragpassword")

    dsn = f"postgresql://{user}:{password}@{host}:{port}/{db}"
    sql = schema_path.read_text(encoding="utf-8")

    try:
        with psycopg.connect(dsn, autocommit=True) as conn:
            with conn.cursor() as cur:
                # Preflight: if tables already exist but are owned by a different role,
                # later schema statements (indexes, alters) will fail with InsufficientPrivilege.
                cur.execute(
                    """
                    SELECT tablename, tableowner
                    FROM pg_tables
                    WHERE schemaname = 'public' AND tablename IN ('documents', 'chunks')
                    ORDER BY tablename;
                    """
                )
                existing = cur.fetchall()
                wrong_owner = [(t, o) for (t, o) in existing if o != user]
                if wrong_owner:
                    details = "\n".join([f"- {t} is owned by '{o}'" for (t, o) in wrong_owner])
                    raise SystemExit(
                        "Schema cannot be applied with the current DB user because existing tables are owned by a different role.\n\n"
                        f"Connected as: {user}\n"
                        "Existing tables:\n"
                        f"{details}\n\n"
                        "Fix options:\n"
                        "1) Change ownership (recommended): connect as the table owner or a superuser and run:\n"
                        f"   ALTER TABLE public.documents OWNER TO {user};\n"
                        f"   ALTER TABLE public.chunks OWNER TO {user};\n\n"
                        "2) Or drop and recreate (deletes ingested data):\n"
                        "   DROP TABLE IF EXISTS public.chunks CASCADE;\n"
                        "   DROP TABLE IF EXISTS public.documents CASCADE;\n\n"
                        "Then re-run: python backend/db/init_db.py"
                    )
                cur.execute(sql)
    except errors.UndefinedFile as e:
        # Common on Windows when pgvector isn't installed into Postgres
        msg = str(e)
        if "vector.control" in msg or "extension \"vector\" is not available" in msg:
            raise SystemExit(
                "pgvector is not installed in your PostgreSQL instance yet.\n\n"
                "How to fix:\n"
                "- Install pgvector for your PostgreSQL major version (e.g. 17)\n"
                "- Ensure these files exist on the Postgres server machine:\n"
                "  share/extension/vector.control and vector--*.sql\n"
                "  lib/vector.dll\n\n"
                "Then re-run this script."
            ) from e
        raise
    except errors.InsufficientPrivilege as e:
        raise SystemExit(
            "Insufficient privileges while applying schema. This usually means the tables already exist and are owned by another role.\n"
            "Run this script with a DB user that owns the tables, or change table ownership to match POSTGRES_USER.\n\n"
            "Tip: check table owners with:\n"
            "  SELECT tablename, tableowner FROM pg_tables WHERE schemaname='public' AND tablename IN ('documents','chunks');"
        ) from e

    print("OK: schema applied")


if __name__ == "__main__":
    main()
