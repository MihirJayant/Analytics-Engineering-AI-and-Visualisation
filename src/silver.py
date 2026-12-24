"""Silver layer: clean, standardise and de-duplicate the bronze tables, then check them.

The steps come from src/cleaning.py (any table) and src/loan_rules.py (library rules).
This file puts them together for each table, runs the checks and saves silver.
Problem rows are flagged and counted. I never drop them silently.
"""
import logging

import numpy as np
import pandas as pd

from src.cleaning import (count_unparsed_dates, latest_version_per_key, map_labels, money_to_gbp,
                          parse_mixed_dates, postcode_district, standardise_code, standardise_postcode)
from src.db import scalar
from src.loan_rules import (add_item_details, add_item_timeline_flags, add_loan_status,
                            add_member_details, check_and_fix_fines, resolve_as_of)

log = logging.getLogger("pipeline")


# =====================================================================
# One cleaning function for each table
# =====================================================================

def clean_branches(df, cfg):
    """Branches: tidy names, standard area labels, opening year as a number."""
    out = df.copy()
    out["branch_name"] = out["branch_name"].astype("string").str.strip().astype(object)
    out["area"] = map_labels(out["area"], cfg["labels"]["area"])
    out["opened_year"] = pd.to_numeric(out["opened_year"], errors="coerce").astype("Int64")
    return out.drop_duplicates().sort_values("branch_id").reset_index(drop=True)


def clean_items(df, cfg):
    """Items: standard type and category labels, replacement cost as a number of pounds."""
    money = cfg["money"]["items_cost"]
    out = df.copy()
    out["title"] = out["title"].astype("string").str.strip().astype(object)
    out["item_type"] = map_labels(out["item_type"], cfg["labels"]["item_type"])
    out["category"] = map_labels(out["category"], cfg["labels"]["category"])
    out["replacement_cost_gbp"] = money_to_gbp(out[money["column"]], money["unit"]).round(2)
    out = out.drop(columns=[money["column"]])
    return out.drop_duplicates().sort_values("item_id").reset_index(drop=True)


def clean_members(df, cfg):
    """Members: dates, standard labels and postcodes. Then merge rows that are the
    same member written in a different format. Only the postcode district is kept."""
    out = df.copy()
    out["join_date"] = parse_mixed_dates(out["join_date"], cfg["date_formats"])
    out["age_band"] = map_labels(out["age_band"], cfg["labels"]["age_band"])
    order = {band: i for i, band in enumerate(cfg["labels"]["age_band"]["standard"], start=1)}
    out["age_band_order"] = out["age_band"].map(order).fillna(9).astype(int)  # youngest first, for charts
    out["membership_type"] = map_labels(out["membership_type"], cfg["labels"]["membership_type"])
    out["postcode"] = standardise_postcode(out["postcode"])
    out = out.drop_duplicates()   # format-only duplicates are exact copies now
    out["postcode_district"] = postcode_district(out["postcode"])
    out = out.drop(columns=["postcode"])
    return out.sort_values("member_id").reset_index(drop=True)


def clean_loans(df, items, members, cfg):
    """Loans: dates, fines in pounds, item and member flags, status, item timeline and fine checks."""
    money = cfg["money"]["loans_fine"]
    policy = cfg["policy"]
    out = df.copy()
    for col in ["loan_date", "due_date", "return_date"]:
        out[col] = parse_mixed_dates(out[col], cfg["date_formats"])
    out["fine_recorded_gbp"] = money_to_gbp(out[money["column"]], money["unit"])
    out = out.drop(columns=[money["column"]])
    out = add_item_details(out, items)
    out = add_member_details(out, members)
    out["loan_period_days"] = (out["due_date"] - out["loan_date"]).dt.days.astype("Int64")
    as_of = resolve_as_of(out, policy["as_of_date"])
    out = add_loan_status(out, as_of, policy["presumed_lost_after_days_overdue"])
    out = add_item_timeline_flags(out)
    out = check_and_fix_fines(out, policy)
    return out.sort_values("loan_id").reset_index(drop=True)


def split_quarantine(loans, branches):
    """Keep aside loans I cannot place: no loan_id, or a branch that is not in branches."""
    bad = loans["loan_id"].isna() | ~loans["branch_id"].isin(branches["branch_id"])
    quarantined = loans[bad].copy()
    quarantined["quarantine_reason"] = np.where(quarantined["loan_id"].isna(),
                                                "missing loan_id", "unknown branch_id")
    return loans[~bad].reset_index(drop=True), quarantined.reset_index(drop=True)


# =====================================================================
# Build, check and save the silver tables
# =====================================================================

def read_bronze(con, name, cfg):
    """Read a bronze table, clean its ID columns and keep the latest version of each key."""
    df = con.execute(f"SELECT * FROM bronze.{name}").df()
    for col in [c for c in df.columns if c.endswith("_id")]:
        df[col] = standardise_code(df[col])
    return latest_version_per_key(df, cfg["sources"][name]["key"])


