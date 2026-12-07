"""08 — Monte Carlo propagation of uncertainty (review item 13).

Three sources, drawn independently in each of n_sim iterations:
  1. Exposure: Gaussian conditional simulation of the ordinary-kriging field. The OK posterior
     covariance is computed exactly on a regular grid (config uncertainty.sim_grid_m) from the selected
     variogram; a correlated residual is drawn by Cholesky, and the residual of the nearest grid node is
     added to the kriging mean at each block. UPZ exposure = unit-weighted block mean, as in 03.
  2. Concentration–response: log RR ~ Normal(log RR, SE), SE from the 95 % CI.
  3. Baseline deaths: Poisson draw of the 3-year total per UPZ, divided by 3.
Station means are taken as known (their uncertainty is covered by the sensitivity analyses in 07).

Outputs
  results/tables/uncertainty_totals.csv   attributable deaths by counterfactual and source of uncertainty
  results/tables/uncertainty_upz.csv      per-UPZ intervals, exceedance and top-10 probabilities
  results/tables/uncertainty_exposure.csv population above thresholds (block level), intervals
"""
import _bootstrap  # noqa: F401
import numpy as np, pandas as pd, geopandas as gpd
from scipy.spatial import cKDTree
from bogota_pm25.common import CFG, load_upz, path, wmean

E, H, U = CFG["exposure"], CFG["hia"], CFG["uncertainty"]
rng = np.random.default_rng(U["seed"])
N = U["n_sim"]
st = pd.read_csv(path("tables") / "station_pm25_window.csv")
cv = pd.read_csv(path("tables") / "kriging_cv.csv")
sel = cv[cv.selected].iloc[0]
RANGE = float(sel.parameters.split(";")[0].split("=")[1]); NUG = float(sel.parameters.split(";")[1].split("=")[1])
X, Y, Z = st.X.values, st.Y.values, st.pm25.values
V = np.var(Z, ddof=1)
PSILL, NUGGET = V * (1 - NUG), V * NUG          # PyKrige: total sill V, nugget = share × V


def cov(h):
    """Covariance of the exponential model used by PyKrige: γ(h) = psill·(1 − e^{−3h/range}) + nugget."""
    c = PSILL * np.exp(-3 * h / RANGE)
    return np.where(h == 0, c + NUGGET, c)


def ok_system(px, py):
    """Ordinary-kriging mean weights and posterior covariance at points (px, py)."""
    ns = len(X)
    K = np.zeros((ns + 1, ns + 1))
    K[:ns, :ns] = cov(np.hypot(X[:, None] - X[None], Y[:, None] - Y[None]))
    K[:ns, ns] = K[ns, :ns] = 1
    k = np.ones((ns + 1, len(px)))
    k[:ns] = cov(np.hypot(X[:, None] - px[None], Y[:, None] - py[None]))
    lam = np.linalg.solve(K, k)                    # (ns+1) × np
    mean = lam[:ns].T @ Z
    Cpp = cov(np.hypot(px[:, None] - px[None], py[:, None] - py[None]))
    post = Cpp - k.T @ lam
    return mean, post


# --- Exposure: blocks and simulation grid -------------------------------------
blk = pd.read_csv(path("blocks_processed"))
d = gpd.read_file(path("processed") / "upz_final.gpkg")
blk = blk[blk.upz_code.isin(d.upz_code)].reset_index(drop=True)
m_chk, _ = ok_system(blk.x.values[:500], blk.y.values[:500])
assert np.allclose(m_chk, blk.pm25.values[:500], atol=1e-3), "own OK solver does not match PyKrige"

upz = load_upz()
xmin, ymin, xmax, ymax = upz.total_bounds
g = U["sim_grid_m"]
gx, gy = np.meshgrid(np.arange(xmin, xmax + g, g), np.arange(ymin, ymax + g, g))
gx, gy = gx.ravel(), gy.ravel()
near = cKDTree(np.c_[blk.x, blk.y]).query(np.c_[gx, gy])[0] <= 1.5 * g   # nodes near residential blocks
gx, gy = gx[near], gy[near]
_, post = ok_system(gx, gy)
L = np.linalg.cholesky(post + 1e-6 * V * np.eye(len(gx)))
node = cKDTree(np.c_[gx, gy]).query(np.c_[blk.x, blk.y])[1]
print(f"Simulation grid: {len(gx)} nodes at {g} m; {len(blk):,} blocks; {N} iterations")

