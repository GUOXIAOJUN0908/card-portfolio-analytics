-- New cards: the latest month on book observed, and the first month on book with a missed payment
-- (30+ days past due). Month on book 0 = the opening month.
WITH s AS (
    SELECT st.account_id, a.bt_promo, a.channel, a.open_month,
           (CAST(substr(st.month, 1, 4) AS INTEGER) * 12 + CAST(substr(st.month, 6, 2) AS INTEGER))
         - (CAST(substr(a.open_month, 1, 4) AS INTEGER) * 12 + CAST(substr(a.open_month, 6, 2) AS INTEGER)) AS mob,
           st.dpd_count
    FROM statements st
    JOIN accounts a USING (account_id)
    WHERE a.open_month BETWEEN :first_month AND :last_cohort
)
SELECT account_id, bt_promo, channel, open_month,
       MAX(mob)                                       AS max_mob,
       MIN(CASE WHEN dpd_count >= 1 THEN mob END)     AS first_dpd30_mob
FROM s
GROUP BY account_id, bt_promo, channel, open_month;
