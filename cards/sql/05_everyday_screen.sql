-- Engaged, high-spending cards that are almost never used for everyday categories:
-- a sign the customer keeps groceries, dining, transport and bills on another bank's card.
WITH last12 AS (
    SELECT account_id,
           SUM(amount_sgd)                                                              AS spend_sgd,
           SUM(CASE WHEN category IN ('groceries', 'dining', 'transport', 'bills')
                    THEN amount_sgd ELSE 0 END)                                         AS everyday_sgd,
           SUM(CASE WHEN category = 'travel' THEN amount_sgd ELSE 0 END)                AS travel_sgd,
           COUNT(DISTINCT month)                                                        AS active_months
    FROM spend
    WHERE month BETWEEN :from_month AND :as_of
    GROUP BY account_id
)
SELECT l.account_id, a.product, a.income_band, l.spend_sgd, l.everyday_sgd, l.travel_sgd, l.active_months,
       l.everyday_sgd / l.spend_sgd AS everyday_share,
       CASE WHEN a.closed_month IS NULL
             AND l.active_months >= :min_active_months
             AND l.spend_sgd / 12.0 >= :min_monthly_spend
             AND l.everyday_sgd / l.spend_sgd < :max_everyday_share
            THEN 1 ELSE 0 END AS flagged
FROM last12 l
JOIN accounts a USING (account_id);
