"""Cleaning steps that any table can use: codes, duplicates, dates, labels, money, postcodes.

My rules here (same Needs / Adds style as the module's 4.01 and 5.01 utilities):
- every step is a small function. It takes a column or a DataFrame and gives back a NEW one
  (the input is never changed). Its docstring says what it Needs and what it Adds.
- nothing here knows about the library. Labels and formats come in from config.yaml.
- a value I cannot read becomes missing. I never guess it, and a check counts it later.
"""
import pandas as pd

LOAD_COLUMNS = ["_source_file", "_file_sha256", "_row_number", "_run_id", "_loaded_at"]
POSTCODE_PATTERN = r"^[A-Z]{1,2}[0-9][A-Z0-9]?[0-9][A-Z]{2}$"   # UK shape, written without the space


def standardise_code(series):
    """Trim spaces and make an ID or code upper case (' b02' -> 'B02'). Blank becomes missing.

    Needs: a text column.  Adds: nothing (same column, cleaned).
    """
    text = series.astype("string").str.strip().str.upper()
    return text.mask(text == "")


def latest_version_per_key(df, key):
    """Keep the latest load of each record, then drop rows that are exact copies.

    Why: a re-sent or updated export should not be counted two times. The newest load wins
    (same idea as keep_latest_status_per_transaction in 4.01).
    Needs: key, _loaded_at, _source_file, _row_number.  Adds: nothing (fewer rows).
    The load columns are dropped here. They stay in bronze for audit.
    """
    data_cols = [c for c in df.columns if c not in LOAD_COLUMNS]
    ordered = df.sort_values(["_loaded_at", "_source_file", "_row_number"], kind="stable")
    newest = ordered.groupby(key)["_loaded_at"].transform("max")
    latest = ordered[ordered["_loaded_at"] == newest]
    return latest[data_cols].drop_duplicates().reset_index(drop=True)


def parse_mixed_dates(series, formats):
    """Read dates written in many formats. I try each known format one by one.

    Slash dates are day first (my decision: 08/03/2025 is 8 March 2025).
    If a value matches no format, it becomes missing. I never guess it. A check counts them.
    Needs: a text column of dates.  Adds: nothing (same column, as dates).
    """
    text = series.astype("string").str.strip()
    result = None
    for fmt in formats:
        parsed = pd.to_datetime(text, format=fmt, errors="coerce")
        result = parsed if result is None else result.fillna(parsed)
    return result.astype("datetime64[ns]")


def count_unparsed_dates(raw, parsed):
    """How many values had some text but could not be read as a date."""
    has_text = raw.astype("string").str.strip().fillna("") != ""
    return int((has_text & parsed.isna()).sum())


def map_labels(series, label_cfg, unknown="Unknown"):
    """Change messy spellings into the standard labels from config.

    Matching ignores case and extra spaces: 'FICTION', 'fiction ' and 'Fiction' all match.
    A spelling that is not listed becomes `unknown`. So if a new label comes next month,
    a check reports it. It will not quietly become a new category.
    Needs: a text column and its config entry.  Adds: nothing (same column, standard labels).
    """
    def norm(value):
        return " ".join(str(value).strip().lower().split())

    lookup = {norm(v): v for v in label_cfg["standard"]}
    lookup.update({norm(k): v for k, v in (label_cfg.get("synonyms") or {}).items()})
    text = series.astype("string").str.strip().str.lower().str.replace(r"\s+", " ", regex=True)
    return text.map(lookup).fillna(unknown).astype(object)


def money_to_gbp(series, unit):
    """Change money text into pounds. It removes '£' and ','. Blank becomes missing.

    unit='pence' divides by 100 (my loans file keeps fine_pence in whole pence).
    If the text is still not a number, it becomes missing, and a check counts it.
    Needs: a text column.  Adds: nothing (numbers in pounds).
    """
    if unit not in ("pounds", "pence"):
        raise ValueError(f"unit must be 'pounds' or 'pence', not {repr(unit)}")
    text = (series.astype("string").str.strip()
            .str.replace("£", "", regex=False).str.replace(",", "", regex=False))
    value = pd.to_numeric(text.mask(text == ""), errors="coerce").astype("float64")
    return value / 100 if unit == "pence" else value


def standardise_postcode(series):
    """Write every postcode one way: upper case, one space before the last three
    characters ('zz43js' -> 'ZZ4 3JS'). Blank or impossible postcodes become missing.

    Needs: a text column of postcodes.  Adds: nothing (same column, cleaned).
    """
    compact = series.astype("string").str.upper().str.replace(r"\s+", "", regex=True)
    valid = compact.str.match(POSTCODE_PATTERN).fillna(False).astype(bool)
    spaced = compact.str[:-3] + " " + compact.str[-3:]
    return spaced.where(valid).astype(object)


def postcode_district(series):
    """Keep only the district (outward code) of a clean postcode: 'ZZ4 3JS' -> 'ZZ4'.

    Why: no business question needs the full postcode. So silver keeps the district
    only (data minimisation, UK GDPR). The full value stays in bronze.
    """
    return series.astype("string").str.split(" ").str[0].astype(object)
