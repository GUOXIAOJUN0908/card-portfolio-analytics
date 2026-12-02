# Credit Card Portfolio Review: Harbourline Bank, Sep 2026

*Harbourline Bank and every figure in this report are simulated. The data was generated with known problems
planted in it, so the analysis can be checked against the truth (section 9). The economics are illustrative
assumptions (section 10).*

## 1. Executive summary

The card portfolio grew to **13,149 open cards**, and its 12-month contribution reached **SGD 5.63m**.
Underneath, five issues need decisions:

1. **Value is concentrated.** Revolvers are 29% of open cards but 83% of
   contribution (SGD 1,332 a card a year, against SGD 124 for a transactor).
2. **Pausing the digital welcome offer cost activations.** Only 45% of the 379 digital
   cards opened while the offer was paused made a first purchase within three months, against 81%
   with the offer. That is about 136 fewer cards activated in their first three months.
3. **The Travel Miles earn rate cut is close to break-even.** Miles closures rose 1.8x after the cut,
   about 120 extra closures. The cut saves about SGD 136k a year in reward cost, but the
   lost cards were worth about SGD 118k a year, before counting the spend that the customers who stayed
   moved to other cards.
4. **205 high spenders keep their everyday spend on another bank's card.** Winning back a quarter of
   what similar customers spend on everyday categories would add about SGD 1.43m of spend a year.
5. **A risk warning on the balance transfer promotion.** 28.5% of the promotion's cards had been 30+ days
   past due by month 9, against 6.1% for other new cards: 4.6x the rate.

**Recommended actions**

| # | Action | Expected effect | How to measure |
|---|---|---|---|
| 1 | Offer retention incentives to the 289 cards picked by the expected-value rule, with a random holdout | About SGD 11k net value in expectation, against -SGD 4,561 for the same number of cards picked by risk alone | Closure rate and value kept, offered vs holdout |
| 2 | Restore a digital first-purchase incentive, or a cheaper activation nudge | Recover activation toward 81% | 3-month activation rate by channel, monthly |
| 3 | Review the Miles earn rate change with the full picture: closures, spend moved elsewhere, reward savings | A decision based on net contribution, not reward cost alone | Miles closures and spend per active card |
| 4 | Run an everyday-category campaign for the 205 flagged high spenders | Up to SGD 1.43m more spend a year | Everyday share of spend, campaign vs control |
| 5 | Pause the partner balance transfer promotion until underwriting is reviewed | Fewer early delinquencies in new cohorts | Ever 30+ days past due by month on book |

### Headline KPIs

| KPI | Sep 2025 | Sep 2026 | Change |
|---|--:|--:|--:|
| Open cards | 12,278 | 13,149 | 7.1% |
| Active rate | 78.8% | 78.1% | -0.6 pts |
| Monthly spend | SGD 13.83m | SGD 14.30m | 3.4% |
| Spend per active card | SGD 1,439 | SGD 1,398 | -2.8% |
| Revolve rate | 29.5% | 30.2% | +0.7 pts |
| 30+ days past due | 1.9% | 2.1% | +0.3 pts |
| Monthly attrition | 0.58% | 0.74% | +0.16 pts |
| Contribution, last 12 months | SGD 5.24m | SGD 5.63m | 7.4% |

Rates are for the month shown; monthly spend, spend per active card and attrition are three-month averages.

![Portfolio KPIs](figures/kpi_trends.png)

## 2. Data and approach

- **Data:** 15,080 cards over Oct 2024 to Sep 2026, including 4,080 cards opened during the period.
  294,239 monthly statements and 1,183,503 rows of spend by merchant category.
- **SQL** ([`cards/sql`](../cards/sql)) computes every KPI, the activation, category and vintage views, the
  12-month value of each card, and the attrition model's features.
- **Python** applies the economics, segments the portfolio, trains the attrition model and picks the retention
  targets. One command, `python -m cards`, rebuilds this report, its figures and `results.json`.

## 3. Where the value is

Cards open at Sep 2026, grouped by how they were used over the last 12 months. Contribution is interchange,
interest and fees, minus rewards, funding, servicing and credit losses.

| Segment | Open cards | Share | 12-month contribution | Share | Per card |
|---|--:|--:|--:|--:|--:|
| Revolver | 3,779 | 29.0% | SGD 5.04m | 82.7% | SGD 1,332 |
| Transactor | 6,508 | 49.9% | SGD 809k | 13.3% | SGD 124 |
| Occasional | 1,333 | 10.2% | SGD 188k | 3.1% | SGD 141 |
| Inactive | 415 | 3.2% | SGD 32k | 0.5% | SGD 76 |
| New (under 6 months) | 1,006 | 7.7% | SGD 26k | 0.4% | SGD 26 |

