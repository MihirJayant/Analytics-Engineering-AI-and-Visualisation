-- gold.branch_monthly
-- Grain: one row per branch per month (branch_id, month). Every branch gets every
-- month, with zero where nothing happened. So a missing row never hides a zero.
-- Only counts and sums that can be added up. Rates I make in Tableau as
-- SUM(late_returns) / SUM(valid_returns). I never average a rate column.
WITH months AS (
    SELECT CAST(unnest(range(
               date_trunc('month', MIN(loan_date)),
               date_trunc('month', MAX(loan_date)) + INTERVAL 1 MONTH,
               INTERVAL 1 MONTH)) AS DATE) AS month
    FROM silver.loans
),
grid AS (
    SELECT b.branch_id, b.branch_name, b.area, m.month
    FROM silver.branches AS b
    CROSS JOIN months AS m
),
monthly AS (
    SELECT
        branch_id,
        CAST(date_trunc('month', loan_date) AS DATE)                              AS month,
        COUNT(*)                                                                  AS loans,
        SUM(CASE WHEN return_date_valid THEN 1 ELSE 0 END)                        AS valid_returns,
        SUM(CASE WHEN loan_status = 'Returned late' THEN 1 ELSE 0 END)            AS late_returns,
        SUM(CASE WHEN return_date IS NULL THEN 1 ELSE 0 END)                      AS not_returned,
        SUM(CASE WHEN loan_status = 'Presumed lost' THEN 1 ELSE 0 END)            AS presumed_lost,
        SUM(COALESCE(fine_gbp, 0))                                                AS fines_gbp,
        SUM(CASE WHEN fine_gbp > 0 THEN 1 ELSE 0 END)                             AS loans_fined
    FROM silver.loans
    GROUP BY ALL
)
SELECT
    g.branch_id,
    g.branch_name,
    g.area,
    g.month,
    COALESCE(m.loans, 0)                                   AS loans,
    COALESCE(m.valid_returns, 0)                           AS valid_returns,
    COALESCE(m.late_returns, 0)                            AS late_returns,
    COALESCE(m.not_returned, 0)                            AS not_returned,
    COALESCE(m.presumed_lost, 0)                           AS presumed_lost,
    CAST(COALESCE(m.fines_gbp, 0) AS DECIMAL(10, 2))       AS fines_gbp,
    COALESCE(m.loans_fined, 0)                             AS loans_fined
FROM grid AS g
LEFT JOIN monthly AS m USING (branch_id, month)
ORDER BY g.branch_id, g.month
