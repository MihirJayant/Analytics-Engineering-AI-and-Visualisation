# Test log

How I tested my pipeline, and what came out. I ran everything on my MacBook in VS Code,
with the versions in requirements.txt. The exact versions of each run are in `reports/latest_run.md`.

## 1. Tests I added as I built each layer (pytest)

Command: `python -m pytest -q`. Result: **27 passed**.

| File | Tests | Written in step | What they prove |
| --- | --- | --- | --- |
| tests/test_bronze.py | 5 | 25 | Same file content loads only once. Values stay as text, exactly. Columns are matched by name, not position. Load info is added. A file with wrong columns is rejected and nothing is written |
| tests/test_cleaning.py | 14 | 27 | IDs trimmed and upper-cased. Three date formats work, slash dates are day first, unknown formats are never guessed. Labels ignore case and spaces, a new label becomes "Unknown". Pence become pounds, £ is removed, a wrong unit is rejected. Postcodes come one way, district only. Exact duplicates go, the newer load wins |
| tests/test_loan_rules.py | 5 | 29 | Status labels, and 60 days overdue is not lost yet but 61 is. An item lent again while still out is flagged, and so is a loan with no return when its item was lent again later. Fines follow the rule, and only the 100 times and wrong-sign errors are fixed. A step never changes its input |
| tests/test_pipeline.py | 3 | 36 | Full run on a tiny export where every answer can be worked out by hand (4 loans, 3 valid returns, 2 late, £4.40 fines, 6 branch-months, 3 items with 1 never borrowed, 2 members with 2 loans at their home branch). Two runs give the same exports. A file with a new layout stops the run and the old gold stays |

## 2. Layer by layer, before the full run (notebook 02)

| Notebook 02 step | What I ran | What it showed |
| --- | --- | --- |
| 4 | Bronze alone, in memory, two times | 8 / 1,200 / 6,060 / 832 rows, same as my raw files. The second run added 0 rows |
| 6 | My cleaning functions on the real messy values | 23 branch spellings became 8, 19 categories became 5, 15 age bands became 5. Every loan date was read. Only the 32 blank postcodes were missing |
| 8 | The fine check on L000002 and L002111 | 40p and 800p, same as my own working in notebook 01 |
| 9 | The item timeline on I0344 | L000053 and L000108 flagged, L000042 not. Same as I saw in Numbers |
| 11 | Bronze + silver, in memory | 6,000 loans and 800 members. All 16 warnings had the same counts as notebook 01 |

## 3. Data checks inside every run (src/checks.py)

Every run does 68 checks: 13 in bronze, 39 in silver and 16 in gold. A `fail` check stops the run.
A `warn` check keeps the rows (flagged) and reports the count.
Result on my data: **52 pass, 16 warn, 0 fail**. Every warning is a problem I had already found and decided on:

| Warning | Rows | Decision in docs/decisions.md |
| --- | --- | --- |
| items: replacement cost missing | 24 | #7 |
| members: older versions or exact duplicate rows removed | 24 | #2 |
| members: same member in a different format (merged) | 8 | #2 |
| members: postcode missing or impossible | 32 | #14 |
| loans: older versions or exact duplicate rows removed | 60 | #1 |
| loans: member_id exists in members | 60 | #11 |
| loans: item_id exists in items | 30 | #11 |
| loans: return date before loan date | 12 | #10 |
| loans: loan dated before the member joined | 210 | #12 |
| loans: loan starts while the same item is still out | 1,514 | #15 |
| loans: no return date, but the same item was lent again later | 89 | #15 |
| loans: fine_fix = blank means no fine | 507 | #9 |
| loans: fine_fix = fixed: 100 times too big | 3 | #8 |
| loans: fine_fix = fixed: wrong sign | 6 | #8 |
| loans: fine_fix = kept: rule not checkable | 39 | #8, #10, #11 (unknown item or invalid return date) |
| loans: fine_fix = blank: rule not checkable | 3 | #8, #10, #11 |

## 4. My own checks, by hand

I did these myself, in Numbers or on a calculator, without my pipeline code. So they do not depend on my code being right.

| What I checked | How | What I found |
| --- | --- | --- |
| Row counts | Opened each CSV in Numbers (notebook 01, step 1) | loans 6,060, members 832, items 1,200, branches 8 |
| Exact duplicates | Searched L000028 in loans.csv (notebook 01, step 3) | Rows 29 and 30 are the same in every column |
| Slash dates are day first | L000205 (row 211): 13/01/2025 to 20/01/2025. Its item I0973 is a DVD (notebook 01, step 9) | 13 cannot be a month. 13 to 20 Jan is 7 days, the DVD loan period |
| Unknown member | Searched M00974 (loan L000023, row 24) in members.csv (notebook 01, step 10) | Not there |
| 100 times fine | L000002 (row 3): a Book, due 22 Jan, back 24 Jan (notebook 01, step 13) | Rule 2 x 20p = 40p. File says 4000p |
| Wrong-sign fine | L002111 (row 2140): a DVD, due 19 May, back 27 May (notebook 01, step 13) | Rule 8 x £1 = 800p. File says -800p |
| Item out two times at once | Searched I0344 in loans.csv (notebook 01, step 16) | L000042 (row 44) and L000053 (row 55) are both lent on 4 Jan 2025. L000053 is back on 17 Jan, and L000108 (row 113), the same item, is lent on 7 Jan |
| Presumed lost, but lent again | Searched I0183 (loan L000308, row 316, no return date) in loans.csv (notebook 01, step 16) | 8 more loans of I0183 later, the last on 24 Nov 2025. So the item was back |
| Silver row counts | Calculator (notebook 02, step 11) | 6,060 - 60 = 6,000 loans. 832 - 24 - 8 = 800 members |
| Never borrowed | Searched I0001 in loans.csv (notebook 02, step 16) | No result. item_usage says 0 loans |
| Late rate | Calculator (notebook 02, step 17) | 921 / 5,748 = 16.0% |
| Fines total | Calculator (notebook 02, step 18) | 1,796.20 - 138.60 + 2 x 19.40 = 1,696.40, same as gold |
| Items to chase | Calculator (notebook 02, step 18) | 240 - 89 = 151. £3,859.19 - £1,426.59 = £2,432.60 |
| Top borrower | Searched M00573 in loans.csv (notebook 02, step 19) | 49 matches. member_activity says 49 loans |
| Dashboards | Tableau numbers against notebook 02, steps 15 to 19 | (fill in Part 5) |

## 5. Same answer every time (notebook 02, step 20)

| Test | Result |
| --- | --- |
| Run again with no new files | All 4 files skipped. Gold exports same |
| Full refresh (bronze emptied and loaded again) | All 4 files loaded again. Gold exports same |
| Exports fingerprint | a8cc802396be every time |

## 6. Break it on purpose (notebook 02, steps 21 and 22)

| Test | What I did | Result |
| --- | --- | --- |
| A | Sent the same loans file again with a new name | Skipped (content already loaded). Gold same |
| B | New loans file with a renamed column (fine_charged) | Run stopped (exit 1) before bronze. Gold same |
| C | New loans file with a date like 2026.02.03 | Run stopped (exit 1) at the silver date check. Gold same. Bronze kept the bad row (bronze keeps everything), so after removing the file I ran a full refresh |

Checked on: YYYY-MM-DD.
