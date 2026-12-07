"""03 — Exposure surface: ordinary kriging of station means, cross-validation, UPZ averages.

Outputs
  data/processed/pm25_grid.csv            250 m grid (x, y, pm25, kriging sd, upz_code)
  data/processed/upz_exposure.gpkg        UPZ polygons + exposure + population
  results/tables/kriging_cv.csv           leave-one-station-out RMSE/MAE for alternatives
"""
import _bootstrap  # noqa: F401
import numpy as np, pandas as pd, geopandas as gpd
from pykrige.ok import OrdinaryKriging
from bogota_pm25.common import CFG, load_blocks, load_population, load_upz, path, wmean

E = CFG["exposure"]
st = pd.read_csv(path("tables") / "station_pm25_window.csv")
X, Y, Z = st.X.values, st.Y.values, st.pm25.values


def ok_model(x, y, z, rng=None, nug=None):
    rng = RANGE if rng is None else rng
    nug = NUGGET if nug is None else nug
    # PyKrige's "sill" is the TOTAL sill (partial sill = sill - nugget); nug = nugget share of the total.
    v = np.var(z, ddof=1)                     # sample variance, as stated in the methods
    return OrdinaryKriging(x, y, z, variogram_model=E["variogram_model"],
                           variogram_parameters={"sill": v, "range": rng, "nugget": v * nug})


def idw(x, y, z, gx, gy, p):
    dist = np.hypot(gx[:, None] - x[None], gy[:, None] - y[None]) + 1.0
    w = 1 / dist ** p
    return (w * z).sum(1) / w.sum(1)


def loso(pred, exclude=None):
    err = []
    for i in range(len(Z)):
        if exclude is not None and st.code[i] == exclude:
            continue
        m = np.arange(len(Z)) != i
        err.append(pred(X[m], Y[m], Z[m], X[[i]], Y[[i]]) - Z[i])
    e = np.array(err)
    return np.sqrt((e ** 2).mean()), np.abs(e).mean()


cv = []
for rng in E["cv_ranges_m"]:
    for nug in E["cv_nuggets"]:
        f = lambda x, y, z, gx, gy, r=rng, n=nug: ok_model(x, y, z, r, n).execute("points", gx, gy)[0][0]
        cv.append(("kriging_exponential", f"range={rng};nugget={nug:g}", *loso(f), *loso(f, "CSE")))
for p in E["idw_powers"]:
    f = lambda x, y, z, gx, gy, p=p: idw(x, y, z, gx, gy, p)[0]
    cv.append(("idw", f"power={p}", *loso(f), *loso(f, "CSE")))
f = lambda x, y, z, gx, gy: z.mean()
cv.append(("global_mean", "-", *loso(f), *loso(f, "CSE")))
cv = pd.DataFrame(cv, columns=["method", "parameters", "rmse", "mae", "rmse_excl_CSE", "mae_excl_CSE"])
kr = cv[cv.method == "kriging_exponential"].copy()
kr["range_m"] = kr.parameters.str.extract(r"range=(\d+)")[0].astype(int)
kr["nugget"] = kr.parameters.str.extract(r"nugget=([\d.]+)")[0].astype(float)
best = kr.loc[kr.rmse.idxmin()]
RANGE = int(best.range_m) if E["variogram_range_m"] == "auto" else E["variogram_range_m"]
NUGGET = float(best.nugget) if E["variogram_nugget"] == "auto" else E["variogram_nugget"]
cv["selected"] = cv.parameters == f"range={RANGE};nugget={NUGGET:g}"
cv.round(3).to_csv(path("tables") / "kriging_cv.csv", index=False)
print(f"Selected variogram: range {RANGE} m, nugget share {NUGGET:g}")
print(cv.round(2).to_string(index=False))

upz = load_upz()
xmin, ymin, xmax, ymax = upz.total_bounds
xs, ys = np.arange(xmin, xmax, E["grid_m"]), np.arange(ymin, ymax, E["grid_m"])
zz, ss = ok_model(X, Y, Z).execute("grid", xs, ys)
GX, GY = np.meshgrid(xs, ys)
grid = gpd.GeoDataFrame({"x": GX.ravel(), "y": GY.ravel(), "pm25": np.asarray(zz).ravel(),
                         "krig_sd": np.sqrt(np.asarray(ss)).ravel()},
                        geometry=gpd.points_from_xy(GX.ravel(), GY.ravel()), crs=E["crs"])
