-- gold.outstanding_items
-- Grain: one row per loan with no return date at the as-of date.
-- Use: Q7 which items each branch should follow up, how long they are out, and the cost to replace them.
-- next_step: if the same item was lent again later, the return was maybe not recorded,
-- so the branch checks its record first instead of chasing the member.
SELECT
    l.loan_id,
    l.branch_id,
    b.branch_name,
    l.item_id,
    COALESCE(i.title, 'Unknown item')                  AS title,
    COALESCE(l.item_type, 'Unknown item')              AS item_type,
    COALESCE(l.category, 'Unknown item')               AS category,
    l.member_id,
    CAST(l.loan_date AS DATE)                          AS loan_date,
    CAST(date_trunc('month', l.loan_date) AS DATE)     AS loan_month,
    CAST(l.due_date AS DATE)                           AS due_date,
    l.loan_status,
    l.days_overdue,
    CASE WHEN l.loan_status = 'Overdue' AND l.days_overdue <= 30 THEN 'Overdue 1-30 days'
         WHEN l.loan_status = 'Overdue'                          THEN 'Overdue 31+ days'
         WHEN l.loan_status = 'Presumed lost'                    THEN 'Presumed lost'
         WHEN l.loan_status = 'On loan (not yet due)'            THEN 'Not due yet'
         ELSE 'Unknown' END                            AS overdue_band,
    CASE WHEN l.loan_status = 'Overdue' AND l.days_overdue <= 30 THEN 2
         WHEN l.loan_status = 'Overdue'                          THEN 3
         WHEN l.loan_status = 'Presumed lost'                    THEN 4
         WHEN l.loan_status = 'On loan (not yet due)'            THEN 1
         ELSE 9 END                                    AS overdue_band_order,
    CASE WHEN l.item_lent_again_later THEN 1 ELSE 0 END AS item_lent_again_later,
    CASE WHEN l.loan_status = 'On loan (not yet due)'  THEN 'Nothing yet (not due)'
         WHEN l.item_lent_again_later                  THEN 'Check the record first'
         ELSE 'Chase the member' END                   AS next_step,
    CAST(i.replacement_cost_gbp AS DECIMAL(10, 2))     AS replacement_cost_gbp,
    CAST(l.as_of_date AS DATE)                         AS as_of_date
FROM silver.loans AS l
JOIN silver.branches AS b ON b.branch_id = l.branch_id
LEFT JOIN silver.items AS i ON i.item_id = l.item_id
WHERE l.return_date IS NULL
ORDER BY l.days_overdue DESC, l.loan_id