![Segment value](figures/segment_value.png)

Revolvers carry the portfolio. That makes credit quality (section 7) and revolver retention (section 6) the two
levers that matter most for contribution. The 415 inactive cards still cost servicing every month;
they are candidates for reactivation offers or closure.

## 4. Activation of new cards

A card is activated when the customer makes a first purchase in the opening month or the two after it.

| Channel | New cards | Activated within 3 months |
|---|--:|--:|
| Branch | 915 | 81.3% |
| Digital | 1,500 | 72.3% |
| Partner | 827 | 73.0% |
| Roadshow | 328 | 62.8% |
| Digital, offer paused (Jul to Dec 2025) | 379 | 45.4% |
| Digital, with offer | 1,121 | 81.4% |

![Activation](figures/activation.png)

Digital activation fell from 81% to 45% while the welcome offer was paused, then
recovered when it came back. Other channels averaged 75% and did not move. A card that is never
used carries acquisition cost with no revenue, so the offer pays for itself if it costs less than the value of
the roughly 136 activations it would have brought.

## 5. Spend growth: merchant categories

Share of each product's spend by merchant category, last 12 months:

| Category | Everyday Cashback | Travel Miles | Online Rewards |
|---|--:|--:|--:|
| Groceries | 25.5% | 11.7% | 13.2% |
| Dining | 21.3% | 15.4% | 13.2% |
| Transport | 13.1% | 8.0% | 8.9% |
| Bills | 12.6% | 7.7% | 8.9% |
| Online | 8.6% | 10.5% | 26.7% |
| Retail | 8.4% | 10.4% | 17.9% |
| Travel | 4.2% | 31.2% | 6.7% |
| Petrol | 6.3% | 5.2% | 4.4% |

**Everyday spend kept elsewhere.** A card is flagged when it is engaged (spend in at least 6
of the last 12 months), spends at least SGD 1,000 a month, and puts less than 5%
of that spend on groceries, dining, transport and bills. 205 cards qualify. Together they spend
SGD 500k a month with us, only 1.1% of it on everyday categories, while similar Travel
Miles customers put 49% there. Low-usage cards used only for travel look similar on category mix but
fail the activity rule, so they are not flagged.

If a campaign won back a quarter of the everyday spend that similar customers put on their card, these cards
would add about SGD 1.43m of spend and SGD 11k of contribution a year. The contribution is small
because everyday spend earns interchange net of rewards only; the larger benefit is deeper engagement, which
lowers the chance of closure (section 6).

## 6. Retention

### Closures by product

| Product | 6 months before | 6 months after | Change |
|---|--:|--:|--:|
| Everyday Cashback | 0.60% | 0.68% | 1.1x |
| Travel Miles | 0.63% | 1.16% | 1.8x |
| Online Rewards | 0.59% | 0.68% | 1.1x |

Six months before and after the Travel Miles earn rate cut on 1 Mar 2026.

![Closures by product](figures/attrition_by_product.png)

Closures rose only on the Miles card. The extra closures (about 120 in six months) came mostly
from high spenders, so the cut trades about SGD 136k a year of reward savings against about
SGD 118k a year of lost contribution, plus the spend that remaining customers moved elsewhere.

### Attrition model

The model predicts whether an open card will be closed by the customer in the next three months.

- **Training:** 37,345 card snapshots from Sep 2025, Dec 2025 and Mar 2026 (2.2% closed within
  three months).
- **Out-of-time test:** the 12,842 cards open at Jun 2026, of which 286 closed in Jul to Sep 2026.
- **Result:** gradient boosting reaches AUC 0.77 against 0.72 for logistic regression. The riskiest
  10% of cards contain 40% of the closers, 4.0x a random pick (logistic regression:
  30%); the riskiest 20% contain 58%.

![Gains chart](figures/attrition_gains.png)

The strongest drivers, measured by how much AUC drops when each feature is shuffled:

| Driver | Drop in AUC when shuffled |
|---|--:|
| Transactions, last 3 months | 0.085 |
| Spend, last 12 months (log) | 0.049 |
| Balance / credit limit | 0.038 |
| Spend trend: last 3 months vs the 3 before (log ratio) | 0.020 |
| Spend, last 3 months (log) | 0.009 |
| Months revolving a balance, last 6 | 0.006 |

### Who should get a retention offer

Risk alone is the wrong target. Many of the riskiest cards are low-value, so saving them does not repay the
offer. The expected-value rule offers a card only when

> probability of closing x save rate (30%) x value at risk > offer cost (SGD 40)

Back-tested on the Jun 2026 snapshot, using the closures that actually happened:

