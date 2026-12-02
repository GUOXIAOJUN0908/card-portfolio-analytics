-- Customer-initiated closures per month, by card product.
WITH base AS (
    SELECT month, product, COUNT(*) AS open_cards
    FROM account_month
    GROUP BY month, product
),
closed AS (
    SELECT closed_month AS month, product, COUNT(*) AS closures
    FROM accounts
    WHERE close_reason = 'voluntary'
    GROUP BY closed_month, product
)
SELECT b.month, b.product, b.open_cards,
       COALESCE(c.closures, 0)                         AS closures,
       1.0 * COALESCE(c.closures, 0) / b.open_cards    AS attrition_rate
FROM base b
LEFT JOIN closed c USING (month, product)
ORDER BY b.month, b.product;
