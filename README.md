# Analytics Engineering, AI and Visualisation

My IB9SR0 individual assignment.

Bronze, silver and gold pipeline for a fictional community library (loans data of 2025).
I am building it with Python, pandas and DuckDB in VS Code on my Mac. The gold tables will feed my Tableau dashboards.

## My business questions

My lecturer confirmed that each student sets their own business questions. I wrote these 11 for the
library service manager, who runs all 8 branches, and for the branch managers. They decide staff hours,
what stock to buy, which items to chase, and how to reach members.

| # | Business question | What I will measure | Columns it needs |
| --- | --- | --- | --- |
| **A** | **Demand** (staff and opening hours) | | |
| Q1 | Which branches lend the most, and does that change through the year? | loans by branch and month | loans.branch_id, loan_date |
| Q2 | Which months and which days of the week are busiest? | loans by month and weekday | loans.loan_date |
| **B** | **Stock** (what to buy) | | |
| Q3 | Which item types and categories are borrowed most, for the stock we have? | loans per item, by type and category | loans.item_id, items.item_type, category |
| Q4 | How much stock was never borrowed, and which items are in very high demand? | items with 0 loans and their value, top 10 items | items, loans.item_id, replacement_cost |
| **C** | **Returns, losses and fines** | | |
| Q5 | What share of returns come back late, and is it worse for some branches, item types or age groups? | late returns ÷ valid returns | due_date, return_date, branch, item type, age_band |
| Q6 | When items come back late, how late are they? | late returns by days late | due_date, return_date |
| Q7 | How many items are not back, which branch should follow them up, and what would they cost to replace? | loans with no return date, by branch, with value | return_date, branch_id, replacement_cost |
| Q8 | How much was charged in fines, from which item types and branches, and how much did fixing wrong fines change the total? | sum of fines, before and after my fixes | fine_pence, item_type, branch_id |
| **D** | **Members** (who uses the library) | | |
| Q9 | What share of members borrowed at least once, by age band and membership type? | members with 1+ loan ÷ members | members, loans.member_id |
| Q10 | Do a few heavy borrowers make most of the loans, or is borrowing spread out? | members by number of loans | loans.member_id |
| Q11 | Do members borrow only at their home branch, or at other branches too? | loans at the member's home branch ÷ loans | members.home_branch_id, loans.branch_id |

## What my data cannot answer

- "Busiest" means most loans. There are no visitor counts, opening hours or staff data.
- "High demand" means many loans. There are no reservations or waiting lists.
- Only one year (2025), so no year-on-year trend.
- No names, and only a postcode for each member, so I study groups, not people. Good for privacy also.

My plan is in [docs/plan.md](docs/plan.md). Work in progress.
