"""04 — Health impact assessment: natural deaths (≥30 y) attributable to long-term PM2.5.

AN = D0 · [1 − exp(−β · max(C − C_cf, 0))],  β = ln(RR)/10
D0 by UPZ = mean annual natural deaths ≥30 y in the locality (baseline years) × the UPZ's
share of the locality population aged ≥30 (SDS publishes deaths only by locality).

Outputs
  data/processed/upz_hia.gpkg
  results/tables/hia_by_upz.csv, hia_by_locality.csv, hia_totals.csv
"""
import _bootstrap  # noqa: F401
import re
import numpy as np, pandas as pd, geopandas as gpd
from bogota_pm25.common import CFG, norm, path, wmean

H = CFG["hia"]
m = pd.read_csv(path("mortality"), sep=";")
external = re.compile(r"agresion|accident|autoinfl|intenci|ca[ií]das|ahogamiento|envenenamiento|causas externas|"
                      r"humo|fuego|intervenci|legal|guerra|complicaciones de la atenci", re.I)
m["natural"] = ~m["DESCRIPCION LISTA 6/67"].fillna("").str.contains(external)
m["age_lo"] = m["GRUPO DE EDAD"].str.extract(r"^(\d+)")[0].astype(float)
sel = m.ANO.isin(H["baseline_years"]) & m.natural & (m.age_lo >= H["min_age"]) & (m.LOCALIDAD != "Sin Dato")
base = m[sel].groupby("LOCALIDAD")["TOTAL MUERTES"].sum() / len(H["baseline_years"])
base.index = base.index.map(norm)
print(f"Baseline natural deaths ≥{H['min_age']} y per year ({H['baseline_years'][0]}–{H['baseline_years'][-1]}): {base.sum():.0f}")

d = gpd.read_file(path("processed") / "upz_exposure.gpkg")
d["loc_key"] = d.locality.map(norm)
miss = set(d.loc_key) - set(base.index)
assert not miss, f"Localities without baseline deaths: {miss}"
d["D0"] = d.loc_key.map(base) * d.pop_30plus / d.groupby("loc_key").pop_30plus.transform("sum")

RR = {"central": H["rr_per_10"], "low": H["rr_low"], "high": H["rr_high"]}
for k, rr in RR.items():
    beta = np.log(rr) / 10
    for cf in H["counterfactuals"]:
        d[f"AN_cf{cf}_{k}"] = d.D0 * (1 - np.exp(-beta * np.clip(d.pm25 - cf, 0, None)))
        if k == "central":
            d[f"PAF_cf{cf}"] = 100 * (1 - np.exp(-beta * np.clip(d.pm25 - cf, 0, None)))
d["rate_AN_cf5"] = 1e5 * d.AN_cf5_central / d.pop_30plus

tot = pd.DataFrame([{"counterfactual": cf, "AN_central": d[f"AN_cf{cf}_central"].sum(),
                     "AN_low": d[f"AN_cf{cf}_low"].sum(), "AN_high": d[f"AN_cf{cf}_high"].sum(),
                     "baseline_deaths": d.D0.sum()} for cf in H["counterfactuals"]])
tot["pct_of_baseline"] = 100 * tot.AN_central / tot.baseline_deaths
tot.round(1).to_csv(path("tables") / "hia_totals.csv", index=False)
print(tot.round(0).to_string(index=False))

loc = d.groupby("locality").apply(lambda g: pd.Series({
    "pop": g["pop"].sum(), "pop_30plus": g.pop_30plus.sum(), "D0": g.D0.sum(),
    "pm25_popw": wmean(g.pm25, g["pop"]),
    **{f"AN_cf{cf}": g[f"AN_cf{cf}_central"].sum() for cf in H["counterfactuals"]}}), include_groups=False).reset_index()
loc["rate_AN_cf5"] = 1e5 * loc.AN_cf5 / loc.pop_30plus
loc = loc.sort_values("rate_AN_cf5", ascending=False)
loc.round(2).to_csv(path("tables") / "hia_by_locality.csv", index=False)
print(loc[["locality", "pm25_popw", "AN_cf5", "rate_AN_cf5"]].round(1).to_string(index=False))

d.to_file(path("processed") / "upz_hia.gpkg")
d.drop(columns="geometry").round(4).to_csv(path("tables") / "hia_by_upz.csv", index=False)
