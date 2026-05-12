import re

SAFE = "safe"
DML = "dml"
DENIED = "denied"

_DML_KEYWORDS = {"INSERT", "UPDATE", "DELETE", "MERGE", "UPSERT"}

_DDL_KEYWORDS = {
    "CREATE", "ALTER", "DROP", "TRUNCATE", "RENAME", "COMMENT",
}

_OTHER_DENIED_KEYWORDS = {
    "GRANT", "REVOKE", "REASSIGN",
    "COPY", "IMPORT",
    "CALL", "DO",
    "VACUUM", "CLUSTER", "REINDEX", "REFRESH",
    "SECURITY", "SET", "RESET",
    "LISTEN", "NOTIFY", "UNLISTEN",
    "LOCK", "PREPARE", "EXECUTE", "DEALLOCATE",
    "BEGIN", "START", "COMMIT", "ROLLBACK", "SAVEPOINT", "RELEASE", "END",
}

_SAFE_KEYWORDS = {"SELECT", "WITH", "SHOW", "EXPLAIN", "VALUES", "TABLE"}

_COMMENT_RE = re.compile(r"(--[^\n]*\n)|(/\*.*?\*/)", re.DOTALL)
_WORD_RE = re.compile(r"[A-Za-z]+")
_DML_INSIDE_RE = re.compile(r"\b(INSERT|UPDATE|DELETE|MERGE)\b", re.IGNORECASE)
_DDL_INSIDE_RE = re.compile(r"\b(CREATE|ALTER|DROP|TRUNCATE|RENAME|COMMENT)\b", re.IGNORECASE)
_EXPLAIN_PREFIX_RE = re.compile(r"^\s*EXPLAIN\b(\s+\([^)]*\))?(\s+ANALYZE\b)?", re.IGNORECASE)


def _strip_comments(sql: str) -> str:
    return _COMMENT_RE.sub(" ", sql)


def _first_keyword(sql: str) -> str:
    match = _WORD_RE.search(_strip_comments(sql))
    return match.group(0).upper() if match else ""


def classify(sql: str) -> tuple[str, str]:
    keyword = _first_keyword(sql)
    if not keyword:
        return (DENIED, "Empty statement.")

    if keyword == "EXPLAIN":
        if re.search(r"\bEXPLAIN\b[^;]*\bANALYZE\b", sql, re.IGNORECASE):
            inner = _EXPLAIN_PREFIX_RE.sub("", sql, count=1)
            return classify(inner)
        return (SAFE, "")

    if keyword == "WITH":
        stripped = _strip_comments(sql)
        if _DDL_INSIDE_RE.search(stripped):
            return (DENIED, "CTE wraps a DDL statement. DDL is not allowed.")
        if _DML_INSIDE_RE.search(stripped):
            return (DML, "")
        return (SAFE, "")

    if keyword in _DML_KEYWORDS:
        return (DML, "")

    if keyword in _DDL_KEYWORDS:
        return (DENIED, f"{keyword} is a DDL statement. Only DML (INSERT, UPDATE, DELETE, MERGE) and read statements are allowed.")

    if keyword in _OTHER_DENIED_KEYWORDS:
        return (DENIED, f"{keyword} is not allowed. Only SELECT/SHOW/EXPLAIN/VALUES/TABLE/WITH and DML (INSERT, UPDATE, DELETE, MERGE) are permitted.")

    if keyword in _SAFE_KEYWORDS:
        return (SAFE, "")

    return (DENIED, f"Unrecognized statement keyword: {keyword}.")
