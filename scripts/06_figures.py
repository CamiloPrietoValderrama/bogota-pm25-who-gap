"""06 — Publication figures (English, 300 dpi). Captions are in docs/figure_captions.md;
figures carry no embedded titles, as most journals require."""
import _bootstrap  # noqa: F401
import numpy as np, pandas as pd, geopandas as gpd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from bogota_pm25.common import CFG, STATIONS, load_upz, path

plt.rcParams.update({"font.size": 8, "font.family": "DejaVu Sans"})
O = path("figures")
T = path("tables")
H = CFG["hia"]
d = gpd.read_file(path("processed") / "upz_final.gpkg")
upz = load_upz()
st = pd.read_csv(T / "station_pm25_window.csv")
NAME = dict(zip(STATIONS.column, STATIONS.name))
SRC = "Data: RMCAB/SDA (PM$_{2.5}$), SDP population projections and socio-economic strata, SDS mortality, DADEP public space."
VMIN, VMAX = 10, 33


def save(fig, name):
    fig.savefig(O / f"{name}.png", dpi=300, bbox_inches="tight")
    fig.savefig(O / f"{name}.pdf", bbox_inches="tight")
    plt.close(fig)


def scalebar(ax, km=5):
    x0, x1 = ax.get_xlim(); y0, y1 = ax.get_ylim()
    x, y = x0 + 0.05 * (x1 - x0), y0 + 0.04 * (y1 - y0)
    ax.plot([x, x + km * 1000], [y, y], color="k", lw=2)
    ax.text(x + km * 500, y + 0.01 * (y1 - y0), f"{km} km", ha="center", fontsize=7)
    ax.annotate("N", xy=(x1 - 0.06 * (x1 - x0), y1 - 0.04 * (y1 - y0)),
                xytext=(x1 - 0.06 * (x1 - x0), y1 - 0.10 * (y1 - y0)),
                arrowprops=dict(arrowstyle="-|>", color="k"), ha="center", fontsize=8, fontweight="bold")


def mapfig():
    fig, ax = plt.subplots(figsize=(6.5, 8.5))
    ax.set_axis_off()
    return fig, ax


# Fig 1 — study area and stations
fig, ax = mapfig()
upz.plot(ax=ax, color="#eef0f2", edgecolor="#999", lw=0.3)
sc = ax.scatter(st.X, st.Y, c=st.pm25, cmap="YlOrRd", vmin=VMIN, vmax=VMAX, s=60, edgecolor="k", zorder=3)
for _, r in st.iterrows():
    lab = r.code + ("*" if r.n_valid_years < 5 else "")
    ax.annotate(lab, (r.X, r.Y), xytext=(5, 3), textcoords="offset points", fontsize=7)
fig.colorbar(sc, ax=ax, shrink=0.45).set_label("Mean PM$_{2.5}$ 2021–2025 (µg/m³)")
fig.text(0.02, 0.03, "* fewer than 5 valid years in 2021–2025", fontsize=6.5, color="#555")
scalebar(ax); save(fig, "Fig1_study_area_stations")

# Fig 2 — kriged surface
g = pd.read_csv(path("processed") / "pm25_grid.csv")
xs, ys = np.sort(g.x.unique()), np.sort(g.y.unique())
Zg = g.pivot(index="y", columns="x", values="pm25").reindex(index=ys, columns=xs).values
inside = g.assign(i=g.upz_code.notna()).pivot(index="y", columns="x", values="i").reindex(index=ys, columns=xs).values.astype(bool)
cv = pd.read_csv(T / "kriging_cv.csv")
sel = cv[cv.selected].iloc[0]
fig, ax = mapfig()
im = ax.imshow(np.ma.masked_where(~inside, Zg), origin="lower", extent=[xs[0], xs[-1], ys[0], ys[-1]],
               cmap="YlOrRd", vmin=VMIN, vmax=VMAX)
