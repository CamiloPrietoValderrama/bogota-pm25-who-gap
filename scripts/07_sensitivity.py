"""07 — Sensitivity of exposure and burden to modelling choices (review items 3, 5, 6, 9).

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


def surface(x, y, z, method="kriging", rng=R0, nug=N0, p=2):
    if method == "kriging":
        v = np.var(z, ddof=1)
        zz, _ = OrdinaryKriging(x, y, z, variogram_model="exponential",
                                variogram_parameters={"sill": v, "range": rng, "nugget": v * nug}).execute("grid", xs, ys)
        zz = np.asarray(zz).ravel()
    else:
        dist = np.hypot(GX.ravel()[:, None] - x[None], GY.ravel()[:, None] - y[None]) + 1.0
        w = 1 / dist ** p
        zz = (w * z).sum(1) / w.sum(1)
    return pd.Series(zz).groupby(cell_upz).mean()


def burden(pm, rr=H["rr_per_10"], cf=5):
    c = d.upz_code.map(pm)
    return (d.D0 * (1 - np.exp(-np.log(rr) / 10 * np.clip(c - cf, 0, None)))).sum(), c


top0 = set(d.nsmallest(10, "vuln_rank").upz_code)
rows = []
def add(name, pm, rr=H["rr_per_10"]):
    an5, c = burden(pm, rr, 5); an15, _ = burden(pm, rr, 15)
    # top-10 of the combined index recomputed with this exposure
    z = lambda s: (s - s.mean()) / s.std()
    vi = (z(c) + d.z_pct_dependent_age + d.z_public_space_deficit + d.z_pct_subsidised) / 4
    top = set(d.upz_code[vi.rank(ascending=False) <= 10])
    rows.append({"scenario": name, "pm25_popw": wmean(c, d["pop"]), "upz_min": c.min(), "upz_max": c.max(),
                 "carvajal_upz": float(c[d.upz_name.str.upper() == "CARVAJAL"].iloc[0]),
                 "AN_cf5": an5, "AN_cf15": an15, "top10_vuln_overlap": len(top & top0)})

X, Y = st.X.values, st.Y.values
main = surface(X, Y, st.pm25.values)
add(f"Main: harmonised means, kriging {R0/1000:g} km, nugget {N0:g}", main)
add("Available-year means (no harmonisation)", surface(X, Y, st.pm25_available.values))
m = st.code != "CSE"
add("Without Carvajal-Sevillana", surface(X[m], Y[m], st.pm25.values[m]))
for r in S["variogram_ranges_m"]:
    add(f"Kriging range {r/1000:g} km", surface(X, Y, st.pm25.values, rng=r))
add("IDW, power 2", surface(X, Y, st.pm25.values, method="idw"))
o = S["rr_orellano_2024"]
add("RR 1.095 (Orellano et al. 2024)", main, rr=o[0])
add("RR 1.064 (Orellano lower)", main, rr=o[1])
add("RR 1.127 (Orellano upper)", main, rr=o[2])
out = pd.DataFrame(rows)
out.round(2).to_csv(path("tables") / "sensitivity.csv", index=False)
print(out.round(1).to_string(index=False))
