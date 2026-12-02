-- One row per card per month: spend and balances, with the card's product and acquisition details.
-- Months are 'YYYY-MM' text, so they sort and compare correctly as strings.
CREATE VIEW IF NOT EXISTS account_month AS
SELECT s.account_id, s.month, s.spend_sgd, s.txns, s.statement_balance, s.payment, s.revolving_balance,
       s.interest_sgd, s.annual_fee_sgd, s.late_fee_sgd, s.dpd_count, s.charge_off_sgd, s.credit_limit,
       a.product, a.channel, a.open_month, a.welcome_offer, a.bt_promo, a.closed_month, a.close_reason
FROM statements s
JOIN accounts a USING (account_id);
