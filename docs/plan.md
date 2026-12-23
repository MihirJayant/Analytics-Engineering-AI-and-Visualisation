# My plan

## The idea

I follow the medallion idea from the module (notebook 2.06): bronze, then silver, then gold.

| Layer | What it holds | My rule |
| --- | --- | --- |
| Bronze | the raw CSV rows as text, with file name and load time | nothing is fixed here |
| Silver | clean tables: one format for dates, labels, money and postcodes, no duplicates | problems get a flag, they are not hidden |
| Gold | small business tables, made from my 11 questions | only numbers that passed every check |

After gold, the pipeline writes CSV files for my Tableau dashboards.

**Tools:** Python and pandas for cleaning, DuckDB for the database and the gold SQL, pytest for tests,
and Tableau Public for the dashboards. All settings (file names, labels, rules) sit in one file, `config.yaml`.

## How I will work

1. Explore my raw files in a notebook first, and find every problem with numbers.
2. Test each business question on the raw data, before I build anything.
3. Write every decision with its evidence in `docs/decisions.md`.
4. Build bronze, silver and gold one by one, with tests after each.
5. Check the numbers myself in Google Sheets and on a calculator, not only with code.
6. Run it again, and break it on purpose, to see that my checks catch problems.
7. Make the dashboards from the gold files. Every number I quote names its gold table and column.

## My commits (one for each work session)

| # | What I commit |
| --- | --- |
| 1 | Setup done: repo, venv, gitignore, requirements |
| 2 | This plan and my business questions |
| 3 | Exploring the raw data |
| 4 | Settings file and decision log |
| 5 | Bronze layer and its tests |
| 6 | Cleaning functions and their tests |
| 7 | Loan rules and their tests |
| 8 | Silver layer |
| 9 | Gold tables and the first full run |
| 10 | Number checks, re-run and break tests |
| 11 | Tableau dashboards and the final README |
| 12 | Fresh run check, AI log and test log |

**Deadline:** 19 January 2027, before 12:00 UK time. No commits after that.
