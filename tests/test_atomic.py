from __future__ import annotations

from src.common.atomic import atomic_rename, atomic_write_bytes, atomic_write_text_rows


def test_atomic_write_bytes_happy_path(tmp_path):
    final = tmp_path / "data.zip"
    tmp = atomic_write_bytes(final, b"hello world")
    assert tmp.exists()
    assert not final.exists()  # not yet renamed
    atomic_rename(tmp, final)
    assert final.read_bytes() == b"hello world"
    assert not tmp.exists()  # renamed away, not copied


def test_stale_tmp_file_does_not_survive_a_fresh_write(tmp_path):
    final = tmp_path / "data.zip"
    stale_tmp = final.with_name(final.name + ".tmp")
    stale_tmp.write_bytes(b"leftover from a crashed run")

    tmp = atomic_write_bytes(final, b"fresh content")
    atomic_rename(tmp, final)

    assert final.read_bytes() == b"fresh content"


def test_atomic_write_text_rows_full_rewrite(tmp_path):
    path = tmp_path / "audit.csv"
    atomic_write_text_rows(path, ["a", "b"], [["1", "2"]])
    assert path.read_text().splitlines() == ["a,b", "1,2"]

    # A second write fully replaces the file rather than appending garbage.
    atomic_write_text_rows(path, ["a", "b"], [["1", "2"], ["3", "4"]])
    assert path.read_text().splitlines() == ["a,b", "1,2", "3,4"]
    assert not path.with_name(path.name + ".tmp").exists()
