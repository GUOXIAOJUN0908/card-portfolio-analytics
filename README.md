# Credit Card Portfolio Analytics

Portfolio review of a simulated Singapore card issuer, written for a bank's leadership team. It covers the
cardholder lifecycle from activation to attrition:

- portfolio KPIs and where the value comes from,
- activation of new cards by acquisition channel,
- spend growth by merchant category,
- an attrition model and a value-based retention list,
- an early-delinquency risk indicator.

Every number comes from SQL and Python, and one command rebuilds the report.

**Report:** [`reports/card_portfolio_report.md`](reports/card_portfolio_report.md)

[![CI](https://github.com/GUOXIAOJUN0908/card-portfolio-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/GUOXIAOJUN0908/card-portfolio-analytics/actions/workflows/ci.yml)

## The question

Harbourline Bank (fictional) has three cards: Everyday Cashback, Travel Miles and Online Rewards. Where does
the portfolio make its money, what is holding back growth, which customers are about to leave, and what should
management do first?

## Headline results

| Area | Finding | Recommended action |
|---|---|---|
| Value | Revolvers are 29% of open cards but 83% of 12-month contribution | Protect credit quality and revolver retention first |
| Activation | Pausing the digital welcome offer cut 3-month activation from 81% to 45% | Restore a first-purchase incentive or a cheaper nudge |
| Retention | Closures on the Travel Miles card rose 1.8x after its earn rate cut; the reward saving (about SGD 136k a year) barely covers the lost contribution (about SGD 118k a year) | Review the change on net contribution, not reward cost alone |
| Attrition model | Out of time, the riskiest 10% of cards hold 40% of the next quarter's closers (AUC 0.77) | Offer retention incentives by expected value, not by risk alone |
| Spend growth | 205 high spenders keep everyday spend on another bank's card | Everyday-category campaign: up to SGD 1.4m more spend a year |
| Risk | A partner balance transfer promotion reached 28.5% ever 30+ days past due by month 9, against 6.1% for other new cards | Pause it until underwriting is reviewed |

Back-tested on real outcomes in the simulation, the expected-value rule kept more value than it cost
(net SGD 23k). Offering the same number of cards by risk alone lost SGD 4k, and a random pick lost SGD 9k.

![Attrition gains chart](reports/figures/attrition_gains.png)

## Approach

1. **Simulate the portfolio** ([`cards_data.py`](cards_data.py)). The data covers:
   - 15,080 cards over 24 months,
   - 294,000 monthly statements (spend, balances, payments, interest, fees, days past due),
   - 1.18 million rows of spend by merchant category.

   Five issues are **planted** so the analysis can be checked against a known truth. The data also includes
   look-alike decoys that a careless rule would flag.
2. **Query the KPIs in SQL** ([`cards/sql/`](cards/sql)). The queries cover:
   - the monthly KPI pack,
   - closures by product,
   - activation by channel,
   - category mix and an everyday-spend screen,
   - vintage delinquency curves,
   - 12-month value per card,
   - point-in-time model features.

   They use CTEs, conditional aggregation and month arithmetic in SQLite.
3. **Analyse** ([`cards/analysis.py`](cards/analysis.py)): contribution per card under written-down
   assumptions, behavioural segments, activation gaps, the everyday-spend opportunity and the risk indicator.
4. **Model** ([`cards/model.py`](cards/model.py)):
   - gradient boosting against a logistic regression baseline,
   - trained on three quarterly snapshots and tested out of time,
   - drivers from permutation importance,
   - retention targets picked by expected value: probability of closing x save rate x value at risk, minus
     the offer cost.
5. **Report** ([`cards/report.py`](cards/report.py)): an executive summary with actions, a KPI table, six
   figures and a KPI dictionary. Every number is filled in by code.
6. **Validate** ([`tests/`](tests)). The tests check that:
   - each planted issue is found and no decoy is flagged,
   - the SQL agrees with pandas,
   - the model's features use no data from after the snapshot,
   - the report has no unfilled numbers.

## Run it

Requires Python 3.9 or later.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m cards    # writes reports/card_portfolio_report.md, results.json and figures/ (about 5 seconds)
pytest -q          # 14 tests
```

## Project structure

```
cards_data.py                 simulated portfolio: cards, statements, spend by category, planted truth
cards/
  sql/                        KPI, lifecycle, value and feature queries (SQLite)
  analysis.py                 KPIs, segments, activation, category screen, vintage, contribution
  model.py                    attrition model, evaluation, retention targeting
  charts.py                   report figures (matplotlib)
  report.py                   whole pipeline: python -m cards
reports/
  card_portfolio_report.md    generated report (do not edit; edit report_template.md)
  report_template.md          narrative with placeholders for every number
  results.json                every KPI, model metric and target list summary, machine-readable
  figures/
tests/                        planted-truth checks, SQL vs pandas, leakage check, report completeness
```

## Notes

- Harbourline Bank, its customers and every figure are fictional. The project is not affiliated with any bank
  or card network.
- Interchange, reward costs, funding cost, the retention save rate and the offer cost are illustrative
  assumptions, listed in section 10 of the report. A real issuer would use its own figures.
