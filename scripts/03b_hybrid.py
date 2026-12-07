"""03b — Hybrid exposure models with satellite and land-use covariates (compared with ordinary kriging).

Two families:
  * Satellite offset: SatPM V6.GL.03 + ordinary kriging of (station mean − SatPM), the residual
    variogram (range, nugget share) chosen by LOSO over config hybrid.offset_ranges_m × offset_nuggets.
  * Regression kriging (RK), below.

For each candidate covariate set (config hybrid.candidate_models): OLS of station means on the
covariates, then ordinary kriging of the OLS residuals (exponential variogram with the range and nugget
share selected in 03, sill = residual variance). Leave-one-station-out (LOSO) validation refits the OLS
and the residual kriging without the left-out station. Compared with ordinary kriging and OLS alone.

Outputs
  results/tables/hybrid_cv.csv            LOSO metrics for every model
  results/tables/hybrid_coefficients.csv  OLS fit of the selected model on all stations
  results/tables/station_covariates.csv   covariates at the stations
  data/processed/hybrid_grid.csv          250 m grid: covariates, OK, hybrid and satellite surfaces
  data/processed/blocks_hybrid.csv        block-level hybrid prediction
  results/tables/upz_hybrid.csv           UPZ unit-weighted means: OK, hybrid, satellite
"""
import _bootstrap  # noqa: F401
import numpy as np, pandas as pd, geopandas as gpd
from pykrige.ok import OrdinaryKriging
from bogota_pm25.common import CFG, load_upz, path, wmean
from bogota_pm25.covariates import covariates

E, HY = CFG["exposure"], CFG["hybrid"]
st = pd.read_csv(path("tables") / "station_pm25_window.csv")
cv0 = pd.read_csv(path("tables") / "kriging_cv.csv")
sel = cv0[cv0.selected].iloc[0]
RANGE = float(sel.parameters.split(";")[0].split("=")[1]); NUG = float(sel.parameters.split(";")[1].split("=")[1])
X, Y, Z = st.X.values, st.Y.values, st.pm25.values
cs = covariates(X, Y)
pd.concat([st[["code", "pm25"]], cs], axis=1).round(3).to_csv(path("tables") / "station_covariates.csv", index=False)


def ok_pred(x, y, z, px, py, rng=None, nug=None):
    rng = RANGE if rng is None else rng
    nug = NUG if nug is None else nug
    v = np.var(z, ddof=1)
    if v <= 0:
        return np.full(len(px), z.mean())
    k = OrdinaryKriging(x, y, z, variogram_model="exponential",
                        variogram_parameters={"sill": v, "range": rng, "nugget": v * nug})
    return np.asarray(k.execute("points", px, py)[0])


def fit(cols, idx):
    A = np.c_[np.ones(int(np.sum(idx))), cs.loc[idx, cols].values]
    beta, *_ = np.linalg.lstsq(A, Z[idx], rcond=None)
    return beta


def predict(cols, idx, px, py, pc, krige=True):
    beta = fit(cols, idx)
    trend = np.c_[np.ones(len(pc)), pc[cols].values] @ beta
    if not krige:
        return trend
    res = Z[idx] - np.c_[np.ones(int(np.sum(idx))), cs.loc[idx, cols].values] @ beta
    return trend + ok_pred(X[idx], Y[idx], res, px, py)


def metrics(name, pred):
    e = pred - Z
    m = st.code.values != "CSE"
    return {"model": name, "RMSE": np.sqrt(np.mean(e ** 2)), "MAE": np.mean(np.abs(e)),
            "RMSE_without_CSE": np.sqrt(np.mean(e[m] ** 2)), "bias": e.mean(),
            "R2_loso": 1 - np.sum(e ** 2) / np.sum((Z - Z.mean()) ** 2), "CSE_error": e[~m][0]}


n = len(Z)
rows = []
ok = np.array([ok_pred(X[np.arange(n) != i], Y[np.arange(n) != i], Z[np.arange(n) != i], X[[i]], Y[[i]])[0]
               for i in range(n)])
rows.append(metrics("Ordinary kriging (main)", ok))
sat_only = cs.sat_pm25.values
rows.append(metrics("Satellite product as is (SatPM V6.GL.03)", sat_only))
for cols in HY["candidate_models"]:
    lab = " + ".join(cols)
    for krige in (False, True):
        p = np.array([predict(cols, np.arange(n) != i, X[[i]], Y[[i]], cs.loc[[i]], krige)[0] for i in range(n)])
        rows.append({**metrics(("RK: " if krige else "OLS: ") + lab, p), "covariates": lab, "kriged": krige})
