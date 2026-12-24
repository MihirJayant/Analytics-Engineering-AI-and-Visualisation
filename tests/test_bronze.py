"""Unit tests for bronze loading: raw values kept as it is, safe re-runs, layout contract."""
from datetime import datetime

import duckdb
import pytest

from src import bronze
from src.db import scalar

COLUMNS = ["branch_id", "branch_name"]
NOW = datetime(2026, 1, 1, 9, 0)


@pytest.fixture
def con():
    connection = duckdb.connect()            # in-memory database, thrown away after each test
    bronze.create_bronze_tables(connection, {"branches": {"columns": COLUMNS}})
    yield connection
    connection.close()


def test_same_content_is_loaded_only_once(con, tmp_path):
    first = tmp_path / "branches.csv"
    first.write_text("branch_id,branch_name\nB01,Abbeygate\n")
    resent = tmp_path / "branches_resent.csv"
    resent.write_bytes(first.read_bytes())
    assert bronze.load_file(con, "branches", first, COLUMNS, "r1", NOW)[0] == 1
    assert bronze.load_file(con, "branches", resent, COLUMNS, "r2", NOW)[0] == 0
    assert scalar(con, "SELECT COUNT(*) FROM bronze.branches") == 1


def test_values_are_kept_exactly_as_text(con, tmp_path):
    f = tmp_path / "branches.csv"
    f.write_text("branch_id,branch_name\n b01,\n")
    bronze.load_file(con, "branches", f, COLUMNS, "r1", NOW)
    assert con.execute("SELECT branch_id, branch_name FROM bronze.branches").fetchall() == [(" b01", "")]


def test_columns_are_matched_by_name_not_position(con, tmp_path):
    f = tmp_path / "branches.csv"
    f.write_text("branch_name,branch_id\nAbbeygate,B01\n")
    bronze.load_file(con, "branches", f, COLUMNS, "r1", NOW)
    assert con.execute("SELECT branch_id, branch_name FROM bronze.branches").fetchall() == [("B01", "Abbeygate")]


def test_load_information_is_added(con, tmp_path):
    f = tmp_path / "branches.csv"
    f.write_text("branch_id,branch_name\nB01,Abbeygate\nB02,Brookfield\n")
    bronze.load_file(con, "branches", f, COLUMNS, "r1", NOW)
    rows = con.execute("SELECT _source_file, _row_number, _run_id FROM bronze.branches ORDER BY 2").fetchall()
    assert rows == [("branches.csv", 1, "r1"), ("branches.csv", 2, "r1")]


def test_a_file_with_the_wrong_columns_is_rejected(con, tmp_path):
    f = tmp_path / "branches.csv"
    f.write_text("branch_code,branch_name\nB01,Abbeygate\n")
    with pytest.raises(bronze.SchemaError):
        bronze.load_file(con, "branches", f, COLUMNS, "r1", NOW)
    assert scalar(con, "SELECT COUNT(*) FROM bronze.branches") == 0
    assert scalar(con, "SELECT COUNT(*) FROM bronze.load_log") == 0
