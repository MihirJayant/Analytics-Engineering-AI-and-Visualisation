# Decision log

Here I wrote every problem I found in my raw files, the evidence, what I decided and why.
All counts come from `notebooks/01_explore_raw_data.ipynb` (raw files, layout variant B).
The step numbers in brackets are the steps in that notebook, so anyone can find the evidence.

| # | Where | What I found (evidence) | My decision | Why |
| --- | --- | --- | --- | --- |
| 1 | loans | 60 exact duplicate rows (6,060 rows, but only 6,000 different loan_id) (step 3) | Keep one copy of each loan. Silver keeps the newest load of each loan_id | Re-sent rows would count loans and fines two times |
| 2 | members | 24 exact duplicate rows. Also 8 members come two times, with a different date format and a lower-case postcode (steps 3 and 4) | First standardise, then remove duplicates: 832 rows become 800. Then check member_id is unique | After standardising, the 8 pairs are same in every column. So they are the same member |
| 3 | loans.branch_id | 23 spellings for 8 branches (`b02`, `' B01'`) (step 5) | Trim and upper-case every ID column | All 23 become the 8 branches of branches.csv after cleaning |
| 4 | items.category | 19 spellings of 5 categories (`FICTION`, `Childrens`, `Ref.`) (step 5) | Map them to 5 standard labels from config.yaml. Any new spelling becomes "Unknown" and gets reported | If a new label comes next month I want to see it. It should not quietly become a sixth category |
| 5 | members.age_band | 15 spellings of 5 bands (`35 to 59`, `<12`, `60+ `) (step 5) | Same way as categories | Same reason |
| 6 | all date columns | Three formats: yyyy-mm-dd, nn/nn/yyyy and dd Mon yyyy. The three dates of one loan always have the same format (steps 8 and 9) | Read each format separately. Slash dates are DAY first. If text matches no format, the run stops | 624 of 1,009 slash loan dates start with a number above 12, so that part is a day. No date has the second number above 12. Read day first, all 1,009 give a 7, 14 or 21-day loan period. Read month first, none of them do, and 1,238 dates are impossible |
| 7 | items.replacement_cost | 72 values with a £ sign, 24 blank (step 7) | Remove £ and change to a number. Blanks stay missing (no guessing) and get reported | Any value-at-risk figure must say how many items have no cost |
| 8 | loans.fine_pence | Whole pence (my layout). 755 blank, 6 negative, 3 above 1,000p (steps 7, 13 and 14) | Change to pounds. Check every fine against the rule. Fix only the 9 exact mistakes. Keep the recorded value also, for audit | 5,709 of 5,718 checkable fines = days late x 20p (Book, Audiobook) or £1 (DVD), with a £10 cap, and Children items have no fine. The other 9 are exactly 100 times (3) or minus (6) the rule. The 3 big ones alone add £138.60 |
| 9 | loans.fine_pence blank | 507 returned loans have a blank fine. The rule gives £0 for every one of them (step 13) | On returned loans, blank means no fine (£0). On loans not returned yet, it stays missing | Wherever I can check it, blank means "nothing charged", not "unknown" |
| 10 | loans.return_date | 12 returns dated before the loan date (step 10) | Keep the loan, label it "Return date invalid" and keep it out of lateness figures | The loan really happened. Only its return date is wrong |
| 11 | loans.member_id, item_id | 60 loans by members not in members.csv (IDs M009xx, after the last member M00800). 30 loans of items not in items.csv (I12xx, after the last item I1200) (step 10) | Keep them, with the label "Unknown member" / "Unknown item" | If I drop them, real loans go missing from the branch totals |
| 12 | loans vs members.join_date | 210 loans (48 members) dated before the member's join date (step 11) | Keep and flag (`loan_before_join`). Report the count | I cannot tell which date is wrong (maybe the member joined again) |
| 13 | loans.return_date blank | 240 loans with no return date. 162 of them were lent in December (steps 11 and 12) | Measure the status at an as-of date = latest event in the export (23 Jan 2026). No return and more than 60 days past due = "Presumed lost", otherwise "Overdue" | No late item in the data came back more than 34 days late, so 60 days is a safe cut-off. December figures are not complete, and I say that on the dashboard |
| 14 | members.postcode | 124 lower-case, 78 without a space, 32 blank (step 6) | Standardise, then keep only the district (`ZZ4`) in silver | No business question needs the full postcode (data minimisation, UK GDPR) |
| 15 | loans, item timeline | 1,514 loans (448 items) start while the same item is still out on an earlier loan. 89 of the 240 loans with no return date have the same item lent again later (step 16) | Keep every loan. Flag both in silver (`item_already_out`, `item_lent_again_later`) and count them as warnings. In gold the 89 get `next_step` = "Check the record first", not "Chase the member". I show item-level demand (Q4) with this warning | One physical item cannot be out two times at once. So either some returns were not scanned, or one item_id covers more than one copy. The data cannot tell me which, so I flag it and do not fix it |

## My four judgement calls

1. **When is an item lost?** I took 60 days past due. This gives 76 presumed lost. With 30 days it would be 86. I took 60 because the latest late return in the data is 34 days, so 60 is safe.
2. **The 9 wrong fines.** If I fix them, total fines are £1,696.40. If I leave them out, it is £1,675.60. I fixed them, because each mistake is exact and the recorded value is still kept. Leaving them out is also fair, so I wrote both numbers.
3. **The date for "still out".** I used 23 Jan 2026, the latest date in the export. If I use 31 Dec 2025, the 52 returns already recorded in January 2026 get ignored.
4. **Items not back, but lent again later.** For 89 of the 240 loans with no return date, the same item was lent again later. I did not change their status, but I mark them "Check the record first". So branches chase 151 members, not 240. If I chased all 240, up to 89 members could be asked for items that are already back.

## Questions I tried, but dropped (step 17)

- "Do members who joined in 2025 borrow differently?" All 48 members with loans before their join date joined in 2025, so the 2025 join dates are not reliable.
- "Which branch's own stock is used most?" Only 14.4% of loans (860 of 5,970 with a known item) happen at the item's home branch. With 8 branches, chance alone gives 12.5%, so "own stock" means very little here.

## Tool choice

Python (pandas) for the silver cleaning, because each rule is a small function and I can unit test it. DuckDB SQL for the gold tables. All three layers are in one DuckDB file. Both were in the module (2.06, 3.01, 4.03, 4.04). I did not use dbt. The brief warns it adds setup and debugging risk. I took its main idea (one SELECT for each gold table, and tests at every layer) without the tool.
