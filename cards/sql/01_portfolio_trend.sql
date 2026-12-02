-- Monthly portfolio KPIs. A card is active in a month if it has any spend.
-- Attrition rate = cards closed by the customer in the month / cards open in the month.
WITH closures AS (
    SELECT closed_month AS month, COUNT(*) AS closures
    FROM accounts
    WHERE close_reason = 'voluntary'
    GROUP BY closed_month
)
SELECT m.month,
       COUNT(*)                                                AS open_cards,
       SUM(m.spend_sgd > 0)                                    AS active_cards,
       1.0 * SUM(m.spend_sgd > 0) / COUNT(*)                   AS active_rate,
       SUM(m.spend_sgd)                                        AS spend_sgd,
       SUM(m.spend_sgd) / NULLIF(SUM(m.spend_sgd > 0), 0)      AS spend_per_active,
       SUM(m.txns)                                             AS txns,
       1.0 * SUM(m.revolving_balance > 0) / COUNT(*)           AS revolve_rate,
       SUM(m.revolving_balance)                                AS revolving_sgd,
       1.0 * SUM(m.dpd_count >= 1) / COUNT(*)                  AS dpd30_rate,
       SUM(m.charge_off_sgd)                                   AS charge_off_sgd,
       COALESCE(c.closures, 0)                                 AS closures,
       1.0 * COALESCE(c.closures, 0) / COUNT(*)                AS attrition_rate
FROM account_month m
LEFT JOIN closures c USING (month)
GROUP BY m.month
ORDER BY m.month;