# --- Per-UPZ fixed quantities ---------------------------------------------------
codes = d.upz_code.values
idx = pd.Index(codes)
bu = idx.get_indexer(blk.upz_code)
units_upz = np.bincount(bu, weights=blk.units, minlength=len(codes))
pop_blk = blk.units.values / units_upz[bu] * d["pop"].values[bu]
D0 = d.D0.values
lnrr, se = np.log(H["rr_per_10"]), (np.log(H["rr_high"]) - np.log(H["rr_low"])) / (2 * 1.96)
CFS = H["counterfactuals"]
ny = len(H["baseline_years"])
soc = [c for c in CFG["vulnerability"]["components"] if c != "pm25"]
zsoc = sum(d[f"z_{c}"].values for c in soc)


def an(C, d0, lrr, cf):
    return d0 * (1 - np.exp(-lrr / 10 * np.clip(C - cf, 0, None)))


C0 = d.pm25.values
res = {k: {cf: np.empty(N) for cf in CFS} for k in ["exposure", "rr", "baseline", "all"]}
upz_c, upz_an = np.empty((N, len(codes))), np.empty((N, len(codes)))
top10 = np.zeros(len(codes)); pop_thr = {t: np.empty(N) for t in [15, 20, 25]}
for i in range(N):
    r = (L @ rng.standard_normal(len(gx)))[node]
    cb = blk.pm25.values + r
    C = np.bincount(bu, weights=cb * blk.units.values, minlength=len(codes)) / units_upz
    lrr = rng.normal(lnrr, se)
    d0 = rng.poisson(D0 * ny) / ny
    for cf in CFS:
        res["exposure"][cf][i] = an(C, D0, lnrr, cf).sum()
        res["rr"][cf][i] = an(C0, D0, lrr, cf).sum()
        res["baseline"][cf][i] = an(C0, d0, lnrr, cf).sum()
        a = an(C, d0, lrr, cf); res["all"][cf][i] = a.sum()
        if cf == 5:
            upz_an[i] = a
    upz_c[i] = C
    vi = (C - C.mean()) / C.std(ddof=1) + zsoc
    top10[np.argsort(-vi)[:10]] += 1
    for t in pop_thr:
        pop_thr[t][i] = 100 * pop_blk[cb >= t].sum() / pop_blk.sum() if t == 25 else \
                        100 * pop_blk[cb > t].sum() / pop_blk.sum()

q = lambda a: np.percentile(a, [50, 2.5, 97.5])
rows = []
for k, lab in [("rr", "RR only"), ("exposure", "Exposure only (kriging simulation)"),
               ("baseline", "Baseline deaths only (Poisson)"), ("all", "All three sources")]:
    for cf in CFS:
        m, lo, hi = q(res[k][cf])
        rows.append({"source": lab, "counterfactual": cf, "AN_median": m, "AN_2.5": lo, "AN_97.5": hi})
tot = pd.DataFrame(rows)
tot.round(1).to_csv(path("tables") / "uncertainty_totals.csv", index=False)
print(tot.round(0).to_string(index=False))

ex = pd.DataFrame([{"threshold": (">=" if t == 25 else ">") + str(t), "pct_pop_median": q(v)[0],
                    "pct_pop_2.5": q(v)[1], "pct_pop_97.5": q(v)[2]} for t, v in pop_thr.items()])
ex.round(2).to_csv(path("tables") / "uncertainty_exposure.csv", index=False)
print(ex.round(1).to_string(index=False))

pu = pd.DataFrame({"upz_code": codes, "upz_name": d.upz_name, "locality": d.locality, "pm25": C0,
                   "pm25_2.5": np.percentile(upz_c, 2.5, 0), "pm25_97.5": np.percentile(upz_c, 97.5, 0),
                   "p_pm25_gt15": (upz_c > 15).mean(0), "p_pm25_ge25": (upz_c >= 25).mean(0),
                   "AN_cf5_median": np.median(upz_an, 0), "AN_cf5_2.5": np.percentile(upz_an, 2.5, 0),
                   "AN_cf5_97.5": np.percentile(upz_an, 97.5, 0), "p_top10_vuln": top10 / N,
                   "vuln_rank": d.vuln_rank})
pu.sort_values("vuln_rank").round(3).to_csv(path("tables") / "uncertainty_upz.csv", index=False)
print(pu.sort_values("p_top10_vuln", ascending=False).head(14)[
    ["upz_name", "pm25", "pm25_2.5", "pm25_97.5", "p_pm25_ge25", "p_top10_vuln", "vuln_rank"]].round(2).to_string(index=False))
