import sqlite3, json, time, os
from contextlib import contextmanager
from pathlib import Path

LOCAL = Path(__file__).with_name("radar.db")


@contextmanager
def connect():
    url = os.getenv("DATABASE_URL")
    if url:
        import psycopg

        db = psycopg.connect(url, connect_timeout=25, prepare_threshold=None)
    else:
        db = sqlite3.connect(LOCAL, timeout=10)
    try:

        def sql(q, args=(), many=False):
            cur = db.cursor()
            if url:
                q = q.replace("?", "%s")
            if many:
                cur.executemany(q, args)
            else:
                cur.execute(q, args)
            return cur

        sql(
            "CREATE TABLE IF NOT EXISTS radar(url TEXT PRIMARY KEY, data TEXT NOT NULL, seen BIGINT NOT NULL, status TEXT DEFAULT 'Inbox')"
        )
        sql(
            "CREATE TABLE IF NOT EXISTS monitor(name TEXT PRIMARY KEY, note TEXT NOT NULL)"
        )
        yield sql
        db.commit()
    finally:
        db.close()


def save(items, name):
    now = int(time.time())
    with connect() as sql:
        sql("DELETE FROM radar WHERE seen<?", (now - 86400,))
        if items:
            sql(
                "INSERT INTO radar(url,data,seen) VALUES(?,?,?) ON CONFLICT(url) DO UPDATE SET data=excluded.data,seen=excluded.seen WHERE excluded.seen>=radar.seen",
                [(d["url"], json.dumps(d), d["seen"]) for d in items],
                True,
            )
        report(sql, name, f"{len(items)} retrieved")


def report(sql, name, note):
    sql(
        "INSERT INTO monitor VALUES (?,?) ON CONFLICT(name) DO UPDATE SET note=excluded.note",
        (name, json.dumps([int(time.time()), note])),
    )


def fetch():
    now = int(time.time())
    with connect() as sql:
        data = [
            dict(json.loads(r), status=s)
            for r, s in sql(
                "SELECT data,status FROM radar WHERE seen>? ORDER BY seen DESC",
                (now - 86400,),
            )
        ]
        notes = {k: json.loads(v) for k, v in sql("SELECT name,note FROM monitor")}
    return [d for d in data if not d["end"] or d["end"] > now], notes


def mark(url, status):
    with connect() as sql:
        sql("UPDATE radar SET status=? WHERE url=?", (status, url))


def diagnosis(exc):
    # Only return fixed text. Never expose a connection string or the raw exception.
    detail = str(exc).lower()
    for tokens, advice in [
        (
            ("password authentication", "authentication failed", "password supplied"),
            "Login rejected. Copy a fresh connection URI with the current database password.",
        ),
        (
            ("permission denied", "insufficient privilege", "read-only transaction"),
            "Database role lacks access. Use the owner of the dedicated Relay database.",
        ),
        (
            ("could not translate", "resolve host", "name resolution"),
            "Host lookup failed. Check the database hostname and provider status.",
        ),
        (
            (
                "invalid dsn",
                'missing "="',
                "invalid uri",
                "invalid connection",
                "invalid percent",
            ),
            "Invalid DATABASE_URL. Use the raw PostgreSQL URI without psql or extra quotes.",
        ),
        (
            ("timeout", "timed out"),
            "Connection timed out. Wake the database, check IP restrictions and retry.",
        ),
        (
            ("ssl", "tls", "channel binding"),
            "TLS negotiation failed. Copy the full connection URI including the provider security options.",
        ),
        (
            ("does not exist",),
            "Check database name, role and tables in the selected project.",
        ),
        (
            ("too many connections",),
            "Connection limit reached. Use the provider’s pooled connection URI.",
        ),
    ]:
        if any(t in detail for t in tokens):
            return advice
    return (
        "Database unavailable. Check the project and DATABASE_URL. Error class "
        + type(exc).__name__
    )