upz.boundary.plot(ax=ax, color="#555", lw=0.25)
ax.scatter(st.X, st.Y, c="k", s=12, zorder=3)
for _, r in st.iterrows():
    ax.annotate(f"{r.code} {r.pm25:.1f}", (r.X, r.Y), xytext=(3, 2), textcoords="offset points", fontsize=6)
fig.colorbar(im, ax=ax, shrink=0.45).set_label("PM$_{2.5}$ (µg/m³)")
fig.text(0.02, 0.03, f"Leave-one-station-out RMSE = {sel.rmse:.1f} µg/m³ ({sel.rmse_excl_CSE:.1f} excluding CSE)", fontsize=6.5, color="#555")
scalebar(ax); save(fig, "Fig2_kriging_PM25_2021_2025")

# Fig 3 — daily exceedance asymmetry
e = pd.read_csv(T / "daily_exceedance_window.csv", index_col=0).sort_values("pct_gt_15")
e.index = e.index.map(NAME)
fig, ax = plt.subplots(figsize=(7, 5.8)); yy = np.arange(len(e))
ax.barh(yy, e.pct_gt_15, color="#f5b7b1", label="> 15 µg/m³ (WHO 2021 24-h AQG)")
ax.barh(yy, e.pct_gt_37, color="#922b21", label="> 37 µg/m³ (Colombian 24-h standard)")
ax.set_yticks(yy); ax.set_yticklabels(e.index); ax.set_xlabel("Share of valid days, 2021–2025 (%)"); ax.set_xlim(0, 108)
for i, (a, b) in enumerate(zip(e.pct_gt_15, e.pct_gt_37)):
    ax.text(a + 1, i, f"{a:.0f}% | {b:.1f}%", va="center", fontsize=6.5)
ax.legend(frameon=False, loc="lower right"); ax.spines[["top", "right"]].set_visible(False)
save(fig, "Fig3_daily_exceedance_asymmetry")

# Fig 4 — attributable mortality rate
fig, ax = mapfig()
d.plot(ax=ax, column="rate_AN_cf5_std", cmap="Reds", legend=True, edgecolor="white", lw=0.3,
       legend_kwds={"shrink": 0.45, "label": "Age-standardised attributable deaths per 100,000 adults ≥30 y"})
fig.text(0.02, 0.03, SRC, fontsize=6, color="#555"); scalebar(ax); save(fig, "Fig4_attributable_mortality_UPZ")

# Fig 5 — vulnerability index
fig, ax = mapfig()
d.plot(ax=ax, column="vuln_index", cmap="RdPu", legend=True, edgecolor="white", lw=0.3,
       legend_kwds={"shrink": 0.45, "label": "Vulnerability index (mean z-score)"})
for _, r in d.nsmallest(8, "vuln_rank").iterrows():
    p = r.geometry.representative_point(); ax.text(p.x, p.y, str(r.upz_name).title(), fontsize=5.5, ha="center")
fig.text(0.02, 0.03, SRC, fontsize=6, color="#555"); scalebar(ax); save(fig, "Fig5_vulnerability_index_UPZ")

# Fig 6 — bivariate exposure × deprivation
L = d.copy()
L["e"] = pd.qcut(L.pm25, 3, labels=[0, 1, 2]).astype(int)
L["s"] = pd.qcut(-L.estrato_mean, 3, labels=[0, 1, 2]).astype(int)   # deprivation: lower mean stratum
biv = [["#e8e8e8", "#e4acac", "#c85a5a"], ["#b0d5df", "#ad9ea5", "#985356"], ["#64acbe", "#627f8c", "#574249"]]
fig, ax = mapfig()
L.plot(ax=ax, color=[biv[s][e] for s, e in zip(L.s, L.e)], edgecolor="white", lw=0.3)
ia = fig.add_axes([0.13, 0.66, 0.15, 0.15])
for s in range(3):
    for e_ in range(3):
        ia.add_patch(plt.Rectangle((e_, s), 1, 1, color=biv[s][e_]))
