"""Tests for src.common.lockfile.

Directly targets the concurrency near-miss logged in PROGRESS.md (2026-08-06):
two copies of the downloader ran against the same cache for ~30 seconds
before being caught by hand. These tests prove the lock now makes that
structurally impossible rather than relying on the operator not launching a
second copy.
"""
from __future__ import annotations

import os
import subprocess
import sys

import pytest

from src.common.lockfile import LockHeldError, acquire, release


def test_live_lock_blocks_a_second_acquire(tmp_path):
    lock_path = tmp_path / "download.lock"
    acquire(lock_path)  # we hold it now, under our own (live) PID
    try:
        with pytest.raises(LockHeldError) as exc_info:
            acquire(lock_path)
        assert str(os.getpid()) in str(exc_info.value)
    finally:
        release(lock_path)


def test_stale_lock_is_cleared_and_acquired(tmp_path):
    lock_path = tmp_path / "download.lock"
    # Spawn a real process, let it exit, then use its now-dead PID to write
    # a genuinely stale lock (not a guessed unused number).
    proc = subprocess.Popen([sys.executable, "-c", "pass"])
    dead_pid = proc.pid
    proc.wait()
    lock_path.write_text(str(dead_pid))

    acquire(lock_path)  # should clear the stale lock and succeed
    try:
        assert lock_path.read_text().strip() == str(os.getpid())
    finally:
        release(lock_path)


def test_release_is_idempotent(tmp_path):
    lock_path = tmp_path / "download.lock"
    release(lock_path)  # no lock exists yet; must not raise
    acquire(lock_path)
    release(lock_path)
    release(lock_path)  # already released; must not raise
    assert not lock_path.exists()


def test_unparsable_lock_contents_treated_as_stale(tmp_path):
    lock_path = tmp_path / "download.lock"
    lock_path.write_text("not-a-pid")
    acquire(lock_path)  # must not crash on garbage contents
    try:
        assert lock_path.read_text().strip() == str(os.getpid())
    finally:
        release(lock_path)
