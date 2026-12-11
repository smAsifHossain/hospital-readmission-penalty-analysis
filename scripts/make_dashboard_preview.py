"""
make_dashboard_preview.py
-------------------------
Render a static preview of the 4 dashboard pages described in powerbi/page_spec.md, from the
same DuckDB tables Power BI uses. Output: docs/dashboard_preview/page_<n>.png (1600 x 900).

These are previews of the layout and numbers, drawn with matplotlib. The interactive dashboard
itself is built in Power BI Desktop (see powerbi/README.md).

Usage (after scripts/build_database.py):
    python scripts/make_dashboard_preview.py
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm

REPO_ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = REPO_ROOT / "docs" / "dashboard_preview"

BLUE, ORANGE, GREY, LIGHT = "#1f6e8c", "#e0712f", "#9c9c9c", "#eef3f6"
TEXT, TEXT_2, NAVY = "#1b1b1b", "#6b7b86", "#0e2f44"
plt.rcParams.update({
    "font.size": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": TEXT_2, "xtick.color": TEXT_2, "ytick.color": TEXT_2, "axes.labelcolor": TEXT,
})

con = duckdb.connect(str(REPO_ROOT / "data" / "hrrp.duckdb"), read_only=True)
sql = lambda q: con.execute(q).df()  # noqa: E731


def short(name: str) -> str:
    """Readable hospital names for axis labels."""
    s = name.title().replace(" 1", "").replace("Northwestern Medicine ", "NM ").replace("Dupage", "DuPage")
    return s.replace(" Hospital", "").replace(" Medical Center", " MC").replace("University", "Univ.")


def page(title: str, subtitle: str):
    """A 16:9 canvas with the page header and the filter strip."""
    fig = plt.figure(figsize=(16, 9), dpi=100, facecolor="white")
    fig.text(0.03, 0.94, title, fontsize=22, weight="bold", color=NAVY)
    fig.text(0.03, 0.905, subtitle, fontsize=11, color=TEXT_2)
    fig.text(0.97, 0.94, "Fiscal year: FY 2027  ▾", fontsize=11, color=TEXT, ha="right",
             bbox=dict(boxstyle="round,pad=0.4", fc=LIGHT, ec="none"))
    fig.text(0.03, 0.02, "Preview rendered from the project database; the interactive version is built in Power BI. "
             "Dollar figures are estimates (CMS publishes the cut, not dollars).", fontsize=9, color=TEXT_2)
    return fig


def card(fig, x, y, w, h, value, label, color=BLUE):
    ax = fig.add_axes([x, y, w, h]); ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, fc=LIGHT, ec="none"))
    ax.text(0.06, 0.58, value, fontsize=26, weight="bold", color=color, transform=ax.transAxes, va="center")
    ax.text(0.06, 0.2, label, fontsize=10.5, color=TEXT, transform=ax.transAxes, va="center")


def hbar(ax, labels, values, highlight_top=0, fmt="${:,.0f}K", color=BLUE):
    colors = [color] * len(values)
    order = np.argsort(values)
    labels, values = np.array(labels)[order], np.array(values)[order]
    colors = [ORANGE if i >= len(values) - highlight_top else color for i in range(len(values))]
    bars = ax.barh(labels, values, color=colors, height=0.62)
    for b, v in zip(bars, values):
        ax.text(b.get_width() + values.max() * 0.01, b.get_y() + b.get_height() / 2, fmt.format(v),
                va="center", fontsize=9.5, color=TEXT)
    ax.set_xlim(0, values.max() * 1.18)
    ax.xaxis.set_visible(False); ax.spines["bottom"].set_visible(False)


def page1():
    fig = page("Executive summary", "What are readmission penalties costing our 8 hospitals?")
    t = sql("""SELECT fiscal_year, sum(est_penalty_usd) usd, avg(payment_reduction_rate) cut, count(*) n,
                      sum(is_penalized::INT) pen
               FROM fact_penalty JOIN dim_hospital USING (ccn) WHERE is_our_system GROUP BY 1""").set_index("fiscal_year")
    chi = sql("""SELECT avg(payment_reduction_rate) FROM fact_penalty JOIN dim_hospital USING (ccn)
                 WHERE fiscal_year = 2027 AND is_chicago_metro""").iloc[0, 0]
    card(fig, 0.03, 0.73, 0.22, 0.13, f"${t.usd[2027] / 1e6:.2f}M", "Estimated annual penalty")
    card(fig, 0.27, 0.73, 0.22, 0.13, f"{int(t.pen[2027])} of {int(t.n[2027])}", "Hospitals penalized")
    card(fig, 0.51, 0.73, 0.22, 0.13, f"{100 * t.cut[2027]:.2f}%", f"Average cut (Chicago metro {100 * chi:.2f}%)", ORANGE)
    card(fig, 0.75, 0.73, 0.22, 0.13, f"−${(t.usd[2026] - t.usd[2027]) / 1e6:.2f}M", "vs FY 2026")
    c = sql("""SELECT c.condition_name, sum(f.est_penalty_usd) / 1e3 k FROM fact_readmission f
               JOIN dim_condition c USING (condition_code) JOIN dim_hospital d USING (ccn)
               WHERE d.is_our_system AND f.fiscal_year = 2027 GROUP BY 1""")
    ax = fig.add_axes([0.16, 0.1, 0.32, 0.53])
    hbar(ax, c.condition_name, c.k, highlight_top=2)
    ax.set_title("Pneumonia and bypass surgery are two-thirds of our penalty", loc="left", fontsize=13, color=TEXT, x=-0.38)
    h = sql("""SELECT hospital_name, est_penalty_usd / 1e3 k FROM fact_penalty JOIN dim_hospital USING (ccn)
               WHERE is_our_system AND fiscal_year = 2027""")
    ax = fig.add_axes([0.67, 0.1, 0.28, 0.53])
    hbar(ax, [short(n) for n in h.hospital_name], h.k, highlight_top=1)
    ax.set_title("Good Shepherd has the largest penalty", loc="left", fontsize=13, color=TEXT, x=-0.5)
    return fig


def page2():
    fig = page("Condition drill-down", "Where exactly do we fall short of similar hospitals?")
    m = sql("""SELECT d.hospital_name, c.condition_name, c.sort_order, f.err_gap_vs_peers, f.is_eligible
               FROM fact_readmission f JOIN dim_condition c USING (condition_code) JOIN dim_hospital d USING (ccn)
               WHERE d.is_our_system AND f.fiscal_year = 2027""")
    m.loc[~m.is_eligible.fillna(False), "err_gap_vs_peers"] = np.nan  # under 25 discharges: not scored
    order = m.drop_duplicates("condition_name").sort_values("sort_order").condition_name
    piv = m.pivot(index="hospital_name", columns="condition_name", values="err_gap_vs_peers")[list(order)]
    piv.columns = ["Heart attack", "Heart failure", "Pneumonia", "COPD", "CABG", "Hip/knee"]
    ax = fig.add_axes([0.17, 0.1, 0.38, 0.66])
    cmap = LinearSegmentedColormap.from_list("gap", [BLUE, "#ffffff", ORANGE])
    lim = np.nanmax(np.abs(piv.values))
    ax.imshow(piv.values, cmap=cmap, norm=TwoSlopeNorm(0, -lim, lim), aspect="auto")
    ax.set_xticks(range(piv.shape[1])); ax.set_xticklabels(piv.columns)
    ax.xaxis.tick_top(); ax.tick_params(length=0)
    ax.set_yticks(range(piv.shape[0])); ax.set_yticklabels([short(n) for n in piv.index])
    for (i, j), v in np.ndenumerate(piv.values):
        ax.text(j, i, "n<25" if np.isnan(v) else f"{v:+.3f}", ha="center", va="center", fontsize=9,
                color=TEXT_2 if np.isnan(v) else ("white" if abs(v) > 0.6 * lim else TEXT))
    ax.set_title("Gap to peer median (orange = more readmissions than similar hospitals)", loc="left",
                 fontsize=13, color=TEXT, x=-0.4, pad=28)
    for s in ax.spines.values(): s.set_visible(False)
    b = sql("""SELECT c.condition_name, c.sort_order,
                      avg(f.is_penalized::INT) FILTER (WHERE d.is_our_system AND f.is_eligible) ours,
                      avg(f.is_penalized::INT) FILTER (WHERE f.is_eligible) us
               FROM fact_readmission f JOIN dim_condition c USING (condition_code) JOIN dim_hospital d USING (ccn)
               WHERE f.fiscal_year = 2027 GROUP BY 1, 2 ORDER BY 2 DESC""")
    ax = fig.add_axes([0.7, 0.12, 0.27, 0.68])
    y = np.arange(len(b))
    ax.barh(y + 0.2, 100 * b.ours, 0.38, color=BLUE, label="Our system")
    ax.barh(y - 0.2, 100 * b.us, 0.38, color=GREY, label="US")
    ax.axvline(50, color=TEXT, lw=1, ls="--"); ax.text(51, len(b) - 0.4, "peer median ≈ 50%", fontsize=9, color=TEXT_2)
    ax.set_yticks(y); ax.set_yticklabels([n.split(" (")[0] for n in b.condition_name])
    ax.set_xlabel("% of eligible hospitals flagged"); ax.legend(frameon=False, loc="lower right")
    ax.set_title("We are flagged more often on pneumonia, COPD and CABG", loc="left", fontsize=13, color=TEXT, x=-0.3)
    return fig


def page3():
    fig = page("Peer benchmark", "How do we compare, and what goes with low penalties?")
    bm = sql("""SELECT 'Our system' k, avg(payment_reduction_rate) v FROM fact_penalty JOIN dim_hospital USING (ccn)
                  WHERE fiscal_year = 2027 AND is_our_system
                UNION ALL SELECT 'Chicago metro', avg(payment_reduction_rate) FROM fact_penalty JOIN dim_hospital USING (ccn)
                  WHERE fiscal_year = 2027 AND is_chicago_metro
                UNION ALL SELECT 'Illinois', avg(payment_reduction_rate) FROM fact_penalty JOIN dim_hospital USING (ccn)
                  WHERE fiscal_year = 2027 AND is_illinois
                UNION ALL SELECT 'US', avg(payment_reduction_rate) FROM fact_penalty WHERE fiscal_year = 2027""")
    for i, r in bm.iterrows():
        card(fig, 0.03 + i * 0.24, 0.73, 0.22, 0.13, f"{100 * r.v:.2f}%", f"Average cut: {r.k}", ORANGE if i == 0 else BLUE)
    s = sql("""SELECT d.overall_star_rating star, 100 * p.payment_reduction_rate cut, d.is_our_system ours
               FROM fact_penalty p JOIN dim_hospital d USING (ccn)
               WHERE p.fiscal_year = 2027 AND d.is_chicago_metro AND d.overall_star_rating IS NOT NULL""")
    rng = np.random.default_rng(0)  # small horizontal jitter so overlapping hospitals stay visible
    ax = fig.add_axes([0.06, 0.1, 0.4, 0.53])
    for ours, color, size, label in [(False, GREY, 40, "Other Chicago-metro hospitals"), (True, BLUE, 80, "Our system")]:
        d = s[s.ours == ours]
        ax.scatter(d.star + rng.uniform(-0.15, 0.15, len(d)), d.cut, s=size, color=color, alpha=0.85,
                   edgecolor="white", linewidth=1, label=label)
    ax.set_xticks([1, 2, 3, 4, 5]); ax.set_xlabel("CMS overall star rating"); ax.set_ylabel("FY 2027 cut (%)")
    ax.legend(frameon=False)
    ax.set_title("Chicago metro hospitals: star rating vs FY 2027 cut", loc="left", fontsize=13, color=TEXT)
    st = sql("""SELECT d.overall_star_rating star, 100 * avg(p.payment_reduction_rate) cut
                FROM fact_penalty p JOIN dim_hospital d USING (ccn)
                WHERE p.fiscal_year = 2027 AND d.overall_star_rating IS NOT NULL GROUP BY 1 ORDER BY 1""")
    ax = fig.add_axes([0.56, 0.1, 0.4, 0.53])
    bars = ax.bar(st.star.astype(str) + "★", st.cut, color=BLUE, width=0.6)
    for b, v in zip(bars, st.cut):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.01, f"{v:.2f}%", ha="center", fontsize=10, color=TEXT)
    ax.yaxis.set_visible(False); ax.spines["left"].set_visible(False)
    ax.set_title("US: each extra star ≈ 0.12 points smaller cut (regression)", loc="left", fontsize=13, color=TEXT)
    return fig


def page4():
    fig = page("What-if scenario", "What is cutting excess readmissions in pneumonia and bypass surgery worth?")
    ax = fig.add_axes([0.03, 0.12, 0.2, 0.74]); ax.axis("off")
    ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, fc=LIGHT, ec="none"))
    ax.text(0.08, 0.92, "Excess cut %", fontsize=12, weight="bold", color=TEXT, transform=ax.transAxes)
    ax.plot([0.08, 0.92], [0.84, 0.84], color=GREY, lw=3, transform=ax.transAxes)
    ax.plot([0.08, 0.245], [0.84, 0.84], color=BLUE, lw=3, transform=ax.transAxes)
    ax.scatter([0.245], [0.84], s=120, color=BLUE, transform=ax.transAxes, zorder=3)
    ax.text(0.08, 0.77, "10%   (0% to 50%)", fontsize=10, color=TEXT_2, transform=ax.transAxes)
    ax.text(0.08, 0.64, "Conditions to improve", fontsize=12, weight="bold", color=TEXT, transform=ax.transAxes)
    for i, (c, on) in enumerate([("Pneumonia", 1), ("Bypass surgery", 1), ("Heart failure", 0), ("Hip/knee", 0),
                                 ("COPD", 0), ("Heart attack", 0)]):
        ax.text(0.08, 0.56 - i * 0.075, ("■ " if on else "□ ") + c, fontsize=11, color=BLUE if on else TEXT_2,
                transform=ax.transAxes)
    sc = sql("""WITH s AS (SELECT unnest([0.0, 0.1, 0.25, 0.5]) r),
                h AS (SELECT s.r, f.ccn, sum(f.penalty_rate_uncapped * CASE WHEN f.condition_code IN ('PN', 'CABG')
                             THEN 1 - s.r ELSE 1 END) u
                      FROM fact_readmission f JOIN dim_hospital d USING (ccn) CROSS JOIN s
                      WHERE d.is_our_system AND f.fiscal_year = 2027 GROUP BY 1, 2)
                SELECT h.r, d.hospital_name, m.est_base_operating_payment_usd * least(0.03, h.u) usd
                FROM h JOIN fact_medicare_payments m USING (ccn) JOIN dim_hospital d USING (ccn)""")
    base = sc[sc.r == 0].set_index("hospital_name").usd
    at10 = sc[sc.r == 0.1].set_index("hospital_name").usd
    rec = (base - at10)
    card(fig, 0.26, 0.73, 0.22, 0.13, f"${base.sum() / 1e6:.2f}M", "Baseline penalty (formula)")
    card(fig, 0.50, 0.73, 0.22, 0.13, f"${at10.sum() / 1e6:.2f}M", "Scenario penalty")
    card(fig, 0.74, 0.73, 0.23, 0.13, f"${rec.sum() / 1e3:,.0f}K", "Recovered per year at 10%", ORANGE)
    ax = fig.add_axes([0.4, 0.12, 0.55, 0.52])
    rec = rec[rec > 0]
    hbar(ax, [short(n) for n in rec.index], rec.values / 1e3, highlight_top=1)
    ax.set_title("Where the savings land (10% cut, pneumonia + bypass surgery)", loc="left", fontsize=13, color=TEXT, x=-0.25)
    fig.text(0.26, 0.06, "Assumptions: peer medians, payment weights and neutrality modifier held at FY 2027 values; "
             "2024 payments with add-ons removed.", fontsize=9.5, color=TEXT_2)
    return fig


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for i, build in enumerate([page1, page2, page3, page4], start=1):
        fig = build()
        fig.savefig(OUT_DIR / f"page_{i}.png", dpi=100)
        plt.close(fig)
        print(f"  docs/dashboard_preview/page_{i}.png")


if __name__ == "__main__":
    main()