def run(con, cfg, checks):
    """Build every silver table, check it, and save all of them together (or none)."""
    unknown = "Unknown"
    policy = cfg["policy"]

    # ---- branches
    b_raw = read_bronze(con, "branches", cfg)
    branches = clean_branches(b_raw, cfg)
    checks.check("silver", "branches", "branch_id is unique and not missing",
                 int(branches["branch_id"].isna().sum() + branches["branch_id"].duplicated().sum()), "fail")
    checks.check("silver", "branches", "area is a standard label", int((branches["area"] == unknown).sum()), "warn")

    # ---- items
    i_raw = read_bronze(con, "items", cfg)
    items = clean_items(i_raw, cfg)
    cost_raw = i_raw.set_index("item_id")[cfg["money"]["items_cost"]["column"]]
    checks.check("silver", "items", "item_id is unique and not missing",
                 int(items["item_id"].isna().sum() + items["item_id"].duplicated().sum()), "fail")
    for col in ["item_type", "category"]:
        checks.check("silver", "items", f"{col} is a standard label", int((items[col] == unknown).sum()), "warn")
    checks.check("silver", "items", "replacement cost text that is not a number",
                 int(((cost_raw.astype("string").str.strip() != "") &
                      items.set_index("item_id")["replacement_cost_gbp"].isna()).sum()), "warn")
    checks.check("silver", "items", "replacement cost missing", int(items["replacement_cost_gbp"].isna().sum()), "warn")
    checks.check("silver", "items", "home_branch_id exists in branches",
                 int((~items["home_branch_id"].isin(branches["branch_id"])).sum()), "warn")

    # ---- members
    m_raw = read_bronze(con, "members", cfg)
    members = clean_members(m_raw, cfg)
    checks.check("silver", "members", "older versions or exact duplicate rows removed",
                 scalar(con, "SELECT COUNT(*) FROM bronze.members") - len(m_raw), "warn")
    checks.check("silver", "members", "same member in a different format (merged)", len(m_raw) - len(members), "warn")
    checks.check("silver", "members", "member_id is unique and not missing",
                 int(members["member_id"].isna().sum() + members["member_id"].duplicated().sum()), "fail")
    checks.check("silver", "members", "join_date text that could not be read",
                 count_unparsed_dates(m_raw["join_date"], parse_mixed_dates(m_raw["join_date"], cfg["date_formats"])), "fail")
    for col in ["age_band", "membership_type"]:
        checks.check("silver", "members", f"{col} is a standard label", int((members[col] == unknown).sum()), "warn")
    is_junior_age = members["age_band"].isin(policy["junior_age_bands"])
    checks.check("silver", "members", "Junior membership matches a junior age band",
                 int((is_junior_age != (members["membership_type"] == "Junior")).sum()), "warn")
    checks.check("silver", "members", "postcode missing or impossible", int(members["postcode_district"].isna().sum()), "warn")
    checks.check("silver", "members", "home_branch_id exists in branches",
                 int((~members["home_branch_id"].isin(branches["branch_id"])).sum()), "warn")

    # ---- loans
    l_raw = read_bronze(con, "loans", cfg)
    checks.check("silver", "loans", "older versions or exact duplicate rows removed",
                 scalar(con, "SELECT COUNT(*) FROM bronze.loans") - len(l_raw), "warn")
    checks.check("silver", "loans", "loan_id is unique after removing duplicates",
                 int(l_raw["loan_id"].duplicated().sum()), "fail")
    for col in ["loan_date", "due_date", "return_date"]:
        checks.check("silver", "loans", f"{col} text that could not be read",
                     count_unparsed_dates(l_raw[col], parse_mixed_dates(l_raw[col], cfg["date_formats"])), "fail")
    loans = clean_loans(l_raw, items, members, cfg)
    loans, quarantine = split_quarantine(loans, branches)
    checks.check("silver", "loans", "loans quarantined (no loan_id or unknown branch)", len(quarantine), "warn")
    expected_period = loans["item_type"].map(policy["loan_period_days"])
    checks.check("silver", "loans", "due date - loan date = loan period for the item type",
                 int((loans["item_known"] & (loans["loan_period_days"] != expected_period)).sum()), "fail")
    checks.check("silver", "loans", "member_id exists in members", int((~loans["member_known"]).sum()), "warn")
    checks.check("silver", "loans", "item_id exists in items", int((~loans["item_known"]).sum()), "warn")
    checks.check("silver", "loans", "return date before loan date",
                 int((loans["loan_status"] == "Return date invalid").sum()), "warn")
    checks.check("silver", "loans", "loan dated before the member joined", int(loans["loan_before_join"].sum()), "warn")
    checks.check("silver", "loans", "loan starts while the same item is still out",
                 int(loans["item_already_out"].sum()), "warn")
    checks.check("silver", "loans", "no return date, but the same item was lent again later",
                 int(loans["item_lent_again_later"].sum()), "warn")
    for label in ["blank means no fine", "fixed: 100 times too big", "fixed: wrong sign",
                  "kept: rule not checkable", "blank: rule not checkable",
                  "kept: does not match rule", "excluded: impossible value"]:
        checks.check("silver", "loans", f"fine_fix = {label}", int((loans["fine_fix"] == label).sum()), "warn")
    checks.check("silver", "loans", "fine_gbp between 0 and the cap",
                 int((~loans["fine_gbp"].dropna().between(0, policy["fine_cap_pence"] / 100)).sum()), "fail")
    checks.check("silver", "loans", "silver + quarantine = distinct bronze loans",
                 abs(len(loans) + len(quarantine) - len(l_raw)), "fail")

    # ---- save all silver tables in one transaction (all or nothing)
    con.execute("BEGIN TRANSACTION")
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS silver")
        for name, frame in [("branches", branches), ("items", items), ("members", members),
                            ("loans", loans), ("loans_quarantine", quarantine)]:
            con.register("frame", frame)
            con.execute(f"CREATE OR REPLACE TABLE silver.{name} AS SELECT * FROM frame")
            con.unregister("frame")
            log.info(f"[silver] silver.{name}: {len(frame)} rows")
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
