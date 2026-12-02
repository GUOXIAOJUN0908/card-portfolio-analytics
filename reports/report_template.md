# Credit Card Portfolio Review: Harbourline Bank, {as_of}

*Harbourline Bank and every figure in this report are simulated. The data was generated with known problems
planted in it, so the analysis can be checked against the truth (section 9). The economics are illustrative
assumptions (section 10).*

## 1. Executive summary

The card portfolio grew to **{open_cards} open cards**, and its 12-month contribution reached **{margin_now}**.
Underneath, five issues need decisions:

1. **Value is concentrated.** Revolvers are {rev_card_share} of open cards but {rev_margin_share} of
   contribution ({rev_per_card} a card a year, against {trn_per_card} for a transactor).
2. **Pausing the digital welcome offer cost activations.** Only {digital_paused} of the {n_paused} digital
   cards opened while the offer was paused made a first purchase within three months, against {digital_offer}
   with the offer. That is about {missed_activations} fewer cards activated in their first three months.
3. **The Travel Miles earn rate cut is close to break-even.** Miles closures rose {miles_ratio}x after the cut,
   about {excess_closures} extra closures. The cut saves about {reward_saving} a year in reward cost, but the
   lost cards were worth about {lost_value} a year, before counting the spend that the customers who stayed
   moved to other cards.
4. **{n_flagged} high spenders keep their everyday spend on another bank's card.** Winning back a quarter of
   what similar customers spend on everyday categories would add about {extra_spend} of spend a year.
5. **A risk warning on the balance transfer promotion.** {bt_dpd} of the promotion's cards had been 30+ days
   past due by month {bt_mob}, against {other_dpd} for other new cards: {bt_ratio}x the rate.

**Recommended actions**

| # | Action | Expected effect | How to measure |
|---|---|---|---|
| 1 | Offer retention incentives to the {n_target_now} cards picked by the expected-value rule, with a random holdout | About {ev_now} net value in expectation, against {risk_now} for the same number of cards picked by risk alone | Closure rate and value kept, offered vs holdout |
| 2 | Restore a digital first-purchase incentive, or a cheaper activation nudge | Recover activation toward {digital_offer} | 3-month activation rate by channel, monthly |
| 3 | Review the Miles earn rate change with the full picture: closures, spend moved elsewhere, reward savings | A decision based on net contribution, not reward cost alone | Miles closures and spend per active card |
| 4 | Run an everyday-category campaign for the {n_flagged} flagged high spenders | Up to {extra_spend} more spend a year | Everyday share of spend, campaign vs control |
| 5 | Pause the partner balance transfer promotion until underwriting is reviewed | Fewer early delinquencies in new cohorts | Ever 30+ days past due by month on book |

### Headline KPIs

{kpi_table}

Rates are for the month shown; monthly spend, spend per active card and attrition are three-month averages.

![Portfolio KPIs](figures/kpi_trends.png)

## 2. Data and approach

- **Data:** {cards_total} cards over {period}, including {new_cards} cards opened during the period.
  {statements} monthly statements and {spend_rows} rows of spend by merchant category.
- **SQL** ([`cards/sql`](../cards/sql)) computes every KPI, the activation, category and vintage views, the
  12-month value of each card, and the attrition model's features.
- **Python** applies the economics, segments the portfolio, trains the attrition model and picks the retention
  targets. One command, `python -m cards`, rebuilds this report, its figures and `results.json`.

## 3. Where the value is

Cards open at {as_of}, grouped by how they were used over the last 12 months. Contribution is interchange,
interest and fees, minus rewards, funding, servicing and credit losses.

{segment_table}

![Segment value](figures/segment_value.png)

Revolvers carry the portfolio. That makes credit quality (section 7) and revolver retention (section 6) the two
levers that matter most for contribution. The {inactive_cards} inactive cards still cost servicing every month;
they are candidates for reactivation offers or closure.

## 4. Activation of new cards

A card is activated when the customer makes a first purchase in the opening month or the two after it.

{activation_table}

![Activation](figures/activation.png)

