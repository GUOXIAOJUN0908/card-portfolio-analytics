-- Model features for every card open at the snapshot month, and the label: did the customer close the
-- card in the next three months? Features use only data up to the snapshot.
WITH open_now AS (
    SELECT account_id, statement_balance, credit_limit, dpd_count
    FROM statements
    WHERE month = :snapshot
),
hist AS (
    SELECT account_id,
           SUM(CASE WHEN month BETWEEN :m2 AND :snapshot THEN spend_sgd ELSE 0 END)                    AS spend_3m,
           SUM(CASE WHEN month BETWEEN :m5 AND :m3 THEN spend_sgd ELSE 0 END)                          AS spend_prev_3m,
           SUM(spend_sgd)                                                                              AS spend_12m,
           SUM(CASE WHEN month BETWEEN :m2 AND :snapshot THEN txns ELSE 0 END)                         AS txns_3m,
           SUM(CASE WHEN month BETWEEN :m5 AND :snapshot AND spend_sgd > 0 THEN 1 ELSE 0 END)          AS active_months_6m,
           SUM(CASE WHEN month BETWEEN :m5 AND :snapshot AND revolving_balance > 0 THEN 1 ELSE 0 END)  AS revolving_months_6m,
           MAX(CASE WHEN spend_sgd > 0 THEN month END)                                                 AS last_spend_month
    FROM statements
    WHERE month BETWEEN :m11 AND :snapshot
    GROUP BY account_id
),
cats AS (
    SELECT account_id,
           COUNT(DISTINCT category) AS categories_6m,
           SUM(CASE WHEN category IN ('groceries', 'dining', 'transport', 'bills') THEN amount_sgd ELSE 0 END)
             / SUM(amount_sgd)      AS everyday_share_6m
    FROM spend
    WHERE month BETWEEN :m5 AND :snapshot
    GROUP BY account_id
)
SELECT o.account_id, a.product, a.open_month, :snapshot AS snapshot,
       (CAST(substr(:snapshot, 1, 4) AS INTEGER) * 12 + CAST(substr(:snapshot, 6, 2) AS INTEGER))
     - (CAST(substr(a.open_month, 1, 4) AS INTEGER) * 12 + CAST(substr(a.open_month, 6, 2) AS INTEGER)) AS tenure_months,
       h.spend_3m, h.spend_prev_3m, h.spend_12m, h.txns_3m, h.active_months_6m, h.revolving_months_6m,
       CASE WHEN h.last_spend_month IS NULL THEN 12
            ELSE (CAST(substr(:snapshot, 1, 4) AS INTEGER) * 12 + CAST(substr(:snapshot, 6, 2) AS INTEGER))
               - (CAST(substr(h.last_spend_month, 1, 4) AS INTEGER) * 12 + CAST(substr(h.last_spend_month, 6, 2) AS INTEGER))
       END                                                AS months_since_spend,
       COALESCE(c.categories_6m, 0)                       AS categories_6m,
       COALESCE(c.everyday_share_6m, 0)                   AS everyday_share_6m,
       o.statement_balance / o.credit_limit               AS utilisation,
       o.dpd_count,
       CASE WHEN a.close_reason = 'voluntary' AND a.closed_month BETWEEN :h1 AND :h3 THEN 1 ELSE 0 END AS closed_next_3m
FROM open_now o
JOIN accounts a USING (account_id)
JOIN hist h USING (account_id)
LEFT JOIN cats c USING (account_id)
WHERE a.closed_month IS NULL OR a.closed_month > :snapshot;
