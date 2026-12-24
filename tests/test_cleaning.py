"""Unit tests for my cleaning steps. Small hand-made inputs, where the right answer is easy to work out by hand.

Run from the project folder:  python -m pytest -q
"""
import pandas as pd
import pytest

from src.cleaning import (latest_version_per_key, map_labels, money_to_gbp, parse_mixed_dates,
                          postcode_district, standardise_code, standardise_postcode)

FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d %b %Y"]
CATEGORY = {"standard": ["Fiction", "Non-fiction", "Children"],
            "synonyms": {"nonfiction": "Non-fiction", "childrens": "Children", "children's": "Children"}}


# ---------------- codes ----------------
def test_codes_are_trimmed_and_upper_cased():
    out = standardise_code(pd.Series([" b02", "B01", "b03 ", ""]))
    assert out.iloc[:3].tolist() == ["B02", "B01", "B03"]
    assert pd.isna(out.iloc[3]), "a blank code must become missing, not ''"


# ---------------- dates ----------------
def test_iso_date():
    assert parse_mixed_dates(pd.Series(["2025-03-08"]), FORMATS).iloc[0] == pd.Timestamp("2025-03-08")


def test_slash_dates_are_read_day_first():
    """08/03/2025 is 8 March, not 3 August (my decision, and the loan-period check also confirms it)."""
    assert parse_mixed_dates(pd.Series(["08/03/2025"]), FORMATS).iloc[0] == pd.Timestamp("2025-03-08")


def test_text_month_date():
    assert parse_mixed_dates(pd.Series(["08 Mar 2025"]), FORMATS).iloc[0] == pd.Timestamp("2025-03-08")


def test_blank_and_unknown_formats_are_never_guessed():
    out = parse_mixed_dates(pd.Series(["", "2025.03.08", "13/13/2025"]), FORMATS)
    assert out.isna().all()


# ---------------- labels ----------------
def test_labels_ignore_case_and_spaces():
    out = map_labels(pd.Series(["FICTION", "fiction ", "Non-Fiction", "nonfiction", "Children's"]), CATEGORY)
    assert out.tolist() == ["Fiction", "Fiction", "Non-fiction", "Non-fiction", "Children"]


def test_unlisted_label_becomes_unknown():
    assert map_labels(pd.Series(["Sci-fi"]), CATEGORY).tolist() == ["Unknown"]


# ---------------- money ----------------
def test_pence_become_pounds():
    out = money_to_gbp(pd.Series(["0", "40", "4000", ""]), "pence")
    assert out.iloc[:3].tolist() == [0.0, 0.4, 40.0]
    assert pd.isna(out.iloc[3])


def test_pound_sign_is_removed():
    assert money_to_gbp(pd.Series(["£12.50", "7.99"]), "pounds").tolist() == [12.5, 7.99]


def test_unknown_money_unit_is_rejected():
    with pytest.raises(ValueError):
        money_to_gbp(pd.Series(["1"]), "dollars")


# ---------------- postcodes ----------------
def test_postcodes_are_written_one_way():
    out = standardise_postcode(pd.Series(["zz43js", "ZZ4 3JS", "zz4  3js", "", "NOT A CODE"]))
    assert out.iloc[:3].tolist() == ["ZZ4 3JS"] * 3
    assert out.iloc[3:].isna().all()


def test_district_is_the_first_half_of_the_postcode():
    assert postcode_district(pd.Series(["ZZ4 3JS"])).tolist() == ["ZZ4"]


# ---------------- duplicates and versions ----------------
def bronze_rows(rows):
    cols = ["loan_id", "return_date", "_source_file", "_file_sha256", "_row_number", "_run_id", "_loaded_at"]
    return pd.DataFrame(rows, columns=cols)


def test_exact_duplicate_rows_are_removed():
    t = pd.Timestamp("2026-01-01")
    df = bronze_rows([["L1", "", "a.csv", "x", 1, "r1", t], ["L1", "", "a.csv", "x", 2, "r1", t]])
    assert len(latest_version_per_key(df, "loan_id")) == 1


def test_newer_load_wins():
    df = bronze_rows([["L1", "", "jan.csv", "x", 1, "r1", pd.Timestamp("2026-01-01")],
                      ["L1", "2026-01-20", "feb.csv", "y", 1, "r2", pd.Timestamp("2026-02-01")]])
    out = latest_version_per_key(df, "loan_id")
    assert out["return_date"].tolist() == ["2026-01-20"]
    assert "_loaded_at" not in out.columns
