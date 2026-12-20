"""Reads must not leave transactions open: that blocks checkpoints, so the WAL
and DuckDB's memory grow until the server is killed."""
from app.db import Database


def test_reads_do_not_block_checkpoint(tmp_path):
    db = Database(tmp_path / "t.duckdb")
    try:
        db.migrate()
        db.migrate()  # second run applies nothing, like a normal restart
        assert db.value("SELECT COUNT(*) FROM picks") == 0
        assert db.value("SELECT 1 WHERE false") is None

        other = db._root.cursor()
        other.execute("CREATE TABLE t AS SELECT 1 AS x")
        other.execute("UPDATE t SET x = 2")
        other.execute("CHECKPOINT")  # raises if a read is still open
    finally:
        db.close()
