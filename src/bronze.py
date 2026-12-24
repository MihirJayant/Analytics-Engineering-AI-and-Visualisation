"""Bronze layer: keep every raw file exactly as it came, plus load information.

Rules
- Every value is stored as text, as it is: no trimming, no type change, no fixing.
- Every row gets load info: _source_file, _file_sha256, _row_number, _run_id, _loaded_at.
- If a file's content (SHA-256 fingerprint) is already in bronze.load_log, I skip it.
  So running the pipeline two times, or getting the same file again, never doubles rows.
- If a file's columns are different from config.yaml, I reject it before writing anything.
"""
import hashlib
import logging

import pandas as pd

from src.db import scalar

log = logging.getLogger("pipeline")

LOAD_COLUMNS = ["_source_file", "_file_sha256", "_row_number", "_run_id", "_loaded_at"]


class SchemaError(Exception):
    """A raw file does not have the columns my data dictionary says."""


def file_sha256(path):
    """Fingerprint of a file's content. Same bytes always give the same 64-character code."""
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def read_raw_csv(path):
    """Read a CSV with every value as text, same as in the file (a blank stays '')."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def check_columns(df, expected, file_name):
    """Stop if the file's columns are not exactly the expected set (order can be different)."""
    found, wanted = set(df.columns), set(expected)
    if found != wanted:
        raise SchemaError(f"{file_name}: missing columns {sorted(wanted - found)}, "
                          f"unexpected columns {sorted(found - wanted)}")


def create_bronze_tables(con, sources):
    """Make the bronze schema, the load log and one all-text table for each source (if missing)."""
    con.execute("CREATE SCHEMA IF NOT EXISTS bronze")
    con.execute("""CREATE TABLE IF NOT EXISTS bronze.load_log (
        run_id VARCHAR, source VARCHAR, file_name VARCHAR, file_sha256 VARCHAR,
        rows_loaded INTEGER, loaded_at TIMESTAMP)""")
    for name, source in sources.items():
        data_cols = ", ".join(f'"{c}" VARCHAR' for c in source["columns"])
        con.execute(f"""CREATE TABLE IF NOT EXISTS bronze.{name} (
            {data_cols}, _source_file VARCHAR, _file_sha256 VARCHAR,
            _row_number INTEGER, _run_id VARCHAR, _loaded_at TIMESTAMP)""")


def load_file(con, source_name, path, columns, run_id, loaded_at):
    """Put one raw file into bronze.<source_name>. All rows go in, or none.

    INPUT:  open DuckDB connection, source name, file path, expected columns,
            run id and load time
    OUTPUT: (rows written, status). 0 rows and "skipped" if this content was loaded before
    """
    sha = file_sha256(path)
    seen = scalar(con, "SELECT COUNT(*) FROM bronze.load_log WHERE file_sha256 = ?", [sha])
    if seen:
        return 0, "skipped (content already loaded)"

    df = read_raw_csv(path)
    check_columns(df, columns, path.name)
    df = df[columns].copy()                  # line up columns by name, not by position
    df["_source_file"] = path.name
    df["_file_sha256"] = sha
    df["_row_number"] = range(1, len(df) + 1)  # 1 = first data row after the header
    df["_run_id"] = run_id
    df["_loaded_at"] = loaded_at

    con.register("incoming", df)
    try:
        con.execute("BEGIN TRANSACTION")
        con.execute(f"INSERT INTO bronze.{source_name} SELECT * FROM incoming")
        con.execute("INSERT INTO bronze.load_log VALUES (?, ?, ?, ?, ?, ?)",
                    [run_id, source_name, path.name, sha, len(df), loaded_at])
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.unregister("incoming")
    return len(df), "loaded"


def run(con, cfg, run_id, loaded_at, checks, full_refresh=False):
    """Load every raw file that bronze has not seen yet, then check the bronze tables."""
    if full_refresh:
        log.info("Full refresh: dropping the bronze schema")
        con.execute("DROP SCHEMA IF EXISTS bronze CASCADE")
    create_bronze_tables(con, cfg["sources"])
    raw_dir = cfg["paths"]["raw_dir"]

    for name, source in cfg["sources"].items():
        files = sorted(raw_dir.glob(source["pattern"]))
        checks.check("bronze", name, f"at least one file matches {source['pattern']}",
                     0 if files else 1, "fail")
        for path in files:
            rows, status = load_file(con, name, path, source["columns"], run_id, loaded_at)
            log.info(f"[bronze] {path.name}: {status}, {rows} rows")

    for name in cfg["sources"]:
        n_rows = scalar(con, f"SELECT COUNT(*) FROM bronze.{name}")
        checks.check("bronze", name, "table is not empty", 0 if n_rows else 1, "fail")
        # each logged file must have exactly the rows the log says (nothing lost, nothing double)
        bad = con.execute(f"""
            SELECT l.file_name FROM bronze.load_log l
            LEFT JOIN (SELECT _file_sha256, COUNT(*) AS n FROM bronze.{name} GROUP BY 1) b
                   ON b._file_sha256 = l.file_sha256
            WHERE l.source = ? AND COALESCE(b.n, 0) <> l.rows_loaded""", [name]).fetchall()
        checks.check("bronze", name, "row count matches the load log", len(bad), "fail")
    dup_files = con.execute("""SELECT file_sha256 FROM bronze.load_log
                               GROUP BY 1 HAVING COUNT(*) > 1""").fetchall()
    checks.check("bronze", "load_log", "no file content loaded twice", len(dup_files), "fail")
