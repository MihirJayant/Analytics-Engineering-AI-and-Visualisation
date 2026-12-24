"""Library rules for loans: item and member details, loan status, item timeline and the fine check.

I worked out these rules from the data itself (see docs/decisions.md). The numbers
(loan periods, fine rates, cap, lost threshold) come from config.yaml, not from here.
Every function gives back a NEW DataFrame and says what it Needs and what it Adds.
"""
import numpy as np
import pandas as pd


def add_item_details(loans, items):
    """Put item_type and category on each loan, so the loan rules can use them.

    Needs: loans.item_id, and items with one row per item_id.
    Adds:  item_type, category (missing if the item is unknown), item_known.
    validate="many_to_one" stops the run if items ever has a repeated item_id,
    because then the join would multiply the loans.
    """
    out = loans.merge(items[["item_id", "item_type", "category"]], on="item_id",
                      how="left", validate="many_to_one")
    out["item_known"] = out["item_id"].isin(items["item_id"])
    return out


def add_member_details(loans, members):
    """Flag loans by members who are not in the member table, and loans dated before
    the member's join date.

    Needs: loans.member_id, loans.loan_date, members.member_id, members.join_date.
    Adds:  member_known, loan_before_join (False when the member is unknown).
    """
    out = loans.merge(members[["member_id", "join_date"]], on="member_id",
                      how="left", validate="many_to_one")
    out["member_known"] = out["member_id"].isin(members["member_id"])
    out["loan_before_join"] = (out["loan_date"] < out["join_date"]).fillna(False).astype(bool)
    return out.drop(columns=["join_date"])


def resolve_as_of(loans, setting):
    """The date on which I measure the loan status.

    'auto' takes the latest loan or return date in the data, because the export does
    not say when it was taken. Any other value is read as a date.
    """
    if str(setting).lower() == "auto":
        return pd.concat([loans["loan_date"], loans["return_date"]]).max()
    return pd.Timestamp(setting)


def add_loan_status(loans, as_of, lost_after_days):
    """Label what happened to each loan by the as-of date.

    Returned late / Returned on time: return date is on or after the loan date.
    Return date invalid: return date is before the loan date (kept out of lateness figures).
    On loan (not yet due) / Overdue / Presumed lost: no return date, by days past due.
    Needs: loan_date, due_date, return_date.
    Adds:  return_date_valid, loan_status, days_late, days_overdue, as_of_date.
    """
    out = loans.copy()
    returned = out["return_date"].notna()
    valid = returned & (out["return_date"] >= out["loan_date"])
    late = valid & (out["return_date"] > out["due_date"])
    days_past_due = (as_of - out["due_date"]).dt.days

    out["return_date_valid"] = valid
    out["loan_status"] = np.select(
        [out["due_date"].isna(), late, valid, returned,
         days_past_due <= 0, days_past_due <= lost_after_days],
        ["Unknown", "Returned late", "Returned on time", "Return date invalid",
         "On loan (not yet due)", "Overdue"],
        default="Presumed lost").astype(object)
    out["days_late"] = (out["return_date"] - out["due_date"]).dt.days.clip(lower=0).where(valid).astype("Int64")
    out["days_overdue"] = days_past_due.clip(lower=0).where(~returned).astype("Int64")
    out["as_of_date"] = as_of
    return out


def add_item_timeline_flags(loans):
    """Check each item's loans in date order. One physical item cannot be out two times at once.

    An item is out from its loan date until its return date. If there is no return date,
    it is out until the as-of date. A return date before the loan date is not trusted,
    so that loan does not keep the item out.
    Needs: item_id, loan_id, loan_date, return_date, return_date_valid, as_of_date.
    Adds:  item_already_out      the loan starts while the same item is still out on an earlier loan
           item_lent_again_later no return date, but the same item was lent again on a later date
                                 (so maybe the return was not recorded)
    """
    out = loans.copy()
    back = out["return_date"].where(out["return_date_valid"], out["loan_date"])
    back = back.mask(out["return_date"].isna(), out["as_of_date"])
    ordered = out.assign(_back=back).sort_values(["item_id", "loan_date", "loan_id"], kind="stable")
    out_until = ordered.groupby("item_id")["_back"].cummax()            # latest "back" date so far
    earlier_out_until = out_until.groupby(ordered["item_id"]).shift(1)  # from the earlier loans only
    already_out = ordered["loan_date"] < earlier_out_until
    out["item_already_out"] = already_out.reindex(out.index).fillna(False).astype(bool)

    last_loan_date = out.groupby("item_id")["loan_date"].transform("max")
    out["item_lent_again_later"] = (out["return_date"].isna() & (out["loan_date"] < last_loan_date)).astype(bool)
    return out


def expected_fine_pence(loans, policy):
    """The fine as per the library's rule for each returned loan, in pence.

    Rule (I found it from the data, see docs/decisions.md): days late x daily rate for
    the item type, with a cap, and zero for fine-free categories. It is missing where
    I cannot apply the rule (unknown item, or no valid return date).
    Needs: item_type, category, due_date, return_date, return_date_valid, item_known.
    """
    rate = loans["item_type"].map(policy["fine_per_day_pence"]).astype("float64")
    days_late = (loans["return_date"] - loans["due_date"]).dt.days.clip(lower=0)
    fine = (days_late * rate).clip(upper=policy["fine_cap_pence"])
    fine = fine.mask(loans["category"].isin(policy["fine_free_categories"]), 0.0)
    can_check = loans["return_date_valid"] & loans["item_known"]
    return fine.where(can_check)


def check_and_fix_fines(loans, policy):
    """Compare each recorded fine with the rule. Fix only errors where the cause is sure.

    I change a fine only when the recorded value is an exact, known mistake of the
    expected value (100 times too big, or the wrong sign). Every row gets a label in
    fine_fix that says what happened. The recorded value is kept for audit.
    Needs: fine_recorded_gbp, plus the columns that expected_fine_pence needs.
    Adds:  fine_expected_gbp, fine_gbp, fine_fix.
    """
    out = loans.copy()
    cap = policy["fine_cap_pence"]
    recorded = (out["fine_recorded_gbp"] * 100).round()
    expected = expected_fine_pence(out, policy)
    returned = out["return_date"].notna()
    checkable = expected.notna()
    in_range = recorded.between(0, cap)
    missing = pd.Series(np.nan, index=out.index)

    rules = [  # (rows it applies to, label, fine in pence) - the first matching rule wins
        (~returned & recorded.isna(),                   "not returned",             missing),
        (~checkable & in_range,                         "kept: rule not checkable", recorded),
        (~checkable & recorded.isna(),                  "blank: rule not checkable", missing),
        (recorded == expected,                          "matches rule",             recorded),
        (recorded.isna() & (expected == 0),             "blank means no fine",      expected),
        ((expected > 0) & (recorded == expected * 100), "fixed: 100 times too big", recorded / 100),
        ((expected > 0) & (recorded == -expected),      "fixed: wrong sign",        -recorded),
        (in_range,                                      "kept: does not match rule", recorded),
    ]
    fine = pd.Series(np.nan, index=out.index)
    fix = pd.Series("excluded: impossible value", index=out.index, dtype=object)
    todo = pd.Series(True, index=out.index)
    for applies, label, value in rules:
        hit = applies.fillna(False).astype(bool) & todo
        fix[hit] = label
        fine[hit] = value[hit]
        todo &= ~hit

    out["fine_expected_gbp"] = (expected / 100).round(2)
    out["fine_gbp"] = (fine / 100).round(2)
    out["fine_fix"] = fix
    return out