ia.set_xlim(0, 3); ia.set_ylim(0, 3); ia.set_xticks([]); ia.set_yticks([])
ia.set_xlabel("PM$_{2.5}$ →", fontsize=7); ia.set_ylabel("Deprivation →", fontsize=7)
for sp in ia.spines.values(): sp.set_visible(False)
scalebar(ax); save(fig, "Fig6_bivariate_exposure_deprivation")

# Fig 7 — burden by counterfactual
t = pd.read_csv(T / "hia_totals.csv").set_index("counterfactual").loc[H["counterfactuals"]]
lab = ["National now\n= WHO IT-2 (25 µg/m³)", "National 2030\n= WHO IT-3 (15)", "WHO IT-4\n(10)", "WHO AQG\n(5)"]
fig, ax = plt.subplots(figsize=(6, 4))
ax.bar(lab, t.AN_central, color=["#bbb", "#f1948a", "#cd6155", "#922b21"],
       yerr=[t.AN_central - t.AN_low, t.AN_high - t.AN_central], capsize=4)
for i, (v, hi) in enumerate(zip(t.AN_central, t.AN_high)):
    ax.text(i, hi + 60, f"{v:,.0f}", ha="center")
ax.set_ylabel("Attributable natural deaths ≥30 y per year"); ax.spines[["top", "right"]].set_visible(False)
save(fig, "Fig7_burden_by_counterfactual")

# Fig 8 — station trends
r = pd.read_csv(T / "station_annual_2019_2025.csv"); r = r[(r.pollutant == "PM25") & r.valid_year]
HL = {"Carvajal - Sevillana": "#922b21", "Kennedy": "#e67e22", "Ciudad Bolivar": "#8e44ad", "Usaquen": "#2e86c1"}
fig, ax = plt.subplots(figsize=(7, 4.5))
for s, gg in r.groupby("station"):
    gg = gg.set_index("year").reindex(range(CFG["period"]["record_start"], CFG["period"]["record_end"] + 1)).reset_index()
    ax.plot(gg.year, gg["mean"], marker="o", ms=3, lw=1.6 if s in HL else 0.6, color=HL.get(s, "#bbb"),
            label=NAME[s] if s in HL else None)
ax.axhline(25, ls="--", color="k", lw=1); ax.text(2019, 25.6, "National annual standard (25)", fontsize=7)
ax.axhline(5, ls="--", color="#2e86c1", lw=1); ax.text(2019, 5.6, "WHO AQG (5)", fontsize=7, color="#2e86c1")
ax.set_ylim(0, 40); ax.set_ylabel("Annual mean PM$_{2.5}$ (µg/m³)")
ax.legend(frameon=False, fontsize=7, ncol=2); ax.spines[["top", "right"]].set_visible(False)
save(fig, "Fig8_station_trends")
# Fig 9 — population exposure by socio-economic stratum (block level)
b = pd.read_csv(path("blocks_processed")); b = b[b.upz_code.isin(d.upz_code)]
ppu = d.set_index("upz_code")["pop"] / b.groupby("upz_code").units.sum()
long = pd.concat([pd.DataFrame({"estrato": k, "pop": b[f"units_e{k}"] * b.upz_code.map(ppu), "pm25": b.pm25})
                  for k in range(1, 7)])
