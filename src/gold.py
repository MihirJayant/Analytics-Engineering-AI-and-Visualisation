"""Gold layer: build the business tables from silver with SQL, check them, export them.

Each gold table is one SELECT in sql/gold/<name>.sql. This is the dbt idea "a model is
a SELECT", but I run it directly in DuckDB, so there is no dbt setup risk. All tables
are built and checked inside one transaction. If any check fails, the old gold tables
stay, so the dashboard never gets numbers that failed a check.
"""
import logging

from src.db import scalar

log = logging.getLogger("pipeline")


def check_gold(con, checks):
    """Match every gold table back to silver, and test the grain of each table."""
    silver_loans = scalar(con, "SELECT COUNT(*) FROM silver.loans")
    silver_members = scalar(con, "SELECT COUNT(*) FROM silver.members")
    silver_items = scalar(con, "SELECT COUNT(*) FROM silver.items")
    silver_fines = scalar(con, "SELECT COALESCE(SUM(fine_gbp), 0) FROM silver.loans")

    # fact_loans
    checks.check("gold", "fact_loans", "one row per loan_id",
                 scalar(con, "SELECT COUNT(*) - COUNT(DISTINCT loan_id) FROM gold.fact_loans"), "fail")
    checks.check("gold", "fact_loans", "rows = silver.loans rows",
                 abs(scalar(con, "SELECT COUNT(*) FROM gold.fact_loans") - silver_loans), "fail")

    # branch_monthly
    checks.check("gold", "branch_monthly", "one row per branch and month", scalar(con, """
        SELECT COUNT(*) FROM (SELECT branch_id, month FROM gold.branch_monthly
                              GROUP BY ALL HAVING COUNT(*) > 1)"""), "fail")
    expected_rows = scalar(con, """
        SELECT (SELECT COUNT(*) FROM silver.branches)
             * (SELECT datediff('month', MIN(loan_date), MAX(loan_date)) + 1 FROM silver.loans)""")
    checks.check("gold", "branch_monthly", "every branch has every month",
                 abs(scalar(con, "SELECT COUNT(*) FROM gold.branch_monthly") - expected_rows), "fail")
    checks.check("gold", "branch_monthly", "SUM(loans) = silver.loans rows",
                 abs(scalar(con, "SELECT SUM(loans) FROM gold.branch_monthly") - silver_loans), "fail")
    checks.check("gold", "branch_monthly", "late_returns <= valid_returns <= loans", scalar(con, """
        SELECT COUNT(*) FROM gold.branch_monthly
        WHERE late_returns > valid_returns OR valid_returns > loans"""), "fail")
    checks.check("gold", "branch_monthly", "no negative counts or fines", scalar(con, """
        SELECT COUNT(*) FROM gold.branch_monthly
        WHERE LEAST(loans, valid_returns, late_returns, not_returned, presumed_lost, loans_fined) < 0
           OR fines_gbp < 0"""), "fail")
    gold_fines = float(scalar(con, "SELECT SUM(fines_gbp) FROM gold.branch_monthly"))
    checks.check("gold", "branch_monthly", "SUM(fines_gbp) = silver fines (to the penny)",
                 int(abs(gold_fines - float(silver_fines)) >= 0.005), "fail")

    # outstanding_items
    checks.check("gold", "outstanding_items", "rows = silver loans with no return date",
                 abs(scalar(con, "SELECT COUNT(*) FROM gold.outstanding_items")
                     - scalar(con, "SELECT COUNT(*) FROM silver.loans WHERE return_date IS NULL")), "fail")

    # item_usage
    checks.check("gold", "item_usage", "one row per item_id",
                 scalar(con, "SELECT COUNT(*) - COUNT(DISTINCT item_id) FROM gold.item_usage"), "fail")
    checks.check("gold", "item_usage", "rows = silver.items rows",
                 abs(scalar(con, "SELECT COUNT(*) FROM gold.item_usage") - silver_items), "fail")
    checks.check("gold", "item_usage", "SUM(loans) = silver loans of known items",
                 abs(scalar(con, "SELECT SUM(loans) FROM gold.item_usage")
                     - scalar(con, "SELECT COUNT(*) FROM silver.loans WHERE item_known")), "fail")

    # member_activity
    checks.check("gold", "member_activity", "one row per member_id",
                 scalar(con, "SELECT COUNT(*) - COUNT(DISTINCT member_id) FROM gold.member_activity"), "fail")
    checks.check("gold", "member_activity", "rows = silver.members rows",
                 abs(scalar(con, "SELECT COUNT(*) FROM gold.member_activity") - silver_members), "fail")
    checks.check("gold", "member_activity", "SUM(loans) = silver loans of known members",
                 abs(scalar(con, "SELECT SUM(loans) FROM gold.member_activity")
                     - scalar(con, "SELECT COUNT(*) FROM silver.loans WHERE member_known")), "fail")
    # two gold tables, built in different ways, must agree
    checks.check("gold", "member_activity", "home branch loans = fact_loans at_member_home_branch",
                 abs(scalar(con, "SELECT SUM(loans_at_home_branch) FROM gold.member_activity")
                     - scalar(con, "SELECT SUM(at_member_home_branch) FROM gold.fact_loans")), "fail")


def run(con, cfg, checks):
    """Build every gold table from its SQL file, then check them. Keep them only if all pass."""
    sql_dir = cfg["paths"]["sql_dir"]
    con.execute("BEGIN TRANSACTION")
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS gold")
        for model in cfg["gold_models"]:
            sql = (sql_dir / f"{model}.sql").read_text(encoding="utf-8").strip().rstrip(";")
            con.execute(f"CREATE OR REPLACE TABLE gold.{model} AS\n{sql}")
            log.info(f"[gold] gold.{model}: {scalar(con, f'SELECT COUNT(*) FROM gold.{model}')} rows")
        check_gold(con, checks)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise


def export(con, cfg):
    """Write each gold table to exports/gold_<name>.csv for Tableau (the old file is replaced)."""
    out_dir = cfg["paths"]["exports_dir"]
    out_dir.mkdir(parents=True, exist_ok=True)
    for model in cfg["gold_models"]:
        path = out_dir / f"gold_{model}.csv"
        con.execute(f"COPY gold.{model} TO '{path.as_posix()}' (HEADER, DELIMITER ',')")
        log.info(f"[export] {path.name}")
