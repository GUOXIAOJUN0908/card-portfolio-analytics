-- Cards opened in the window: did the customer make a first purchase within three statement months
-- (the opening month and the two after it)?
WITH firsts AS (
    SELECT account_id, MIN(month) AS first_spend_month
    FROM statements
    WHERE spend_sgd > 0
    GROUP BY account_id
)
SELECT a.account_id, a.open_month, a.channel, a.welcome_offer, a.product, f.first_spend_month,
       CASE WHEN f.first_spend_month IS NOT NULL
             AND (CAST(substr(f.first_spend_month, 1, 4) AS INTEGER) * 12 + CAST(substr(f.first_spend_month, 6, 2) AS INTEGER))
               - (CAST(substr(a.open_month, 1, 4) AS INTEGER) * 12 + CAST(substr(a.open_month, 6, 2) AS INTEGER)) <= 2
            THEN 1 ELSE 0 END AS activated_3m
FROM accounts a
LEFT JOIN firsts f USING (account_id)
WHERE a.open_month BETWEEN :first_month AND :last_cohort;
