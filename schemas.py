EXECUTE = {
    "name": "execute",
    "description": (
        "Run a single SQL statement against the Lab10 config database.\n\n"
        "Allowed statements:\n"
        "  - Reads: SELECT, WITH (read-only), SHOW, EXPLAIN (without ANALYZE on writes), VALUES, TABLE.\n"
        "  - DML writes: INSERT, UPDATE, DELETE, MERGE, and CTEs that wrap them.\n\n"
        "Denied statements (rejected before execution):\n"
        "  - DDL: CREATE, ALTER, DROP, TRUNCATE, RENAME, COMMENT.\n"
        "  - Privilege/control: GRANT, REVOKE, REASSIGN.\n"
        "  - Utility/session: COPY, CALL, DO, VACUUM, CLUSTER, REINDEX, REFRESH, SET, RESET, LOCK, LISTEN, NOTIFY, PREPARE, EXECUTE, DEALLOCATE.\n"
        "  - Transaction control: BEGIN, COMMIT, ROLLBACK, SAVEPOINT.\n\n"
        "Two-step flow for DML writes:\n"
        "  1) Call with risky=true. The server dry-runs the statement inside a transaction, rolls back, "
        "and returns a pending_id with a preview of the affected rows.\n"
        "  2) Show the preview to the user and wait for explicit confirmation. Then call again with the "
        "same sql, same params, risky=true, and pending_id to commit.\n\n"
        "Read statements execute immediately under a READ ONLY transaction with a row cap.\n\n"
        "Server-side guarantees:\n"
        "  - A built-in classifier rejects DDL and other non-DML categories regardless of the risky flag.\n"
        "  - DML statements always go through the dry-run + confirmation flow, even if risky=false.\n"
        "  - The read path runs under BEGIN READ ONLY, so any missed write is refused by Postgres.\n"
        "  - Multiple statements per call are rejected. Submit one statement at a time.\n"
        "  - Parameterize all user input via the params array; do not concatenate values into sql.\n"
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "sql": {
                "type": "string",
                "description": "A single SQL statement. Use %s placeholders (psycopg style) for parameters. Do not include trailing semicolons or multiple statements.",
            },
            "params": {
                "type": "array",
                "items": {},
                "description": "Positional parameters substituted into %s placeholders. Always parameterize untrusted input.",
            },
            "risky": {
                "type": "boolean",
                "description": "Hint that the statement is a write (INSERT, UPDATE, DELETE, MERGE). DML always goes through the confirmation flow regardless of this flag; DDL and other non-DML statements are denied regardless of this flag.",
            },
            "pending_id": {
                "type": "string",
                "description": "Returned by a previous risky call. Pass it together with the same sql, params, and risky=true to commit. Single-use, 5-minute TTL.",
            },
        },
        "required": ["sql"],
    },
}
