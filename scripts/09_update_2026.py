"""09 — Supplementary update with the most recent data (2026, incomplete year).

Not part of the main analysis: 2026 is a partial year, and the annual standard needs full years.
To avoid seasonal bias, every comparison uses the same calendar months in both periods
(months of 2026 with data in the file vs the same months of 2021–2025).

  1. Station completeness and mean, same months, 2021–2025 vs 2026 (valid days: ≥ 18 hours; a
     station-period counts if ≥ 75 % of its days are valid).
  2. Ordinary-kriging surface of the 2026 station means (variogram from 03), UPZ unit-weighted
     means, and attributable deaths with the same baseline (D0) as the main analysis.

Outputs
  results/tables/update_2026_stations.csv
  results/tables/update_2026_summary.csv
  results/figures/FigS1_update_2026.png/.pdf
"""
import _bootstrap  # noqa: F401
import numpy as np, pandas as pd, geopandas as gpd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pykrige.ok import OrdinaryKriging
from bogota_pm25.common import CFG, STATIONS, path, station_points, wmean

C, H = CFG["completeness"], CFG["hia"]


def hourly(f):
    d = pd.read_csv(f)
    lab = d["fecha_hora"]
    t = pd.to_datetime(lab.str.replace(" 24:00", " 00:00"), format="%d-%m-%Y %H:%M")
    t = t.where(~lab.str.contains(" 24:00"), t + pd.Timedelta(days=1))
    d.index = t - pd.Timedelta(hours=1)
    return d.drop(columns="fecha_hora").apply(pd.to_numeric, errors="coerce")


def daily(h, start, end):
    h = h.reindex(pd.date_range(start, end, freq="h"))
    return h.resample("D").mean().where(h.resample("D").count() >= C["min_hours_per_day"])


h26 = hourly(path("pm25_hourly_2026"))
last = h26.dropna(how="all").index.max()
end = (last.normalize() - pd.Timedelta(hours=1)) if last.hour < 23 else last   # last complete day
end = pd.Timestamp(end.date()) + pd.Timedelta(hours=23)
d26 = daily(h26, "2026-01-01", end)
months = sorted(set(d26.index.month))
md = (end.month, end.day)
print(f"2026 data: 2026-01-01 to {end.date()} ({len(d26)} days)")

dmain = pd.read_csv(path("processed") / "PM25_daily.csv", index_col=0, parse_dates=True)
dmain = dmain[dmain.index.year.isin(range(CFG["period"]["window_start"], CFG["period"]["window_end"] + 1))]
same = dmain[(dmain.index.month < end.month) | ((dmain.index.month == end.month) & (dmain.index.day <= end.day))]

rows = []
for s in STATIONS.column:
    a = same[s] if s in same else pd.Series(dtype=float)
    b = d26[s] if s in d26 else pd.Series(dtype=float)
    # main period: mean of per-year means over the same months, years with ≥ 75 % valid days
    yr = a.groupby(a.index.year).agg(["mean", "count", "size"])
    okyr = yr[100 * yr["count"] / yr["size"] >= C["min_pct_days_per_year"]]
    rows.append({"station": s, "code": STATIONS.set_index("column").code[s],
                 "pm25_2021_2025_same_months": okyr["mean"].mean(), "n_valid_years": len(okyr),
                 "pct_valid_days_2026": 100 * b.notna().mean() if len(b) else 0.0, "pm25_2026": b.mean(),
                 "days_gt_15_2026": int((b > 15).sum()), "days_gt_37_2026": int((b > 37).sum())})
t = pd.DataFrame(rows)
t["valid_2026"] = t.pct_valid_days_2026 >= C["min_pct_days_per_year"]
t["change"] = t.pm25_2026 - t.pm25_2021_2025_same_months
t.round(3).to_csv(path("tables") / "update_2026_stations.csv", index=False)
print(t.round(2).to_string(index=False))

# Kriging of 2026 station means (valid stations only), same variogram as the main model
cv = pd.read_csv(path("tables") / "kriging_cv.csv"); sel = cv[cv.selected].iloc[0]
R = float(sel.parameters.split(";")[0].split("=")[1]); N = float(sel.parameters.split(";")[1].split("=")[1])
sp = station_points().drop(columns="geometry").merge(t, left_on="column", right_on="station")
v26, v0 = sp[sp.valid_2026], sp[sp.n_valid_years > 0]
blk = pd.read_csv(path("blocks_processed"))
d = gpd.read_file(path("processed") / "upz_final.gpkg")
blk = blk[blk.upz_code.isin(d.upz_code)]


def krige(s, col):
    v = np.var(s[col], ddof=1)
    k = OrdinaryKriging(s.X.values, s.Y.values, s[col].values, variogram_model="exponential",
                        variogram_parameters={"sill": v, "range": R, "nugget": v * N})
    z = np.asarray(k.execute("points", blk.x.values, blk.y.values)[0])
    return (pd.Series(z * blk.units.values).groupby(blk.upz_code.values).sum() / blk.groupby("upz_code").units.sum())


u26 = krige(v26, "pm25_2026")
u0 = krige(v26[v26.n_valid_years > 0], "pm25_2021_2025_same_months")   # same stations, same months
summ = []
for lab, u in [("2021–2025, same months, same stations", u0), ("2026 (Jan to last complete day)", u26)]:
    c = d.upz_code.map(u)
    r = {"period": lab, "n_stations": int(len(v26)), "pm25_popw": wmean(c, d["pop"]),
         "upz_min": c.min(), "upz_max": c.max(),
         "carvajal_upz": float(c[d.upz_name.str.upper() == "CARVAJAL"].iloc[0])}
    for cf in [5, 15, 25]:
        r[f"AN_cf{cf}"] = (d.D0 * (1 - np.exp(-np.log(H["rr_per_10"]) / 10 * np.clip(c - cf, 0, None)))).sum()
    summ.append(r)
summ = pd.DataFrame(summ)
summ.round(2).to_csv(path("tables") / "update_2026_summary.csv", index=False)
print(summ.round(1).to_string(index=False))

# Figure S1: station means, same months, 2021–2025 vs 2026
q = t.dropna(subset=["pm25_2026", "pm25_2021_2025_same_months"]).sort_values("pm25_2021_2025_same_months")
fig, ax = plt.subplots(figsize=(7, 5))
y = np.arange(len(q))
ax.hlines(y, q.pm25_2021_2025_same_months, q.pm25_2026, color="#bbb", lw=1.5)
ax.scatter(q.pm25_2021_2025_same_months, y, color="#922b21", s=22, label="2021–2025 (same months)", zorder=3)
ax.scatter(q.pm25_2026, y, color="#2e86c1", s=22, label="2026", zorder=3,
           facecolors=np.where(q.valid_2026, "#2e86c1", "white"))
ax.set_yticks(y, [STATIONS.set_index("column").name[s] for s in q.station], fontsize=7)
ax.axvline(15, ls="--", color="k", lw=0.8); ax.axvline(5, ls="--", color="#2e86c1", lw=0.8)
ax.set_xlabel(f"Mean PM$_{{2.5}}$, 1 January to {end.day} {end:%B} (µg/m³)")
ax.legend(frameon=False, fontsize=7, loc="lower right"); ax.spines[["top", "right"]].set_visible(False)
for ext in ("png", "pdf"):
    fig.savefig(path("figures") / f"FigS1_update_2026.{ext}", dpi=300, bbox_inches="tight")
