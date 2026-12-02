-- Revenue and cost drivers per card over twelve months, for the value and segment analysis.
-- Funding cost and rewards are applied in Python from the assumptions in cards_data.py.
SELECT s.account_id, a.product, a.open_month, a.closed_month,
       COUNT(*)                                                          AS months_on_book,
       SUM(s.spend_sgd > 0)                                              AS active_months,
       SUM(s.revolving_balance > 0)                                      AS revolving_months,
       SUM(s.spend_sgd)                                                  AS spend_sgd,
       SUM(CASE WHEN s.month >= :rewards_change THEN s.spend_sgd ELSE 0 END) AS spend_after_change_sgd,
       SUM(s.interest_sgd)                                               AS interest_sgd,
       SUM(s.annual_fee_sgd + s.late_fee_sgd)                            AS fees_sgd,
       SUM(s.revolving_balance)                                          AS revolving_balance_months,
       SUM(s.charge_off_sgd)                                             AS charge_off_sgd
FROM statements s
JOIN accounts a USING (account_id)
WHERE s.month BETWEEN :from_month AND :as_of
GROUP BY s.account_id, a.product, a.open_month, a.closed_month;
