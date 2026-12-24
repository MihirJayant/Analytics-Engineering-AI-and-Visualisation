# Latest pipeline run: 20261224T231619Z-a2c6e9

Status: **success**

Libraries: Python 3.14.8, pandas 3.1.2, numpy 2.5.5, duckdb 2.0.1

| Layer | Table | Check | Rows flagged | Action | Outcome |
| --- | --- | --- | --- | --- | --- |
| bronze | branches | at least one file matches branches*.csv | 0 | fail | pass |
| bronze | members | at least one file matches members*.csv | 0 | fail | pass |
| bronze | items | at least one file matches items*.csv | 0 | fail | pass |
| bronze | loans | at least one file matches loans*.csv | 0 | fail | pass |
| bronze | branches | table is not empty | 0 | fail | pass |
| bronze | branches | row count matches the load log | 0 | fail | pass |
| bronze | members | table is not empty | 0 | fail | pass |
| bronze | members | row count matches the load log | 0 | fail | pass |
| bronze | items | table is not empty | 0 | fail | pass |
| bronze | items | row count matches the load log | 0 | fail | pass |
| bronze | loans | table is not empty | 0 | fail | pass |
| bronze | loans | row count matches the load log | 0 | fail | pass |
| bronze | load_log | no file content loaded twice | 0 | fail | pass |
| silver | branches | branch_id is unique and not missing | 0 | fail | pass |
| silver | branches | area is a standard label | 0 | warn | pass |
| silver | items | item_id is unique and not missing | 0 | fail | pass |
| silver | items | item_type is a standard label | 0 | warn | pass |
| silver | items | category is a standard label | 0 | warn | pass |
| silver | items | replacement cost text that is not a number | 0 | warn | pass |
| silver | items | replacement cost missing | 24 | warn | WARN |
| silver | items | home_branch_id exists in branches | 0 | warn | pass |
| silver | members | older versions or exact duplicate rows removed | 24 | warn | WARN |
| silver | members | same member in a different format (merged) | 8 | warn | WARN |
| silver | members | member_id is unique and not missing | 0 | fail | pass |
| silver | members | join_date text that could not be read | 0 | fail | pass |
| silver | members | age_band is a standard label | 0 | warn | pass |
| silver | members | membership_type is a standard label | 0 | warn | pass |
| silver | members | Junior membership matches a junior age band | 0 | warn | pass |
| silver | members | postcode missing or impossible | 32 | warn | WARN |
| silver | members | home_branch_id exists in branches | 0 | warn | pass |
| silver | loans | older versions or exact duplicate rows removed | 60 | warn | WARN |
| silver | loans | loan_id is unique after removing duplicates | 0 | fail | pass |
| silver | loans | loan_date text that could not be read | 0 | fail | pass |
| silver | loans | due_date text that could not be read | 0 | fail | pass |
| silver | loans | return_date text that could not be read | 0 | fail | pass |
| silver | loans | loans quarantined (no loan_id or unknown branch) | 0 | warn | pass |
| silver | loans | due date - loan date = loan period for the item type | 0 | fail | pass |
| silver | loans | member_id exists in members | 60 | warn | WARN |
| silver | loans | item_id exists in items | 30 | warn | WARN |
| silver | loans | return date before loan date | 12 | warn | WARN |
| silver | loans | loan dated before the member joined | 210 | warn | WARN |
| silver | loans | loan starts while the same item is still out | 1514 | warn | WARN |
| silver | loans | no return date, but the same item was lent again later | 89 | warn | WARN |
| silver | loans | fine_fix = blank means no fine | 507 | warn | WARN |
| silver | loans | fine_fix = fixed: 100 times too big | 3 | warn | WARN |
| silver | loans | fine_fix = fixed: wrong sign | 6 | warn | WARN |
| silver | loans | fine_fix = kept: rule not checkable | 39 | warn | WARN |
| silver | loans | fine_fix = blank: rule not checkable | 3 | warn | WARN |
| silver | loans | fine_fix = kept: does not match rule | 0 | warn | pass |
| silver | loans | fine_fix = excluded: impossible value | 0 | warn | pass |
| silver | loans | fine_gbp between 0 and the cap | 0 | fail | pass |
| silver | loans | silver + quarantine = distinct bronze loans | 0 | fail | pass |
| gold | fact_loans | one row per loan_id | 0 | fail | pass |
| gold | fact_loans | rows = silver.loans rows | 0 | fail | pass |
| gold | branch_monthly | one row per branch and month | 0 | fail | pass |
| gold | branch_monthly | every branch has every month | 0 | fail | pass |
| gold | branch_monthly | SUM(loans) = silver.loans rows | 0 | fail | pass |
| gold | branch_monthly | late_returns <= valid_returns <= loans | 0 | fail | pass |
| gold | branch_monthly | no negative counts or fines | 0 | fail | pass |
| gold | branch_monthly | SUM(fines_gbp) = silver fines (to the penny) | 0 | fail | pass |
| gold | outstanding_items | rows = silver loans with no return date | 0 | fail | pass |
| gold | item_usage | one row per item_id | 0 | fail | pass |
| gold | item_usage | rows = silver.items rows | 0 | fail | pass |
| gold | item_usage | SUM(loans) = silver loans of known items | 0 | fail | pass |
| gold | member_activity | one row per member_id | 0 | fail | pass |
| gold | member_activity | rows = silver.members rows | 0 | fail | pass |
| gold | member_activity | SUM(loans) = silver loans of known members | 0 | fail | pass |
| gold | member_activity | home branch loans = fact_loans at_member_home_branch | 0 | fail | pass |
