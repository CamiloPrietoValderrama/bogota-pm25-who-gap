"""10 — Graphical abstract for Environment International (landscape, >= 1328 px wide, readable at 13 cm).
Left: deaths attributable to PM2.5 above each counterfactual. Right: age-standardised attributable
death rate (vs 5 µg/m³) by UPZ."""
import _bootstrap  # noqa: F401
import pandas as pd, geopandas as gpd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from bogota_pm25.common import CFG, path

plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans"})
T = path("tables")
O = path("figures")
d = gpd.read_file(path("processed") / "upz_final.gpkg")
t = pd.read_csv(T / "hia_totals.csv").set_index("counterfactual").loc[CFG["hia"]["counterfactuals"]]
q = pd.read_csv(T / "deprivation_quintiles.csv")

fig = plt.figure(figsize=(13 / 2.54 * 2, 13 / 2.54))  # 26 x 13 cm
gs = fig.add_gridspec(1, 2, width_ratios=[1.35, 1], wspace=0.08)

# Left: burden by counterfactual
ax = fig.add_subplot(gs[0])
lab = ["25 µg/m³\nColombia now\n(5× WHO)", "15 µg/m³\nColombia 2030\n(3× WHO)", "10 µg/m³\nWHO IT-4\n(≈ US, EU)", "5 µg/m³\nWHO\nguideline"]
cols = ["#bdbdbd", "#f1948a", "#cd6155", "#922b21"]
ax.bar(range(4), t.AN_central, color=cols, width=0.62,
       yerr=[t.AN_central - t.AN_low, t.AN_high - t.AN_central], capsize=3, error_kw={"lw": 0.8, "color": "#444"})
for i, (v, hi) in enumerate(zip(t.AN_central, t.AN_high)):
    ax.text(i, max(hi, 30) + 70, "≈0" if v < 1 else f"{v:,.0f}", ha="center", fontsize=10, fontweight="bold")
ax.set_xticks(range(4), lab, fontsize=8.5)
ax.set_ylabel("Deaths per year attributable to PM$_{2.5}$\nabove each concentration (adults ≥30 y)")
ax.set_ylim(0, 3500)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", color="#e5e5e5", lw=0.6); ax.set_axisbelow(True)
ax.annotate("", xy=(3, 3200), xytext=(0, 3200), arrowprops=dict(arrowstyle="<->", color="#222", lw=1))
ax.text(1.5, 3270, f"≈{round(t.AN_central.loc[5] - t.AN_central.loc[25], -1):,.0f} deaths/year left unaddressed by the national standard",
        ha="center", fontsize=9)
ax.set_title("Bogotá 2021–2025: mean PM$_{2.5}$ 15.6 µg/m³;\nevery resident above the WHO guideline", fontsize=9.5, loc="left")

# Right: map of age-standardised rate
ax = fig.add_subplot(gs[1])
d.plot(ax=ax, column="rate_AN_cf5_std", cmap="Reds", edgecolor="white", lw=0.25, legend=True,
       legend_kwds={"shrink": 0.6, "label": "Attributable deaths per 100,000\n(age-standardised, vs 5 µg/m³)"})
ax.set_axis_off()
r1, r_rest = q.rate_AN_cf5_std.iloc[0], q.rate_AN_cf5_std.iloc[1:]
ax.set_title(f"Burden concentrated in the south-west\n"
             f"Least deprived fifth: {r1:.0f}; other fifths: {r_rest.min():.0f}–{r_rest.max():.0f} per 100,000",
             fontsize=9.5, loc="left")

fig.savefig(O / "Graphical_abstract.png", dpi=300, bbox_inches="tight")
fig.savefig(O / "Graphical_abstract.pdf", bbox_inches="tight")
print("saved")