Digital activation fell from {digital_offer} to {digital_paused} while the welcome offer was paused, then
recovered when it came back. Other channels averaged {other_channels} and did not move. A card that is never
used carries acquisition cost with no revenue, so the offer pays for itself if it costs less than the value of
the roughly {missed_activations} activations it would have brought.

## 5. Spend growth: merchant categories

Share of each product's spend by merchant category, last 12 months:

{mix_table}

**Everyday spend kept elsewhere.** A card is flagged when it is engaged (spend in at least {min_active_months}
of the last 12 months), spends at least {min_monthly_spend} a month, and puts less than {max_everyday_share}
of that spend on groceries, dining, transport and bills. {n_flagged} cards qualify. Together they spend
{flagged_spend} a month with us, only {flagged_everyday} of it on everyday categories, while similar Travel
Miles customers put {peer_miles} there. Low-usage cards used only for travel look similar on category mix but
fail the activity rule, so they are not flagged.

If a campaign won back a quarter of the everyday spend that similar customers put on their card, these cards
would add about {extra_spend} of spend and {extra_margin} of contribution a year. The contribution is small
because everyday spend earns interchange net of rewards only; the larger benefit is deeper engagement, which
lowers the chance of closure (section 6).

## 6. Retention

### Closures by product

{change_table}

Six months before and after the Travel Miles earn rate cut on 1 Mar 2026.

![Closures by product](figures/attrition_by_product.png)

Closures rose only on the Miles card. The extra closures (about {excess_closures} in six months) came mostly
from high spenders, so the cut trades about {reward_saving} a year of reward savings against about
{lost_value} a year of lost contribution, plus the spend that remaining customers moved elsewhere.

### Attrition model

The model predicts whether an open card will be closed by the customer in the next three months.

- **Training:** {train_rows} card snapshots from Sep 2025, Dec 2025 and Mar 2026 ({train_rate} closed within
  three months).
- **Out-of-time test:** the {test_rows} cards open at Jun 2026, of which {test_closers} closed in Jul to Sep 2026.
- **Result:** gradient boosting reaches AUC {gbm_auc} against {lr_auc} for logistic regression. The riskiest
  10% of cards contain {capture_10} of the closers, {lift_10}x a random pick (logistic regression:
  {lr_capture_10}); the riskiest 20% contain {capture_20}.

![Gains chart](figures/attrition_gains.png)

The strongest drivers, measured by how much AUC drops when each feature is shuffled:

{driver_table}

### Who should get a retention offer

Risk alone is the wrong target. Many of the riskiest cards are low-value, so saving them does not repay the
offer. The expected-value rule offers a card only when

> probability of closing x save rate ({save_rate}) x value at risk > offer cost ({offer_cost})

Back-tested on the Jun 2026 snapshot, using the closures that actually happened:

{strategy_table}

The expected-value rule reaches fewer closers than targeting by risk alone, but they are the valuable ones: net
value {ev_net}, against {risk_net} for the riskiest cards. Applied to the cards open at {as_of}, the rule picks
**{n_target_now} cards** with an expected net value of {ev_now}. The save rate is an assumption, so the campaign
should keep a random holdout to measure it.

## 7. Risk indicator: early delinquency

![Vintage](figures/vintage.png)

The partner channel's 0% balance transfer promotion ({bt_cards} cards, Oct to Dec 2025) brought in customers
who fall behind once the promotional rate ends: {bt_dpd} had been 30+ days past due by month {bt_mob}, against
{other_dpd} for other cards opened Apr to Dec 2025. Revolvers drive contribution, so this cohort adds revenue,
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

{validation_table}

The tests in [`tests/`](../tests) check these findings, the SQL against independent pandas calculations, and
that every number in this report is filled in.

## 10. Assumptions and limitations

{assumption_table}

- The data is simulated. Real portfolios have more noise, missing values, product changes and competitor
  actions that this simulation does not include.
- Contribution is a simplified view: no acquisition cost, capital charge or tax.
- The retention save rate and offer cost are assumptions. A holdout group is needed to measure them.
- The model is trained on three snapshots, which is enough for a demonstration. A production model needs
  monitoring for drift (for example after a product change like the Miles earn rate cut) and regular retraining.
