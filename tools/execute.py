import json

import psycopg

from . import _classifier, _conn, _pending

_MAX_PREVIEW_ROWS = 50
_MAX_READ_ROWS = 1000


def execute(args: dict, **kwargs) -> str:
    sql = (args.get("sql") or "").strip().rstrip(";").strip()
    params = list(args.get("params") or [])
    risky_hint = bool(args.get("risky"))
    pending_id = args.get("pending_id")

    if not sql:
        return _err("sql is required")
    if ";" in sql:
        return _err("Multiple statements are not allowed. Submit one statement at a time.")

    category, reason = _classifier.classify(sql)
    if category == _classifier.DENIED:
        return _err("Statement is not permitted", detail=reason)

    if pending_id:
        if category != _classifier.DML:
            return _err("pending_id is only valid for DML statements (INSERT, UPDATE, DELETE, MERGE).")
        return _commit(pending_id, sql, params)

    if category == _classifier.DML or risky_hint:
        return _propose(sql, params, category)

    return _read(sql, params)


def _read(sql: str, params: list) -> str:
    try:
        with _conn.connection(read_only=True) as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            if cur.description is None:
                conn.rollback()
                return _err(
                    "Statement returned no result set under READ ONLY. "
                    "If you intended to write, use a DML statement (INSERT, UPDATE, DELETE, MERGE)."
                )
            columns = [c.name for c in cur.description]
            rows = cur.fetchmany(_MAX_READ_ROWS)
            truncated = cur.fetchone() is not None
            conn.rollback()
        return json.dumps(
            {
                "mode": "safe",
                "columns": columns,
                "rows": [list(r) for r in rows],
                "row_count": len(rows),
                "truncated": truncated,
            },
            default=str,
        )
    except psycopg.errors.ReadOnlySqlTransaction as exc:
        return _err(
            "Statement attempted to write under READ ONLY transaction. Use a DML statement.",
            detail=str(exc),
        )
    except Exception as exc:
        return _err("Read failed", detail=str(exc))


def _propose(sql: str, params: list, category: str) -> str:
    try:
        with _conn.connection(read_only=False) as conn, conn.cursor() as cur:
            cur.execute(sql, params)
            row_count = cur.rowcount
            preview_columns = None
            preview_rows = None
            if cur.description is not None:
                preview_columns = [c.name for c in cur.description]
                fetched = cur.fetchmany(_MAX_PREVIEW_ROWS)
                preview_rows = [list(r) for r in fetched]
            conn.rollback()
    except Exception as exc:
        return _err("Dry-run failed", detail=str(exc))

    pid = _pending.store(sql, params)
    return json.dumps(
        {
            "mode": "dml",
            "requires_confirmation": True,
            "pending_id": pid,
            "category": category,
            "row_count_estimate": row_count,
            "preview_columns": preview_columns,
            "preview_rows": preview_rows,
            "ttl_seconds": 300,
            "instructions": (
                "This statement was executed inside a transaction and then rolled back. "
                "Show row_count_estimate and preview_rows to the user. "
                "After explicit confirmation, call execute again with the same sql, the same params, "
                "risky=true, and pending_id."
            ),
        },
        default=str,
    )


def _commit(pending_id: str, sql: str, params: list) -> str:
    entry = _pending.pop(pending_id, sql, params)
    if not entry:
        return _err(
            "pending_id is invalid, expired, or does not match the supplied sql/params. Re-propose."
        )

    try:
        with _conn.connection(read_only=False) as conn, conn.cursor() as cur:
            cur.execute(entry["sql"], entry["params"])
            row_count = cur.rowcount
            result_columns = None
            result_rows = None
            if cur.description is not None:
                result_columns = [c.name for c in cur.description]
                fetched = cur.fetchmany(_MAX_PREVIEW_ROWS)
                result_rows = [list(r) for r in fetched]
            conn.commit()
        return json.dumps(
            {
                "mode": "committed",
                "row_count": row_count,
                "columns": result_columns,
                "rows": result_rows,
            },
            default=str,
        )
    except Exception as exc:
        return _err("Commit failed", detail=str(exc))


def _err(message: str, detail: str | None = None) -> str:
    payload = {"error": message}
    if detail is not None:
        payload["detail"] = detail
    return json.dumps(payload)
