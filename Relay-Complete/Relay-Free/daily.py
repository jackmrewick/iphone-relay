"""Optional read-only daily analysis. Never submits an external transaction."""

import json, os, time
from datetime import datetime
from zoneinfo import ZoneInfo
import relay_ai as ai
import engine as e
import storage as db


def table(sql):
    sql(
        "CREATE TABLE IF NOT EXISTS relay_brief(day TEXT PRIMARY KEY, payload TEXT NOT NULL)"
    )


def latest():
    with db.connect() as sql:
        table(sql)
        row = sql(
            "SELECT payload FROM relay_brief WHERE payload<>'' ORDER BY day DESC LIMIT 1"
        ).fetchone()
        return json.loads(row[0]) if row else None


def run():
    if not os.getenv("DATABASE_URL"):
        raise SystemExit("Missing DATABASE_URL")
    if not ai.credential():
        raise SystemExit("Missing key for selected AI provider")
    day = datetime.now(ZoneInfo("America/New_York")).date().isoformat()
    fresh = [
        d
        for d in ai.merged(db.fetch()[0], ai.read_files())
        if d["seen"] > time.time() - 86400
    ]
    pairs = ai.shortlist(fresh, e.defaults)
    if not pairs:
        return "No recent scorable listings"
    with db.connect() as sql:
        table(sql)
        if (
            sql(
                "INSERT INTO relay_brief VALUES (?, '') ON CONFLICT(day) DO NOTHING",
                (day,),
            ).rowcount
            != 1
        ):
            return "Already attempted today"
    answer = ai.advise(
        ai.credential(),
        "Highlight up to three candidates to review. Cite their numbers and distinguish those missing target or flagged. No actions.",
        pairs,
        e.defaults["target"],
    )
    result = dict(day=day, answer=answer["answer"], rows=[p for p, d in pairs])
    with db.connect() as sql:
        sql("UPDATE relay_brief SET payload=? WHERE day=?", (json.dumps(result), day))
        sql("DELETE FROM relay_brief WHERE day<?", (day,))
    return "Brief saved"


if __name__ == "__main__":
    try:
        print(run())
    except ai.Problem as exc:
        raise SystemExit(str(exc))
    except Exception as exc:
        raise SystemExit(db.diagnosis(exc))
