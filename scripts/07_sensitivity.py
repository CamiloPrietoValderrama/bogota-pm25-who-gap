"""07 — Sensitivity of exposure and burden to modelling choices (review items 3, 5, 6, 7, 9).

Each scenario rebuilds the UPZ exposure and recomputes attributable deaths with the same
baseline deaths (D0 from 04_hia). Output: results/tables/sensitivity.csv
"""
import _bootstrap  # noqa: F401
import numpy as np, pandas as pd, geopandas as gpd
from pykrige.ok import OrdinaryKriging
from bogota_pm25.common import CFG, load_upz, path, wmean

E, H, S = CFG["exposure"], CFG["hia"], CFG["sensitivity"]
st = pd.read_csv(path("tables") / "station_pm25_window.csv")
cv = pd.read_csv(path("tables") / "kriging_cv.csv")
sel = cv[cv.selected].iloc[0]
R0 = int(sel.parameters.split(";")[0].split("=")[1]); N0 = float(sel.parameters.split(";")[1].split("=")[1])
d = gpd.read_file(path("processed") / "upz_final.gpkg")
upz = load_upz()
xmin, ymin, xmax, ymax = upz.total_bounds
xs, ys = np.arange(xmin, xmax, E["grid_m"]), np.arange(ymin, ymax, E["grid_m"])
GX, GY = np.meshgrid(xs, ys)
pts = gpd.GeoDataFrame(geometry=gpd.points_from_xy(GX.ravel(), GY.ravel()), crs=E["crs"])
cell_upz = gpd.sjoin(pts, upz[["upz_code", "geometry"]], predicate="within", how="left").upz_code.values
blk = pd.read_csv(path("blocks_processed"))


def surface(x, y, z, method="kriging", rng=R0, nug=N0, p=2, weighting=E["upz_weighting"]):
    """UPZ exposure: mean of 250 m cells (area) or residential-unit-weighted mean over blocks."""
    if weighting == "area":
        px, py = GX.ravel(), GY.ravel()
    else:
        px, py = blk.x.values, blk.y.values
    if method == "kriging":
        v = np.var(z, ddof=1)
        zz, _ = OrdinaryKriging(x, y, z, variogram_model="exponential",
                                variogram_parameters={"sill": v, "range": rng, "nugget": v * nug}).execute("points", px, py)
        zz = np.asarray(zz)
    else:
        dist = np.hypot(px[:, None] - x[None], py[:, None] - y[None]) + 1.0
        w = 1 / dist ** p
        zz = (w * z).sum(1) / w.sum(1)
    if weighting == "area":
        return pd.Series(zz).groupby(cell_upz).mean()
    return (pd.Series(zz * blk.units.values).groupby(blk.upz_code.values).sum()
            / blk.groupby("upz_code").units.sum())


def burden(pm, rr=H["rr_per_10"], cf=5):
    c = d.upz_code.map(pm)
    return (d.D0 * (1 - np.exp(-np.log(rr) / 10 * np.clip(c - cf, 0, None)))).sum(), c


top0 = set(d.nsmallest(10, "vuln_rank").upz_code)
rows = []
SOC = [c for c in CFG["vulnerability"]["components"] if c != "pm25"]
def add(name, pm, rr=H["rr_per_10"], soc=SOC):
    an5, c = burden(pm, rr, 5); an15, _ = burden(pm, rr, 15)
    # top-10 of the combined index recomputed with this exposure
    z = lambda s: (s - s.mean()) / s.std()
    vi = (z(c) + sum(d[f"z_{k}"] for k in soc)) / (1 + len(soc))
    top = set(d.upz_code[vi.rank(ascending=False) <= 10])
    rows.append({"scenario": name, "pm25_popw": wmean(c, d["pop"]), "upz_min": c.min(), "upz_max": c.max(),
                 "carvajal_upz": float(c[d.upz_name.str.upper() == "CARVAJAL"].iloc[0]),
                 "AN_cf5": an5, "AN_cf15": an15, "top10_vuln_overlap": len(top & top0)})

X, Y = st.X.values, st.Y.values
main = surface(X, Y, st.pm25.values)
add(f"Main: harmonised means, kriging {R0/1000:g} km, nugget {N0:g}", main)
add("UPZ exposure as area mean of 250 m cells", surface(X, Y, st.pm25.values, weighting="area"))
alt = [S["alt_deprivation_component"] if k == "pct_units_e12" else k for k in SOC]
add("Index with locality % subsidised instead of % strata 1-2", main, soc=alt)
add("Available-year means (no harmonisation)", surface(X, Y, st.pm25_available.values))
m = st.code != "CSE"
add("Without Carvajal-Sevillana", surface(X[m], Y[m], st.pm25.values[m]))
for r in S["variogram_ranges_m"]:
    add(f"Kriging range {r/1000:g} km", surface(X, Y, st.pm25.values, rng=r))
add("IDW, power 2", surface(X, Y, st.pm25.values, method="idw"))
hy = pd.read_csv(path("tables") / "upz_hybrid.csv").set_index("upz_code")
hsel = pd.read_csv(path("tables") / "hybrid_cv.csv").query("selected").model.iloc[0]
add(f"Hybrid (03b): {hsel.split(': ', 1)[1]}", hy.pm25_hybrid)
add("Satellite product as is (SatPM V6.GL.03)", hy.sat_pm25)
o = S["rr_orellano_2024"]
add("RR 1.095 (Orellano et al. 2024)", main, rr=o[0])
add("RR 1.064 (Orellano lower)", main, rr=o[1])
add("RR 1.127 (Orellano upper)", main, rr=o[2])
out = pd.DataFrame(rows)
out.round(2).to_csv(path("tables") / "sensitivity.csv", index=False)
print(out.round(1).to_string(index=False))

# Block-level HIA: apply the CRF to each residential block, then aggregate (review: spatial support).
# UPZ baseline deaths are split across blocks in proportion to residential units (as in Eq. S9).
b = blk[blk.units > 0].merge(d[["upz_code", "D0"]], on="upz_code")
b["D0b"] = b.D0 * b.units / b.groupby("upz_code").units.transform("sum")
lvl = []
for rr_lab, rr in [("central", H["rr_per_10"]), ("lower", H["rr_low"]), ("upper", H["rr_high"])]:
    beta = np.log(rr) / 10
    for cf in H["counterfactuals"]:
        lvl.append({"rr": rr_lab, "counterfactual": cf,
                    "AN_upz_level": (d.D0 * (1 - np.exp(-beta * np.clip(d.pm25 - cf, 0, None)))).sum(),
                    "AN_block_level": (b.D0b * (1 - np.exp(-beta * np.clip(b.pm25 - cf, 0, None)))).sum()})
lvl = pd.DataFrame(lvl)
lvl.round(2).to_csv(path("tables") / "hia_block_vs_upz.csv", index=False)
print(lvl.round(1).to_string(index=False))
