-- gold.fact_loans
-- Grain: one row per loan (loan_id).
-- Use: Q2 weekdays, Q5 late rate, Q6 how late, Q8 fines (and loan details for any other view).
-- Unknown members and items I keep with a label. I never drop them, so totals match.
SELECT
    l.loan_id,
    CAST(l.loan_date AS DATE)                                  AS loan_date,
    CAST(date_trunc('month', l.loan_date) AS DATE)             AS loan_month,
    dayname(l.loan_date)                                       AS loan_weekday,
    isodow(l.loan_date)                                        AS loan_weekday_number,  -- 1 = Monday
    l.branch_id,
    b.branch_name,
    b.area,
    l.item_id,
    COALESCE(l.item_type, 'Unknown item')                      AS item_type,
    COALESCE(l.category, 'Unknown item')                       AS category,
    l.member_id,
    COALESCE(m.age_band, 'Unknown member')                     AS age_band,
    COALESCE(m.age_band_order, 9)                              AS age_band_order,
    COALESCE(m.membership_type, 'Unknown member')              AS membership_type,
    CASE WHEN m.member_id IS NULL THEN NULL                    -- unknown member: no home branch
         WHEN m.home_branch_id = l.branch_id THEN 1 ELSE 0 END AS at_member_home_branch,
    l.loan_status,
    CAST(l.due_date AS DATE)                                   AS due_date,
    CAST(l.return_date AS DATE)                                AS return_date,
    CASE WHEN l.return_date_valid THEN 1 ELSE 0 END            AS is_valid_return,
    CASE WHEN l.loan_status = 'Returned late' THEN 1 ELSE 0 END AS is_late_return,
    l.days_late,
    CASE WHEN l.loan_status <> 'Returned late' THEN NULL       -- bands only for late returns
         WHEN l.days_late <= 3  THEN '1-3 days'
         WHEN l.days_late <= 7  THEN '4-7 days'
         WHEN l.days_late <= 14 THEN '8-14 days'
         ELSE '15+ days' END                                   AS days_late_band,
    CASE WHEN l.loan_status <> 'Returned late' THEN NULL
         WHEN l.days_late <= 3  THEN 1
         WHEN l.days_late <= 7  THEN 2
         WHEN l.days_late <= 14 THEN 3
         ELSE 4 END                                            AS days_late_band_order,
    l.days_overdue,
    CAST(l.fine_recorded_gbp AS DECIMAL(10, 2))                AS fine_recorded_gbp,   -- as in the raw file
    CAST(l.fine_gbp AS DECIMAL(10, 2))                         AS fine_gbp,            -- after my checks
    l.fine_fix,
    CAST(i.replacement_cost_gbp AS DECIMAL(10, 2))             AS replacement_cost_gbp,
    CASE WHEN l.item_already_out THEN 1 ELSE 0 END             AS item_already_out,
    l.member_known,
    l.item_known,
    l.loan_before_join
FROM silver.loans AS l
JOIN silver.branches AS b ON b.branch_id = l.branch_id      -- every silver loan has a known branch
LEFT JOIN silver.members AS m ON m.member_id = l.member_id
LEFT JOIN silver.items   AS i ON i.item_id   = l.item_id
ORDER BY l.loan_id
