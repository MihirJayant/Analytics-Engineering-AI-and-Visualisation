"""Unit tests for my loan rules: status labels, the lost threshold, the item timeline and the fine check.

Run from the project folder:  python -m pytest -q
"""
import numpy as np
import pandas as pd

from src.loan_rules import add_item_timeline_flags, add_loan_status, check_and_fix_fines

POLICY = {"fine_per_day_pence": {"Book": 20, "Audiobook": 20, "DVD": 100},
          "fine_cap_pence": 1000, "fine_free_categories": ["Children"]}


# ---------------- loan status ----------------
def dated(rows):
    df = pd.DataFrame(rows, columns=["loan_date", "due_date", "return_date"])
    return df.apply(pd.to_datetime)


def test_loan_status_labels():
    df = dated([["2025-01-01", "2025-01-22", "2025-01-10"],   # came back before the due date
                ["2025-01-01", "2025-01-22", "2025-01-25"],   # 3 days late
                ["2025-01-10", "2025-01-31", "2025-01-05"],   # 'returned' before it was lent
                ["2025-12-20", "2026-01-10", None],           # 13 days past due on 23 Jan
                ["2025-01-01", "2025-01-22", None],           # one year past due
                ["2026-01-20", "2026-02-10", None]])          # not due yet
    out = add_loan_status(df, pd.Timestamp("2026-01-23"), 60)
    assert out["loan_status"].tolist() == ["Returned on time", "Returned late", "Return date invalid",
                                           "Overdue", "Presumed lost", "On loan (not yet due)"]
    assert out["days_late"].iloc[1] == 3
    assert out["days_overdue"].iloc[3] == 13


def test_presumed_lost_starts_after_the_threshold():
    """60 days past due is still Overdue. 61 days is Presumed lost."""
    df = dated([["2025-10-01", "2025-11-01", None], ["2025-10-01", "2025-10-31", None]])
    out = add_loan_status(df, pd.Timestamp("2025-12-31"), 60)
    assert out["loan_status"].tolist() == ["Overdue", "Presumed lost"]


# ---------------- item timeline ----------------
def test_an_item_cannot_be_out_two_times_at_once():
    df = dated([["2025-01-01", "2025-01-22", "2025-01-10"],   # A: out 1 to 10 Jan
                ["2025-01-05", "2025-01-26", "2025-01-20"],   # A: lent on 5 Jan, but A is still out
                ["2025-01-20", "2025-02-10", "2025-01-25"],   # A: lent the same day it came back, fine
                ["2025-03-01", "2025-03-22", None],           # B: no return date
                ["2025-06-01", "2025-06-22", "2025-06-10"]])  # B: lent again, so that return was maybe missed
    df["item_id"] = ["A", "A", "A", "B", "B"]
    df["loan_id"] = ["L1", "L2", "L3", "L4", "L5"]
    out = add_item_timeline_flags(add_loan_status(df, pd.Timestamp("2025-12-31"), 60))
    assert out["item_already_out"].tolist() == [False, True, False, False, True]
    assert out["item_lent_again_later"].tolist() == [False, False, False, True, False]


# ---------------- fines ----------------
def fines_rows(rows):
    """rows: (item_type, category, due_date, return_date, fine_recorded_gbp)"""
    df = pd.DataFrame(rows, columns=["item_type", "category", "due_date", "return_date", "fine_recorded_gbp"])
    df["due_date"] = pd.to_datetime(df["due_date"])
    df["return_date"] = pd.to_datetime(df["return_date"])
    df["return_date_valid"] = df["return_date"].notna()
    df["item_known"] = df["item_type"].notna()
    return df


def test_fines_follow_the_rule_and_only_certain_errors_are_fixed():
    df = fines_rows([
        ("Book", "Fiction",  "2025-01-22", "2025-01-24", 0.40),    # 2 days x 20p: matches
        ("Book", "Fiction",  "2025-01-22", "2025-01-24", 40.00),   # 100 times too big
        ("DVD",  "Film",     "2025-01-08", "2025-01-12", -4.00),   # 4 days x £1, wrong sign
        ("Book", "Fiction",  "2025-01-22", "2025-01-20", np.nan),  # on time, left blank
        ("Book", "Children", "2025-01-22", "2025-02-01", 0.00),    # Children items have no fine
        ("DVD",  "Film",     "2025-01-08", "2025-02-08", 10.00),   # 31 days, but the cap is £10
        ("Book", "Fiction",  "2025-01-22", "2025-01-24", 3.00),    # wrong, and no known reason
        ("Book", "Fiction",  "2025-01-22", None, np.nan),          # not returned yet
    ])
    out = check_and_fix_fines(df, POLICY)
    assert out["fine_gbp"].iloc[:7].tolist() == [0.40, 0.40, 4.00, 0.0, 0.0, 10.0, 3.00]
    assert pd.isna(out["fine_gbp"].iloc[7])
    assert out["fine_fix"].tolist() == [
        "matches rule", "fixed: 100 times too big", "fixed: wrong sign", "blank means no fine",
        "matches rule", "matches rule", "kept: does not match rule", "not returned"]


def test_steps_do_not_change_the_table_they_are_given():
    df = fines_rows([("Book", "Fiction", "2025-01-22", "2025-01-24", 40.0)])
    before = df.copy()
    check_and_fix_fines(df, POLICY)
    pd.testing.assert_frame_equal(df, before)
