-- Spend by card product and merchant category over the period.
SELECT a.product, s.category,
       SUM(s.amount_sgd)              AS spend_sgd,
       SUM(s.txns)                    AS txns,
       COUNT(DISTINCT s.account_id)   AS cards
FROM spend s
JOIN accounts a USING (account_id)
WHERE s.month BETWEEN :from_month AND :as_of
GROUP BY a.product, s.category
ORDER BY a.product, spend_sgd DESC;