bands = [0, 10, 15, 20, 25, 99]
blab = ["<10", "10–15", "15–20", "20–25", "≥25"]
long["band"] = pd.cut(long.pm25, bands, right=False, labels=blab)
sh = long.pivot_table(index="estrato", columns="band", values="pop", aggfunc="sum", observed=False).fillna(0)
popk = sh.sum(1); sh = 100 * sh.div(popk, axis=0)
cols = ["#d4e6f1", "#f5cba7", "#e59866", "#cd6155", "#78281f"]
keep = [i for i, c in enumerate(blab) if sh[c].sum() > 0]      # drop empty bands
blab, cols = [blab[i] for i in keep], [cols[i] for i in keep]
fig, ax = plt.subplots(figsize=(7, 3.6))
left = np.zeros(len(sh))
ylab = [f"Stratum {k}  ({popk[k]/1e6:.2f} M)" for k in sh.index]
for c, col in zip(blab, cols):
    ax.barh(ylab, sh[c], left=left, color=col, label=f"{c} µg/m³", edgecolor="white", lw=0.5)
    left += sh[c].values
ax.invert_yaxis(); ax.set_xlim(0, 100); ax.set_xlabel("% of residents (block-level 2021–2025 mean PM$_{2.5}$)")
ax.legend(ncol=5, frameon=False, fontsize=7, loc="lower center", bbox_to_anchor=(0.45, 1.0))
ax.spines[["top", "right"]].set_visible(False)
save(fig, "Fig9_exposure_by_stratum")
# Fig 10 — ordinary kriging vs satellite product vs hybrid
hg = pd.read_csv(path("processed") / "hybrid_grid.csv")
hc = pd.read_csv(T / "hybrid_cv.csv")
hsel = hc[hc.selected].iloc[0]; hok = hc.iloc[0]; hsat = hc[hc.model.str.startswith("Satellite")].iloc[0]
g0 = CFG["exposure"]["grid_m"]
ext = [hg.x.min() - g0 / 2, hg.x.max() + g0 / 2, hg.y.min() - g0 / 2, hg.y.max() + g0 / 2]
ix = ((hg.x - hg.x.min()) / g0).round().astype(int); iy = ((hg.y - hg.y.min()) / g0).round().astype(int)
def img(col):
    a = np.full((iy.max() + 1, ix.max() + 1), np.nan); a[iy, ix] = hg[col]; return a
hg["diff"] = hg.pm25_hybrid - hg.pm25_ok
fig, axs = plt.subplots(1, 4, figsize=(13, 5.2))
panels = [("pm25_ok", f"(a) Ordinary kriging (main)\nLOSO RMSE {hok.RMSE:.2f}, MAE {hok.MAE:.2f}"),
          ("sat_pm25", f"(b) SatPM V6.GL.03, as published\nLOSO RMSE {hsat.RMSE:.2f}, MAE {hsat.MAE:.2f}"),
          ("pm25_hybrid", f"(c) Hybrid: SatPM + kriged station residual\nLOSO RMSE {hsel.RMSE:.2f}, MAE {hsel.MAE:.2f}"),
          ("diff", "(d) Hybrid − ordinary kriging")]
for ax, (col, lab) in zip(axs, panels):
    ax.set_axis_off()
    if col == "diff":
        im2 = ax.imshow(img(col), extent=ext, origin="lower", cmap="RdBu_r", vmin=-8, vmax=8)
    else:
        im = ax.imshow(img(col), extent=ext, origin="lower", cmap="YlOrRd", vmin=VMIN, vmax=26)
    upz.boundary.plot(ax=ax, color="#555", lw=0.15)
    ax.scatter(st.X, st.Y, s=10, c="k", marker="^")
    ax.text(0.02, 1.0, lab, transform=ax.transAxes, fontsize=7.5, va="bottom")
scalebar(axs[0])
c1 = fig.colorbar(im, ax=axs[:3], orientation="horizontal", fraction=0.04, pad=0.02, shrink=0.6)
c1.set_label("Mean PM$_{2.5}$ 2021–2025 (µg/m³; SatPM 2021–2024)")
c2 = fig.colorbar(im2, ax=axs[3], orientation="horizontal", fraction=0.04, pad=0.02)
c2.set_label("Difference (µg/m³)")
save(fig, "Fig10_hybrid_satellite_comparison")
print(sorted(p.name for p in O.iterdir()))
