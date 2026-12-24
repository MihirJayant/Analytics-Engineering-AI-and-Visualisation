"""End-to-end tests: the full pipeline on a tiny hand-made export, where every answer can be worked out by hand."""
import hashlib

import duckdb
import pytest
import yaml

from run_pipeline import main
from src.settings import PROJECT_ROOT

RAW_FILES = {
    "branches.csv": "branch_id,branch_name,area,opened_year\n"
                    "B01,Abbeygate,North,1962\n"
                    "B02,Brookfield,North,1974\n",
    "items.csv": "item_id,title,item_type,category,replacement_cost,home_branch_id\n"
                 "I0001,The Quiet River,Book,Fiction,£10.00,B01\n"
                 "I0002,The Lost Map,DVD,films,8.50,B02\n"
                 "I0003,The Old Clock,Book,Childrens,5.00,B01\n",          # never borrowed
    # M00001 comes two times in two formats (same member). M00002 has no postcode
    "members.csv": "member_id,join_date,age_band,membership_type,home_branch_id,postcode\n"
                   "M00001,2020-05-01,35 to 59,Standard,B01,zz1 2ab\n"
                   "M00001,01/05/2020,35 to 59,Standard,B01,ZZ12AB\n"
                   "M00002,10 Jun 2019,60+ ,Concession,B02,\n",
    "loans.csv": "loan_id,member_id,item_id,branch_id,loan_date,due_date,return_date,fine_pence\n"
                 "L000001,M00001,I0001,B01,2025-01-01,2025-01-22,2025-01-24,40\n"       # 2 days late: 40p
                 "L000001,M00001,I0001,B01,2025-01-01,2025-01-22,2025-01-24,40\n"       # exact duplicate
                 "L000002,M00002,I0002, b02,03/02/2025,10/02/2025,14/02/2025,-400\n"    # 4 days late, wrong sign
                 "L000003,M00999,I0001,B01,05 Mar 2025,26 Mar 2025,,\n"                 # unknown member, still out
                 "L000004,M00002,I0002,B01,2025-03-10,2025-03-17,2025-03-15,\n",        # on time, blank fine, not home branch
}


@pytest.fixture
def project(tmp_path):
    """A throw-away copy of the project settings, pointing to a tiny raw folder."""
    raw = tmp_path / "raw"
    raw.mkdir()
    for name, text in RAW_FILES.items():
        (raw / name).write_text(text, encoding="utf-8")
    cfg = yaml.safe_load((PROJECT_ROOT / "config.yaml").read_text(encoding="utf-8"))
    cfg["paths"] = {"raw_dir": "raw", "database": "warehouse/test.duckdb", "exports_dir": "exports",
                    "log_file": "logs/test.log", "reports_dir": "reports",
                    "sql_dir": str(PROJECT_ROOT / "sql" / "gold")}
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    return tmp_path, config_path


def fingerprint(folder):
    """One code for the content of all exports, to compare two runs."""
    digest = hashlib.sha256()
    for path in sorted(folder.glob("*.csv")):
        digest.update(path.read_bytes())
    return digest.hexdigest()


def query(db_path, sql):
    with duckdb.connect(str(db_path), read_only=True) as con:
        return con.execute(sql).fetchall()


def test_running_twice_gives_identical_gold_tables(project):
    folder, config_path = project
    assert main(["--config", str(config_path)]) == 0
    first = fingerprint(folder / "exports")
    assert main(["--config", str(config_path)]) == 0
    assert fingerprint(folder / "exports") == first
    assert query(folder / "warehouse/test.duckdb", "SELECT COUNT(*) FROM bronze.loans") == [(5,)]


def test_business_numbers_on_the_tiny_export(project):
    folder, config_path = project
    assert main(["--config", str(config_path)]) == 0
    db = folder / "warehouse/test.duckdb"
    totals = query(db, """SELECT SUM(loans), SUM(valid_returns), SUM(late_returns), SUM(fines_gbp)::DOUBLE,
                                 SUM(not_returned), COUNT(*) FROM gold.branch_monthly""")
    # 4 loans; 3 valid returns, 2 late; fines 0.40 + 4.00; 1 still out; 2 branches x 3 months
    assert totals == [(4, 3, 2, pytest.approx(4.40), 1, 6)]
    # 3 items, 4 loans of known items, I0003 never borrowed
    assert query(db, "SELECT COUNT(*), SUM(loans), SUM(is_never_borrowed) FROM gold.item_usage") == [(3, 4, 1)]
    # 2 members, 3 loans by known members (M00999 is unknown), both active, 2 loans at the home branch
    assert query(db, """SELECT COUNT(*), SUM(loans), SUM(is_active), SUM(loans_at_home_branch)
                        FROM gold.member_activity""") == [(2, 3, 2, 2)]


def test_a_file_with_a_new_layout_stops_the_run_and_keeps_gold(project):
    folder, config_path = project
    assert main(["--config", str(config_path)]) == 0
    before = fingerprint(folder / "exports")
    (folder / "raw" / "loans_2026_01.csv").write_text(
        "loan_id,member_id,item_id,branch_id,loan_date,due_date,return_date,fine_charged\n"
        "L000005,M00001,I0001,B01,2026-01-02,2026-01-23,,\n", encoding="utf-8")
    assert main(["--config", str(config_path)]) == 1
    assert fingerprint(folder / "exports") == before
