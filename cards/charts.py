"""Report figures (static PNG, light theme).

Colours come from a validated colour-blind-safe palette. Categorical series use the palette's fixed order
(blue, orange, aqua) and keep their colour in every chart; one quantity per axis; every series is named in
a legend or a direct label, so no reading depends on colour alone.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK_2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, SURFACE, BAND = "#e1e0d9", "#c3c2b7", "#fcfcfb", "#f0efec"
PRODUCT_COLOUR = {"CASHBACK": BLUE, "MILES": ORANGE, "REWARDS": AQUA}

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": INK_2,
    "axes.edgecolor": AXIS, "axes.linewidth": 0.8, "xtick.color": MUTED, "ytick.color": INK_2,
    "xtick.labelsize": 9, "ytick.labelsize": 9, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "savefig.facecolor": SURFACE, "axes.spines.top": False, "axes.spines.right": False,
    "lines.linewidth": 2, "lines.solid_capstyle": "round",
})


def _save(fig, path: Path, title: str, note: str | None = None):
    fig.suptitle(title, x=0.015, y=0.985, ha="left", va="top", fontsize=12, fontweight="bold", color=INK)
    if note:
        fig.text(0.015, 0.012, note, fontsize=8.5, color=MUTED, ha="left", va="bottom")
    fig.tight_layout(rect=(0, 0.05 if note else 0, 1, 0.97))
    fig.savefig(path, dpi=200, metadata={"Software": None})
    plt.close(fig)


def _grid(ax, axis="y"):
    ax.grid(axis=axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def _month_ticks(ax, months, every=3):
    pos = list(range(len(months)))
    ax.set_xticks(pos[::every], [_label(m) for m in months[::every]])


def _label(m: str) -> str:
    import calendar
    return f"{calendar.month_abbr[int(m[5:7])]} {m[2:4]}"


def kpi_trends(trend, change: str, path: Path):
    """Four small multiples, one quantity each."""
    months = list(trend.index)
    x = range(len(months))
    panels = [("active_cards", "Active cards", lambda v: f"{v:,.0f}", None),
              ("spend_per_active", "Spend per active card (SGD)", lambda v: f"{v:,.0f}", None),
              ("attrition_rate", "Customer closures (% of open cards)", lambda v: f"{v:.2%}", 1.0),
              ("dpd30_rate", "30+ days past due (% of open cards)", lambda v: f"{v:.1%}", 1.0)]
    fig, axes = plt.subplots(2, 2, figsize=(9, 5.4))
    for ax, (col, name, fmt, pct) in zip(axes.flat, panels):
        y = trend[col].to_numpy()
        ax.plot(x, y, color=BLUE)
        ax.plot(len(months) - 1, y[-1], "o", color=BLUE, markersize=6, markeredgecolor=SURFACE)
        ax.annotate(fmt(y[-1]), (len(months) - 1, y[-1]), xytext=(6, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=9, color=INK_2)
        ax.set_xlim(-0.5, len(months) + 3)
        ax.set_title(name, loc="left", fontsize=10, color=INK, pad=6)
        if pct:
            ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=1))
        else:
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.set_ylim(0, max(y) * 1.25)
        _month_ticks(ax, months, 6)
        _grid(ax)
        if col == "attrition_rate":
            c = months.index(change)
            ax.axvline(c, color=AXIS, linewidth=1, linestyle=(0, (4, 3)))
            ax.text(c - 0.4, max(y) * 1.18, "Miles earn\nrate cut", ha="right", va="top", fontsize=8, color=INK_2)
    _save(fig, path, "Portfolio KPIs, Oct 2024 to Sep 2026")


def activation(monthly, pause: tuple, path: Path):
    months = list(monthly.index)
    x = range(len(months))
    fig, ax = plt.subplots(figsize=(9, 4.2))
    a, b = months.index(pause[0]), months.index(pause[1])
    ax.axvspan(a - 0.5, b + 0.5, color=BAND, zorder=0)
    ax.text((a + b) / 2, 1.02, "Digital welcome offer paused", ha="center", va="bottom", fontsize=8.5, color=INK_2)
    for col, colour in (("Other channels", BLUE), ("Digital", ORANGE)):
        y = monthly[col].to_numpy()
        ax.plot(x, y, color=colour, marker="o", markersize=4.5, markeredgecolor=SURFACE, label=col)
        ax.annotate(col, (len(months) - 1, y[-1]), xytext=(6, 0), textcoords="offset points", va="center",
                    fontsize=9, color=INK_2)
    ax.legend(loc="lower left", frameon=False, fontsize=9, ncol=2)
    ax.set_ylim(0, 1.08)
    ax.set_xlim(-0.5, len(months) + 1.5)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_ylabel("First purchase within 3 months")
    ax.set_xlabel("Month the card was opened")
    _month_ticks(ax, months, 3)
    _grid(ax)
    _save(fig, path, "Activation of new cards by acquisition channel",
          "Activated = first purchase in the opening month or the two after it. Cohorts up to Jun 2026.")


def attrition_by_product(rates, names: dict, change: str, path: Path):
    smooth = rates.rolling(3, min_periods=3).mean().dropna()
    months = list(smooth.index)
    x = range(len(months))
    fig, ax = plt.subplots(figsize=(9, 4.2))
    c = months.index(change)
    ax.axvline(c, color=AXIS, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(c + 0.2, smooth.max().max() * 1.12, "1 Mar 2026: Travel Miles earn rate cut", ha="left", va="top",
            fontsize=8.5, color=INK_2)
    for prod in ["CASHBACK", "MILES", "REWARDS"]:
        y = smooth[prod].to_numpy()
        ax.plot(x, y, color=PRODUCT_COLOUR[prod], label=names[prod])
        ax.annotate(f"{names[prod]} {y[-1]:.2%}", (len(months) - 1, y[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=9, color=INK_2)
    ax.legend(loc="lower left", frameon=False, fontsize=9, ncol=3)
    ax.set_ylim(0, smooth.max().max() * 1.2)
    ax.set_xlim(-0.5, len(months) + 4)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0, decimals=1))
    ax.set_ylabel("Customer closures per month (% of open cards)")
    _month_ticks(ax, months, 3)
    _grid(ax)
    _save(fig, path, "Card closures by product", "Three-month rolling average of the monthly closure rate.")


def segment_value(seg, path: Path):
    segs = list(seg.index)
    ys = range(len(segs))[::-1]
    fig, ax = plt.subplots(figsize=(9, 4.2))
    h = 0.36
    for y, s in zip(ys, segs):
        for off, col, colour in ((h / 2, "card_share", BLUE), (-h / 2, "margin_share", ORANGE)):
            v = seg.at[s, col]
            ax.barh(y + off, v, height=h, color=colour, edgecolor=SURFACE, linewidth=2)
            ax.text(max(v, 0) + 0.008, y + off, f"{v:.0%}", va="center", fontsize=9, color=INK_2)
    ax.set_yticks(list(ys), segs)
    ax.xaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_xlim(min(0, seg.margin_share.min() * 1.2), max(seg.card_share.max(), seg.margin_share.max()) * 1.15)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=BLUE), plt.Rectangle((0, 0), 1, 1, color=ORANGE)],
              labels=["Share of open cards", "Share of 12-month contribution"], loc="lower right", frameon=False,
              fontsize=9)
    ax.spines["left"].set_visible(False)
    _grid(ax, "x")
    _save(fig, path, "Where the portfolio's value comes from",
          "Cards open at Sep 2026, by behaviour over the last 12 months. Contribution after rewards, funding, "
          "servicing and credit losses.")


def vintage(curves: dict, path: Path):
    fig, ax = plt.subplots(figsize=(9, 4.2))
    for name, colour in (("Other new cards", BLUE), ("Balance transfer promotion", ORANGE)):
        c = curves[name]
        ax.plot(c.index, c.ever_dpd30, color=colour, marker="o", markersize=4.5, markeredgecolor=SURFACE,
                label=name)
        ax.annotate(f"{c.ever_dpd30.iloc[-1]:.1%}", (c.index[-1], c.ever_dpd30.iloc[-1]), xytext=(6, 0),
                    textcoords="offset points", va="center", fontsize=9, color=INK_2)
    ax.axvline(6, color=AXIS, linewidth=1, linestyle=(0, (4, 3)))
    ax.text(6.1, ax.get_ylim()[1] * 0.97, "0% promotion ends", ha="left", va="top", fontsize=8.5, color=INK_2)
    ax.legend(loc="upper left", frameon=False, fontsize=9)
    ax.set_xticks(list(curves["Other new cards"].index))
    ax.set_xlim(0.5, max(curves["Other new cards"].index) + 0.9)
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_xlabel("Months on book")
    ax.set_ylabel("Ever 30+ days past due")
    _grid(ax)
    _save(fig, path, "Early delinquency: balance transfer promotion vs other new cards",
          "Cards opened Apr to Dec 2025. Promotion: partner channel, Oct to Dec 2025.")


def gains(evaluation: dict, path: Path):
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.plot([0, 1], [0, 1], color=MUTED, linewidth=1.2, linestyle=(0, (4, 3)), label="Random")
    for name, colour in (("Gradient boosting", BLUE), ("Logistic regression", ORANGE)):
        g = evaluation[name]["gains"]
        ax.plot(g.share_targeted, g.share_captured, color=colour,
                label=f"{name} (AUC {evaluation[name]['auc']:.2f})")
    best = evaluation["Gradient boosting"]["capture_10"]
    ax.plot(0.10, best, "o", color=BLUE, markersize=7, markeredgecolor=SURFACE)
    ax.annotate(f"Top 10% of cards: {best:.0%} of closers", (0.10, best), xytext=(0.02, 0.9),
                textcoords="data", fontsize=9, color=INK_2,
                arrowprops=dict(arrowstyle="-", color=AXIS, linewidth=1, shrinkA=2, shrinkB=5))
    ax.legend(loc="lower right", frameon=False, fontsize=9)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.xaxis.set_major_formatter(PercentFormatter(1.0))
    ax.yaxis.set_major_formatter(PercentFormatter(1.0))
    ax.set_xlabel("Share of open cards targeted, highest predicted risk first")
    ax.set_ylabel("Share of closers reached")
    _grid(ax, "both")
    _save(fig, path, "Attrition model: closers reached by targeting the riskiest cards",
          "Out-of-time test: cards open at Jun 2026, closures in Jul to Sep 2026. "
          "Trained on Sep 2025, Dec 2025 and Mar 2026 snapshots.")