| Strategy | Cards offered | Closers reached | Value kept | Offer cost | Net value |
|---|--:|--:|--:|--:|--:|
| Expected value rule | 249 | 13 | SGD 33k | SGD 9,960 | SGD 23k |
| Highest risk, same number | 249 | 33 | SGD 5,967 | SGD 9,960 | -SGD 3,993 |
| Random, same number | 249 | 3 | SGD 734 | SGD 9,960 | -SGD 9,226 |

The expected-value rule reaches fewer closers than targeting by risk alone, but they are the valuable ones: net
value SGD 23k, against -SGD 3,993 for the riskiest cards. Applied to the cards open at Sep 2026, the rule picks
**289 cards** with an expected net value of SGD 11k. The save rate is an assumption, so the campaign
should keep a random holdout to measure it.

## 7. Risk indicator: early delinquency

![Vintage](figures/vintage.png)

The partner channel's 0% balance transfer promotion (239 cards, Oct to Dec 2025) brought in customers
who fall behind once the promotional rate ends: 28.5% had been 30+ days past due by month 9, against
6.1% for other cards opened Apr to Dec 2025. Revolvers drive contribution, so this cohort adds revenue,
but at this delinquency rate the credit losses are likely to exceed it. The promotion should not be repeated
without tighter underwriting, and this curve should be part of the monthly KPI pack.

## 8. KPI framework and automation

| KPI | Definition | Source |
|---|---|---|
| Open cards | Cards with a statement in the month | `statements` |
| Active rate | Open cards with any spend in the month / open cards | `01_portfolio_trend.sql` |
| Spend per active card | Spend / active cards | `01_portfolio_trend.sql` |
| Revolve rate | Open cards carrying a revolving balance / open cards | `01_portfolio_trend.sql` |
| 30+ days past due | Open cards with a missed payment / open cards | `01_portfolio_trend.sql` |
| Attrition | Customer closures in the month / open cards | `01_portfolio_trend.sql`, `02_attrition_by_product.sql` |
| 3-month activation | New cards with a first purchase within 3 statement months / new cards | `03_activation.sql` |
| Ever 30+ days past due by month on book | New cards ever 30+ days past due by that month / cards that reached it | `06_vintage.sql` |
| Contribution | Interchange + interest + fees - rewards - funding - servicing - credit losses | `07_account_value.sql` + assumptions |

Every number in this report is computed from the data and written into the template by code, so the monthly
pack can be refreshed with one command.

## 9. Validation against the planted truth

| Planted in the data | What the analysis found | Result |
|---|---|---|
| Digital welcome offer paused Jul to Dec 2025 | Activation 45.4% vs 81.4% with the offer | Found |
| Travel Miles earn rate cut, Mar 2026 | Miles closures 1.8x the previous six months; other products 1.1x and 1.1x | Found |
| High spenders keeping everyday spend elsewhere | 205 of the 206 planted cards that meet the activity rule flagged, 0 false flags; 0 of 100 travel-only decoys flagged | Found |
| Partner balance transfer promotion, Oct to Dec 2025 | Ever 30+ days past due at month 9: 28.5% vs 6.1% | Found |
| Spend falls before customers close | Spend down by a quarter or more in the last 3 months: 38% of closers vs 23% of cards that stayed; recent transactions and spend are the model's top drivers | Found |

The tests in [`tests/`](../tests) check these findings, the SQL against independent pandas calculations, and
that every number in this report is filled in.

## 10. Assumptions and limitations

| Assumption | Value |
|---|---|
| Interchange earned by the issuer | 1.7% |
| Reward cost, Everyday Cashback | 1.0% |
| Reward cost, Travel Miles | 1.2%, 0.9% from Mar 2026 |
| Reward cost, Online Rewards | 0.8% |
| Interest on revolving balances (a year) | 27% |
| Cost of funds (a year) | 3.5% |
| Servicing cost per open card (a month) | SGD 4 |
| Annual fee / waived when 12-month spend reaches | SGD 196.20 / SGD 10,000 |
| Retention offer cost / save rate | SGD 40 / 30% |
| Value at risk of a closing card | 3 years of its 12-month contribution |
| Everyday campaign: share of peers' everyday spend won back | 25% |

- The data is simulated. Real portfolios have more noise, missing values, product changes and competitor
  actions that this simulation does not include.
- Contribution is a simplified view: no acquisition cost, capital charge or tax.
- The retention save rate and offer cost are assumptions. A holdout group is needed to measure them.
- The model is trained on three snapshots, which is enough for a demonstration. A production model needs
  monitoring for drift (for example after a product change like the Miles earn rate cut) and regular retraining.