grid = gpd.sjoin(grid, upz[["upz_code", "geometry"]], predicate="within", how="left").drop(columns="index_right")
grid.drop(columns="geometry").round(3).to_csv(path("processed") / "pm25_grid.csv", index=False)

g = grid.dropna(subset=["upz_code"]).groupby("upz_code").agg(
    pm25_area=("pm25", "mean"), pm25_max=("pm25", "max"), krig_sd=("krig_sd", "mean"), n_cells=("pm25", "size")).reset_index()

# Block-level exposure: kriging evaluated at each block's representative point, weighted by residential units.
b = load_blocks()
print(f"\nResidential units linked to blocks: {b.units.sum():,} of {b.attrs['units_total']:,} "
      f"({100*b.units.sum()/b.attrs['units_total']:.1f} %)")
b = gpd.sjoin(b, upz[["upz_code", "geometry"]], predicate="within", how="left").drop(columns="index_right")
bz, bs = ok_model(X, Y, Z).execute("points", b.geometry.x.values, b.geometry.y.values)
b["pm25"], b["krig_sd"] = np.asarray(bz), np.sqrt(np.asarray(bs))
b = b[b.upz_code.notna() & (b.units > 0)].copy()
b["upz_code"] = b.upz_code.astype(int)
b.drop(columns="geometry").assign(x=b.geometry.x.round(1), y=b.geometry.y.round(1)).round(4).to_csv(
    path("blocks_processed"), index=False)
bu = b.groupby("upz_code").apply(lambda t: pd.Series({
    "pm25_units": wmean(t.pm25, t.units), "units": t.units.sum(), "n_blocks": len(t),
    "estrato_mean": wmean(t.estrato_mean, t.units),
    "pct_units_e12": 100 * (t.units_e1.sum() + t.units_e2.sum()) / t.units.sum()}), include_groups=False).reset_index()
g = g.merge(bu, on="upz_code", how="left")
g["pm25"] = g.pm25_units.fillna(g.pm25_area) if E["upz_weighting"] == "residential_units" else g.pm25_area
d = upz.merge(g, on="upz_code").merge(load_population(), on="upz_code", how="left")
d = d[d["pop"].notna() & (d["pop"] > 0)].copy()
assert d.units.notna().all(), "UPZ with population but no residential blocks"
d["area_km2"] = d.area / 1e6
d.to_file(path("processed") / "upz_exposure.gpkg")

W = d["pop"]
print(f"\nUPZ: {len(d)}  population: {W.sum()/1e6:.2f} M")
print(f"Population-weighted PM2.5: {wmean(d.pm25, W):.2f} µg/m³ (UPZ range {d.pm25.min():.1f}–{d.pm25.max():.1f})")
for t in [5, 10, 15, 25]:
    print(f"  % population in UPZ with mean > {t}: {100*W[d.pm25 > t].sum()/W.sum():.1f}")
# Population distributed to blocks in proportion to residential units within each UPZ
b = b[b.upz_code.isin(d.upz_code)].copy()
b["pop"] = b.units / b.upz_code.map(b.groupby("upz_code").units.sum()) * b.upz_code.map(d.set_index("upz_code")["pop"])
print(f"Block-level population-weighted PM2.5: {wmean(b.pm25, b['pop']):.2f} µg/m³ "
      f"(block range {b.pm25.min():.1f}–{b.pm25.max():.1f})")
for t in [15, 20, 25]:
    print(f"  % population in blocks with mean > {t}: {100*b['pop'][b.pm25 > t].sum()/b['pop'].sum():.1f}")
print(f"Area vs unit-weighted UPZ PM2.5: mean |diff| {np.abs(d.pm25_units - d.pm25_area).mean():.2f}, "
      f"max {np.abs(d.pm25_units - d.pm25_area).max():.2f} µg/m³")