S = cs.sat_pm25.values
for rr in HY["offset_ranges_m"]:
    for nn in HY["offset_nuggets"]:
        p = np.array([S[i] + ok_pred(X[np.arange(n) != i], Y[np.arange(n) != i], (Z - S)[np.arange(n) != i],
                                     X[[i]], Y[[i]], rr, nn)[0] for i in range(n)])
        rows.append({**metrics(f"Offset: SatPM + kriged residual (range {rr/1000:g} km, nugget {nn:g})", p),
                     "covariates": "offset", "kriged": True, "range_m": rr, "nugget": nn})
cv = pd.DataFrame(rows)
hy = cv[cv.kriged == True]
best = hy.loc[hy.RMSE.idxmin()]
cv["selected"] = cv.model == best.model
cv.round(3).to_csv(path("tables") / "hybrid_cv.csv", index=False)
print(cv.drop(columns=["covariates", "kriged", "range_m", "nugget"]).round(2).to_string(index=False))
OFFSET = best.covariates == "offset"
COLS = [] if OFFSET else best.covariates.split(" + ")
print(f"\nSelected hybrid: {best.model}  (LOSO RMSE {best.RMSE:.2f}, MAE {best.MAE:.2f} vs OK "
      f"{cv.RMSE.iloc[0]:.2f}, {cv.MAE.iloc[0]:.2f})")


def hybrid(px, py, pc):
    if OFFSET:
        return pc.sat_pm25.values + ok_pred(X, Y, Z - S, px, py, best.range_m, best.nugget)
    return predict(COLS, allidx, px, py, pc)

allidx = np.ones(n, bool)
# OLS of station means on SatPM (calibration of the satellite product against RMCAB)
A = np.c_[np.ones(n), S]
beta = np.linalg.lstsq(A, Z, rcond=None)[0]
r = Z - A @ beta
se = np.sqrt(np.diag(np.sum(r ** 2) / (n - 2) * np.linalg.inv(A.T @ A)))
pd.DataFrame({"term": ["intercept", "sat_pm25"], "estimate": beta, "se": se}).round(4).to_csv(
    path("tables") / "hybrid_coefficients.csv", index=False)
print(f"Station mean = {beta[0]:.2f} + {beta[1]:.2f} × SatPM (SE slope {se[1]:.2f})")

# --- Surfaces: grid and blocks --------------------------------------------------
upz = load_upz()
xmin, ymin, xmax, ymax = upz.total_bounds
xs, ys = np.arange(xmin, xmax, E["grid_m"]), np.arange(ymin, ymax, E["grid_m"])
GX, GY = [a.ravel() for a in np.meshgrid(xs, ys)]
g = gpd.GeoDataFrame(geometry=gpd.points_from_xy(GX, GY), crs=E["crs"])
g = gpd.sjoin(g, upz[["upz_code", "geometry"]], predicate="within", how="inner").drop(columns="index_right")
gx, gy = g.geometry.x.values, g.geometry.y.values
gc = covariates(gx, gy)
grid = pd.DataFrame({"x": gx, "y": gy, "upz_code": g.upz_code.values})
grid = pd.concat([grid, gc], axis=1)
grid["pm25_ok"] = ok_pred(X, Y, Z, gx, gy)
grid["pm25_hybrid"] = hybrid(gx, gy, gc)
grid.round(3).to_csv(path("processed") / "hybrid_grid.csv", index=False)

b = pd.read_csv(path("blocks_processed"))
bc = covariates(b.x.values, b.y.values)
b = pd.concat([b[["block_code", "upz_code", "units", "x", "y", "pm25"]].rename(columns={"pm25": "pm25_ok"}), bc], axis=1)
b["pm25_hybrid"] = hybrid(b.x.values, b.y.values, bc)
b.round(4).to_csv(path("processed") / "blocks_hybrid.csv", index=False)
u = b.groupby("upz_code").apply(lambda t: pd.Series({
    "pm25_ok": wmean(t.pm25_ok, t.units), "pm25_hybrid": wmean(t.pm25_hybrid, t.units),
    "sat_pm25": wmean(t.sat_pm25, t.units), "units": t.units.sum()}), include_groups=False).reset_index()
u.round(3).to_csv(path("tables") / "upz_hybrid.csv", index=False)
print(f"Unit-weighted PM2.5: OK {wmean(b.pm25_ok, b.units):.2f}, hybrid {wmean(b.pm25_hybrid, b.units):.2f}, "
      f"satellite {wmean(b.sat_pm25, b.units):.2f} µg/m³")
print(f"Block range: OK {b.pm25_ok.min():.1f}–{b.pm25_ok.max():.1f}, hybrid {b.pm25_hybrid.min():.1f}–{b.pm25_hybrid.max():.1f}")
print(f"Correlation of UPZ means OK vs hybrid: {np.corrcoef(u.pm25_ok, u.pm25_hybrid)[0, 1]:.3f}")
