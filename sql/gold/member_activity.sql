-- gold.member_activity
-- Grain: one row per member in silver.members. Members who never borrowed are here too, with loans = 0.
-- Use: Q9 who borrows, Q10 how much members borrow, Q11 home branch or other branches.
-- Loans by member IDs that are not in the members table are not here (see fact_loans, age_band = 'Unknown member').
-- member_id is a code only. No name and no postcode, and the dashboard shows groups, not people.
WITH per_member AS (
    SELECT
        l.member_id,
        COUNT(*)                                                                           AS loans,
        CAST(SUM(CASE WHEN l.return_date_valid THEN 1 ELSE 0 END) AS INTEGER)             AS valid_returns,
        CAST(SUM(CASE WHEN l.loan_status = 'Returned late' THEN 1 ELSE 0 END) AS INTEGER) AS late_returns,
        SUM(COALESCE(l.fine_gbp, 0))                                                       AS fines_gbp,
        COUNT(DISTINCT l.branch_id)                                                        AS branches_used,
        CAST(SUM(CASE WHEN l.branch_id = m.home_branch_id THEN 1 ELSE 0 END) AS INTEGER)  AS loans_at_home_branch
    FROM silver.loans AS l
    JOIN silver.members AS m USING (member_id)
    GROUP BY l.member_id
)
SELECT
    m.member_id,
    m.age_band,
    m.age_band_order,                                       -- order from config: youngest first
    m.membership_type,
    m.home_branch_id,
    b.branch_name                                           AS home_branch_name,
    COALESCE(p.loans, 0)                                    AS loans,
    CASE WHEN COALESCE(p.loans, 0) > 0 THEN 1 ELSE 0 END    AS is_active,
    CASE WHEN COALESCE(p.loans, 0) = 0 THEN '0'
         WHEN p.loans <= 2  THEN '1-2'
         WHEN p.loans <= 5  THEN '3-5'
         WHEN p.loans <= 10 THEN '6-10'
         WHEN p.loans <= 20 THEN '11-20'
         ELSE '21+' END                                     AS loans_band,
    CASE WHEN COALESCE(p.loans, 0) = 0 THEN 0
         WHEN p.loans <= 2  THEN 1
         WHEN p.loans <= 5  THEN 2
         WHEN p.loans <= 10 THEN 3
         WHEN p.loans <= 20 THEN 4
         ELSE 5 END                                         AS loans_band_order,
    COALESCE(p.valid_returns, 0)                            AS valid_returns,
    COALESCE(p.late_returns, 0)                             AS late_returns,
    CAST(COALESCE(p.fines_gbp, 0) AS DECIMAL(10, 2))        AS fines_gbp,
    COALESCE(p.branches_used, 0)                            AS branches_used,
    COALESCE(p.loans_at_home_branch, 0)                     AS loans_at_home_branch,
    COALESCE(p.loans, 0) - COALESCE(p.loans_at_home_branch, 0) AS loans_at_other_branches
FROM silver.members AS m
LEFT JOIN silver.branches AS b ON b.branch_id = m.home_branch_id
LEFT JOIN per_member AS p USING (member_id)
ORDER BY m.member_id
