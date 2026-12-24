"""Data checks at every layer: I record each one and act on it.

Each check counts the rows that break one rule. Its action I decide before only:
  fail  stop the pipeline. Nothing after it is built, and the last good tables stay as they are
  warn  keep the rows (they are flagged in the table) and report the count
This is the run_check idea from the module's 3.01 testing workshop, extended here
to keep every result, so I can audit any run later.
"""
import logging
from dataclasses import asdict, dataclass

import pandas as pd

log = logging.getLogger("pipeline")


class CheckFailed(Exception):
    """Raised when a check with action 'fail' finds problem rows."""


@dataclass
class CheckResult:
    run_id: str
    layer: str
    table_name: str
    check_name: str
    rows_flagged: int
    action: str
    outcome: str


class CheckLog:
    """Keeps the result of every check in one run."""

    def __init__(self, run_id):
        self.run_id = run_id
        self.results = []

    def check(self, layer, table, name, rows_flagged, action):
        """Record one check. `rows_flagged` can be a count or a DataFrame of bad rows.

        Outcome is "pass" when nothing is flagged. Otherwise it is "WARN" or "FAIL" as per the action.
        A FAIL is recorded first, then it raises CheckFailed.
        """
        if action not in ("fail", "warn"):
            raise ValueError(f"action must be 'fail' or 'warn', not {repr(action)}")
        n = len(rows_flagged) if isinstance(rows_flagged, pd.DataFrame) else int(rows_flagged)
        outcome = "pass" if n == 0 else action.upper()
        self.results.append(CheckResult(self.run_id, layer, table, name, n, action, outcome))
        message = f"[{layer}] {table}: {name} -> {n} rows ({outcome})"
        (log.info if n == 0 else log.warning)(message)
        if outcome == "FAIL":
            raise CheckFailed(message)

    def to_frame(self):
        return pd.DataFrame([asdict(r) for r in self.results])


def save_results(con, check_log, reports_dir, status, versions=""):
    """Add this run's results to audit.check_results and write reports/latest_run.md."""
    df = check_log.to_frame()
    con.execute("CREATE SCHEMA IF NOT EXISTS audit")
    con.execute("""CREATE TABLE IF NOT EXISTS audit.check_results (
        run_id VARCHAR, layer VARCHAR, table_name VARCHAR, check_name VARCHAR,
        rows_flagged INTEGER, action VARCHAR, outcome VARCHAR)""")
    if not df.empty:
        con.register("results_df", df)
        con.execute("INSERT INTO audit.check_results SELECT * FROM results_df")
        con.unregister("results_df")

    reports_dir.mkdir(parents=True, exist_ok=True)
    lines = [f"# Latest pipeline run: {check_log.run_id}", "", f"Status: **{status}**", "",
             f"Libraries: {versions}", "",
             "| Layer | Table | Check | Rows flagged | Action | Outcome |",
             "| --- | --- | --- | --- | --- | --- |"]
    for r in check_log.results:
        lines.append(f"| {r.layer} | {r.table_name} | {r.check_name} | {r.rows_flagged} | {r.action} | {r.outcome} |")
    (reports_dir / "latest_run.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
