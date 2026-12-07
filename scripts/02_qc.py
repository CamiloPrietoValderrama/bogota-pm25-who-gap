"""02 — Quality control: daily means, completeness and station-level statistics.

Outputs
  data/processed/{PM25,PM10}_daily.csv          daily means (NaN if < min_hours valid hours)
  results/tables/station_annual_2019_2025.csv  annual stats per station and pollutant
  results/tables/station_pm25_window.csv       PM2.5 mean over the window (valid years only)
  results/tables/daily_exceedance_window.csv   share of valid days above 15 and 37 µg/m³
"""
import _bootstrap  # noqa: F401
import numpy as np, pandas as pd
from bogota_pm25.common import CFG, STATIONS, load_hourly, path, station_points

C, S, P = CFG["completeness"], CFG["standards"], CFG["period"]
thr = [S["who_aqg_24h"], S["national_24h"], *S["extra_24h_thresholds"]]

annual = []
for pol in ["PM25", "PM10"]:
    h = load_hourly(pol)
    full = pd.date_range(f"{P['record_start']}-01-01", f"{P['record_end']}-12-31 23:00", freq="h")
    assert h.index.is_unique, "duplicate hourly timestamps"
    h = h.reindex(full)                       # expected calendar hours are the completeness denominator
    n = h.resample("D").count()
    daily = h.resample("D").mean().where(n >= C["min_hours_per_day"])
    daily.to_csv(path("processed") / f"{pol}_daily.csv")
    hrs = h.groupby(h.index.year).count() / h.groupby(h.index.year).size().values[:, None] * 100
    for st in daily.columns:
        for y in range(P["record_start"], P["record_end"] + 1):
            x = daily.loc[daily.index.year == y, st]
            nd = int(x.notna().sum())
            row = dict(pollutant=pol, station=st, year=y, pct_valid_hours=hrs.loc[y, st],
                       pct_valid_days=100 * nd / len(x), mean=x.mean(),
                       p99=x.quantile(0.99) if nd else np.nan)
            row.update({f"days_gt_{t}": int((x > t).sum()) for t in thr})
            annual.append(row)
annual = pd.DataFrame(annual)
annual["valid_year"] = annual.pct_valid_days >= C["min_pct_days_per_year"]
annual.round(3).to_csv(path("tables") / "station_annual_2019_2025.csv", index=False)

w = annual[(annual.pollutant == "PM25") & annual.year.between(P["window_start"], P["window_end"])]
v = w[w.valid_year]
st = v.groupby("station").agg(pm25_available=("mean", "mean"), n_valid_years=("year", "count")).reset_index()
# Harmonised window mean: additive station + year model fitted to valid station-years,
# so every station represents the same five years (review item 3).
S_, Y_ = sorted(v.station.unique()), sorted(v.year.unique())
Xd = np.zeros((len(v), len(S_) + len(Y_) - 1))
for k, (s_, y_) in enumerate(zip(v.station, v.year)):
    Xd[k, S_.index(s_)] = 1
    if y_ != Y_[0]:
        Xd[k, len(S_) + Y_.index(y_) - 1] = 1
coef, *_ = np.linalg.lstsq(Xd, v["mean"].values, rcond=None)
year_eff = np.r_[0, coef[len(S_):]]
st["pm25_harmonised"] = st.station.map(dict(zip(S_, coef[:len(S_)] + year_eff.mean())))
st["pm25"] = st[f"pm25_{CFG['exposure']['station_mean']}"]
print("Year effects (µg/m³, relative to first year):", dict(zip(Y_, year_eff.round(2))),
      " residual SD:", round(float((v["mean"].values - Xd @ coef).std(ddof=len(coef))), 2))
st = station_points().drop(columns="geometry").merge(st, left_on="column", right_on="station")
st["years_missing"] = st.column.map(lambda c: ",".join(str(y) for y in w[(w.station == c) & ~w.valid_year].year))
st.drop(columns="station").round(4).to_csv(path("tables") / "station_pm25_window.csv", index=False)

d = pd.read_csv(path("processed") / "PM25_daily.csv", index_col=0, parse_dates=True)
d = d[(d.index.year >= P["window_start"]) & (d.index.year <= P["window_end"])]
ex = pd.DataFrame({"valid_days": d.notna().sum(),
                   "days_gt_15": (d > S["who_aqg_24h"]).sum(),
                   "days_gt_37": (d > S["national_24h"]).sum()})
ex["pct_gt_15"] = 100 * ex.days_gt_15 / ex.valid_days
ex["pct_gt_37"] = 100 * ex.days_gt_37 / ex.valid_days
ex.index.name = "station"
ex.sort_values("pct_gt_15").round(2).to_csv(path("tables") / "daily_exceedance_window.csv")
net = d.stack()
print(f"Stations with a window mean: {len(st)}")
print(st.sort_values("pm25", ascending=False)[["code", "pm25_available", "pm25_harmonised", "n_valid_years", "years_missing"]].round(1).to_string(index=False))
print(f"Network station-days >15: {100*(net>15).mean():.1f}%  >37: {100*(net>37).mean():.1f}%")
