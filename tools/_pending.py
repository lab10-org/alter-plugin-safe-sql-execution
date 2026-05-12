import fcntl
import json
import os
import secrets
import time

_TTL_SECONDS = 5 * 60
_DEFAULT_PATH = os.path.join(
    os.environ.get("HOME", "/root"), ".hermes", "safe-sql-execution-pending.json"
)


def _path() -> str:
    return os.environ.get("SAFE_SQL_PENDING_PATH", _DEFAULT_PATH)


def _open_locked(path: str) -> int:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
    fcntl.flock(fd, fcntl.LOCK_EX)
    return fd


def _read_all(fd: int) -> dict:
    os.lseek(fd, 0, os.SEEK_SET)
    raw = b""
    while True:
        chunk = os.read(fd, 65536)
        if not chunk:
            break
        raw += chunk
        if len(raw) > 1 << 20:
            break
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except Exception:
        return {}


def _write_all(fd: int, data: dict) -> None:
    encoded = json.dumps(data, separators=(",", ":")).encode()
    os.lseek(fd, 0, os.SEEK_SET)
    os.ftruncate(fd, 0)
    os.write(fd, encoded)
    os.fsync(fd)


def _purge(data: dict, now: float) -> dict:
    return {k: v for k, v in data.items() if v["expires_at"] > now}


def store(sql: str, params: list) -> str:
    pid = secrets.token_urlsafe(16)
    fd = _open_locked(_path())
    try:
        data = _purge(_read_all(fd), time.time())
        data[pid] = {
            "sql": sql,
            "params": list(params),
            "expires_at": time.time() + _TTL_SECONDS,
        }
        _write_all(fd, data)
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
    return pid


def pop(pending_id: str, expected_sql: str, expected_params: list) -> dict | None:
    fd = _open_locked(_path())
    try:
        data = _purge(_read_all(fd), time.time())
        entry = data.pop(pending_id, None)
        _write_all(fd, data)
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)
    if not entry:
        return None
    if entry["sql"] != expected_sql or list(entry["params"]) != list(expected_params):
        return None
    return entry
