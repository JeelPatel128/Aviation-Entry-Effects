"""PID-based lock so only one downloader instance ever touches the cache.

Turns "only launch through the tracked mechanism" (a procedure, which fails
at 11pm in week five) into something the code itself refuses to violate.
See PROGRESS.md, 2026-08-06, for the concurrency near-miss that motivated
this.
"""
from __future__ import annotations

import os
from pathlib import Path


class LockHeldError(RuntimeError):
    pass


def _pid_is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False  # no such process: definitely dead
    except PermissionError:
        return True  # exists, owned by someone else: definitely alive
    else:
        return True


def acquire(lock_path: Path) -> None:
    """Write our PID to lock_path, or raise LockHeldError if another live
    process already holds it. A lock file naming a dead PID is stale and is
    cleared automatically."""
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    if lock_path.exists():
        raw = lock_path.read_text().strip()
        existing_pid = int(raw) if raw.isdigit() else None
        if existing_pid is not None and _pid_is_alive(existing_pid):
            raise LockHeldError(
                f"Another instance is already running (PID {existing_pid}, lock file "
                f"{lock_path}). Refusing to start a second copy against the same cache "
                "— see PROGRESS.md for why this matters."
            )
        lock_path.unlink()  # stale: unparsable or dead PID
    lock_path.write_text(str(os.getpid()))


def release(lock_path: Path) -> None:
    try:
        lock_path.unlink()
    except FileNotFoundError:
        pass
