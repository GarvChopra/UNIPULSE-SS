"""Verify the Neon setup. Reports what is actually there, never what should be.

Run:  .venv\\Scripts\\python scripts\\check_neon.py

Reads DATABASE_URL and DIRECT_URL from .env. It NEVER prints either one — every
line of output redacts the host and drops the credentials entirely. Nothing here
writes to the database except CREATE EXTENSION IF NOT EXISTS.

No dependency beyond psycopg2-binary: the .env parser is stdlib, because
python-dotenv is not in the approved stack table (CLAUDE.md, Conventions).
It lives in app/config.py and is imported here — there is one reader, not two.
"""

from __future__ import annotations

import pathlib
import sys
from urllib.parse import urlsplit

import psycopg2

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import ENV_FILE, is_pooled, load_env  # noqa: E402  (path first)


def scrub(text: str, url: str) -> str:
    """Remove the host, user and password from text before printing it.

    psycopg2's connection errors quote the full host, and on an auth failure
    they name the user: FATAL: password authentication failed for user "...".
    Without this the failure path breaks the promise the docstring makes.
    """
    parts = urlsplit(url)
    for secret in (parts.password, parts.hostname, parts.username):
        if secret:
            text = text.replace(secret, "<redacted>")
    return text


def redact(url: str) -> str:
    """Host shape only. No user, no password, no database name."""
    try:
        parts = urlsplit(url)
        host = parts.hostname or "?"
        head, _, tail = host.partition(".")
        pooled = "-pooler" in head
        return f"{head[:6]}...{'-pooler' if pooled else ''}.{tail}"
    except Exception:
        return "<unparseable>"


def check(label: str, url: str, create_extensions: bool) -> bool:
    print(f"\n=== {label} ===")
    print(f"  host      {redact(url)}")
    print(f"  pooled    {is_pooled(url)}")
    if "sslmode=" not in url:
        print("  WARN      no sslmode in the URL; Neon expects ?sslmode=require")

    try:
        conn = psycopg2.connect(url, connect_timeout=30)
    except Exception as exc:  # noqa: BLE001 - we want the real reason on screen
        print(f"  FAIL      could not connect: {type(exc).__name__}: {scrub(str(exc), url)}")
        return False

    ok = True
    try:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("SELECT version()")
            print(f"  server    {cur.fetchone()[0].split(',')[0]}")

            if create_extensions:
                for ext in ("postgis", "vector"):
                    try:
                        cur.execute(f"CREATE EXTENSION IF NOT EXISTS {ext}")
                        print(f"  created   {ext} (or already present)")
                    except Exception as exc:  # noqa: BLE001
                        print(f"  FAIL      CREATE EXTENSION {ext}: {scrub(str(exc), url)}")
                        ok = False

            cur.execute(
                "SELECT extname, extversion FROM pg_extension "
                "WHERE extname IN ('postgis','vector') ORDER BY extname"
            )
            found = dict(cur.fetchall())
            for ext in ("postgis", "vector"):
                if ext in found:
                    print(f"  INSTALLED {ext} {found[ext]}")
                else:
                    print(f"  MISSING   {ext}")
                    ok = False

            if "vector" in found:
                cur.execute("SELECT '[1,2,3]'::vector <=> '[1,2,4]'::vector")
                print(f"  vector    cosine distance round-trip OK ({cur.fetchone()[0]:.6f})")
            if "postgis" in found:
                cur.execute(
                    "SELECT ST_AsText(ST_SetSRID(ST_MakePoint(77.5,28.5),4326)::geography)"
                )
                print(f"  postgis   geography round-trip OK ({cur.fetchone()[0]})")
    finally:
        conn.close()
    return ok


def main() -> int:
    if not ENV_FILE.exists():
        sys.exit(f"FAIL  {ENV_FILE} does not exist. Copy .env.example to .env and fill it in.")
    env = load_env(ENV_FILE)
    app_url = env.get("DATABASE_URL", "")
    direct_url = env.get("DIRECT_URL", "")

    missing = [k for k, v in (("DATABASE_URL", app_url), ("DIRECT_URL", direct_url)) if not v]
    if missing:
        sys.exit(f"FAIL  empty in .env: {', '.join(missing)}")

    # DIRECT first: it is the endpoint that creates the extensions. Checking the
    # pooled endpoint before that ran reports a false MISSING, since extensions
    # are database-wide and simply did not exist yet.
    results = [
        check("DIRECT_URL    (Alembic - must be DIRECT)", direct_url, create_extensions=True),
        check("DATABASE_URL  (app - must be POOLED)", app_url, create_extensions=False),
    ]

    print("\n=== role check ===")
    if not is_pooled(app_url):
        print("  FAIL  DATABASE_URL is NOT the pooled endpoint. The app uses -pooler, and "
              "Config.check() raises on this at startup — so this is a hard failure here too.")
        results.append(False)
    if is_pooled(direct_url):
        print("  FAIL  DIRECT_URL IS pooled. Alembic must bypass the pooler — "
              "transaction-mode pooling leaks session state and corrupts migrations.")
        results.append(False)
    if all(results) and is_pooled(app_url) and not is_pooled(direct_url):
        print("  OK    pooled for the app, direct for migrations.")

    print("\n" + ("ALL CHECKS PASSED" if all(results) else "SOME CHECKS FAILED — see above"))
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
