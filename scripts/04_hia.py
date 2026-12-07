"""04 — Health impact assessment: natural deaths (≥30 y) attributable to long-term PM2.5.

AN_u = PAF_u · D0_u,   PAF_u = 1 − exp(−β · max(C_u − C_cf, 0)),   β = ln(RR)/10

Baseline deaths D0_u by UPZ are allocated from locality data with age- and sex-specific rates:
  r_{l,a,s} = mean annual natural deaths (baseline years) / mean population, locality l, 5-year age group a, sex s
  D0_u      = Σ_{a,s} r_{l(u),a,s} · P_{u,a,s}
Natural deaths are identified with an exact crosswalk of the PAHO 6/67 list labels
(data/reference/cause_crosswalk_667.csv); deaths with a missing cause are excluded and reported.
Deaths with unknown sex are redistributed within locality × age group; unknown age is reported and dropped.

Outputs
  data/processed/upz_hia.gpkg
  results/tables/hia_by_upz.csv, hia_by_locality.csv, hia_totals.csv, mortality_reconciliation.csv
"""
import _bootstrap  # noqa: F401
import numpy as np, pandas as pd, geopandas as gpd
from bogota_pm25.common import CFG, ROOT, _read_ods, norm, path, wmean

H = CFG["hia"]
YRS = H["baseline_years"]
AGES = list(range(H["min_age"], 85, 5)) + [85]          # lower bounds; 85 = 85+
REC = []                                                   # reconciliation rows

# --- deaths -----------------------------------------------------------------
m = pd.read_csv(path("mortality"), sep=";")
xw = pd.read_csv(ROOT / "data/reference/cause_crosswalk_667.csv")
m = m.merge(xw[["label_667", "class"]], left_on="DESCRIPCION LISTA 6/67", right_on="label_667", how="left")
m.loc[m["DESCRIPCION LISTA 6/67"].isna(), "class"] = "unknown"
assert m["class"].notna().all(), "unmapped cause labels: update data/reference/cause_crosswalk_667.csv"
m = m[m.ANO.isin(YRS)].copy()
REC.append(("all deaths, baseline years (per year)", m["TOTAL MUERTES"].sum() / len(YRS)))
for c in ["external", "unknown"]:
    REC.append((f"  of which {c} cause", m.loc[m["class"] == c, "TOTAL MUERTES"].sum() / len(YRS)))
m = m[m["class"] == "natural"]
lo = m["GRUPO DE EDAD"].str.extract(r"^(\d+)")[0].astype(float)
REC.append(("natural deaths with unknown age (dropped)", m.loc[lo.isna(), "TOTAL MUERTES"].sum() / len(YRS)))
m["age"] = np.minimum(lo, 85)
m = m[m.age >= H["min_age"]]
REC.append((f"natural deaths ≥{H['min_age']} y, all localities", m["TOTAL MUERTES"].sum() / len(YRS)))
REC.append(("  of which residence locality unknown (dropped)", m.loc[m.LOCALIDAD == "Sin Dato", "TOTAL MUERTES"].sum() / len(YRS)))
REC.append(("  of which Sumapaz (rural, outside UPZ layer)", m.loc[m.LOCALIDAD == "Sumapaz", "TOTAL MUERTES"].sum() / len(YRS)))
m = m[~m.LOCALIDAD.isin(["Sin Dato", "Sumapaz"])]
m["loc_key"] = m.LOCALIDAD.map(norm)
m["sex"] = m.SEXO.map({"Hombres": "M", "Mujeres": "F"})
dd = m.groupby(["loc_key", "age", "sex"], dropna=False)["TOTAL MUERTES"].sum().div(len(YRS)).rename("deaths").reset_index()
known = dd[dd.sex.notna()].copy()
unk = dd[dd.sex.isna()].set_index(["loc_key", "age"]).deaths
share = known.deaths / known.groupby(["loc_key", "age"]).deaths.transform("sum")
known["deaths"] += share.fillna(0.5) * known.set_index(["loc_key", "age"]).index.map(unk).fillna(0).values
deaths = known

# --- population by UPZ × age × sex (baseline years) ---------------------------
p = _read_ods(path("population"), header=4)
p = p[p["AÑO"].isin(YRS)]
long = []
for s, pre in [("M", "Hombres_"), ("F", "Mujeres_")]:
    for c in [c for c in p.columns if c.startswith(pre)]:
        a = int(c[len(pre):].split("-")[0].split(" ")[0])
        if a >= H["min_age"]:
            long.append(p[["Código UPZ", "Nombre Localidad"]].assign(sex=s, age=min(a, 85), pop=p[c]))
pop = pd.concat(long)
pop = pop.groupby(["Código UPZ", "Nombre Localidad", "sex", "age"]).pop.sum().div(len(YRS)).reset_index()
pop["upz_code"] = pop["Código UPZ"].astype(int)
pop["loc_key"] = pop["Nombre Localidad"].map(norm)
locpop = pop.groupby(["loc_key", "age", "sex"]).pop.sum().rename("loc_pop").reset_index()
rates = deaths.merge(locpop, on=["loc_key", "age", "sex"], how="right").fillna({"deaths": 0})
rates["rate"] = rates.deaths / rates.loc_pop
miss = set(deaths.loc_key) - set(locpop.loc_key)
assert not miss, f"localities with deaths but no population: {miss}"
pop = pop.merge(rates[["loc_key", "age", "sex", "rate"]], on=["loc_key", "age", "sex"])
pop["D0"] = pop.rate * pop["pop"]
D0 = pop.groupby("upz_code").D0.sum()
# standard population for age-standardised rates: Bogotá urban population ≥30 y
std = pop.groupby(["age", "sex"])["pop"].sum()
std_w = std / std.sum()
pop["std_w"] = pop.set_index(["age", "sex"]).index.map(std_w).values
D0_std = (pop.drop_duplicates(["upz_code", "age", "sex"]).assign(x=lambda t: t.rate * t.std_w)
          .groupby("upz_code").x.sum() * 1e5)          # age-standardised baseline rate per 1e5
REC.append(("allocated to the 112 urban UPZ", D0.sum()))

# --- attributable deaths ------------------------------------------------------
d = gpd.read_file(path("processed") / "upz_exposure.gpkg")
d["D0"] = d.upz_code.map(D0)
d["D0_rate_std"] = d.upz_code.map(D0_std)
assert d.D0.notna().all()
RR = {"central": H["rr_per_10"], "low": H["rr_low"], "high": H["rr_high"]}
for k, rr in RR.items():
    beta = np.log(rr) / 10
    for cf in H["counterfactuals"]:
        paf = 1 - np.exp(-beta * np.clip(d.pm25 - cf, 0, None))
        d[f"AN_cf{cf}_{k}"] = d.D0 * paf
        if k == "central":
            d[f"PAF_cf{cf}"] = 100 * paf
d["rate_AN_cf5"] = 1e5 * d.AN_cf5_central / d.pop_30plus
d["rate_AN_cf5_std"] = d.D0_rate_std * d.PAF_cf5 / 100       # age-standardised attributable rate

pd.DataFrame(REC, columns=["item", "deaths_per_year"]).round(1).to_csv(path("tables") / "mortality_reconciliation.csv", index=False)
print(pd.DataFrame(REC, columns=["item", "deaths/yr"]).round(0).to_string(index=False))

tot = pd.DataFrame([{"counterfactual": cf, "AN_central": d[f"AN_cf{cf}_central"].sum(),
                     "AN_low": d[f"AN_cf{cf}_low"].sum(), "AN_high": d[f"AN_cf{cf}_high"].sum(),
                     "baseline_deaths": d.D0.sum()} for cf in H["counterfactuals"]])
tot["pct_of_baseline"] = 100 * tot.AN_central / tot.baseline_deaths
tot.round(1).to_csv(path("tables") / "hia_totals.csv", index=False)
print(tot.round(0).to_string(index=False))

loc = d.groupby("locality").apply(lambda g: pd.Series({
    "pop": g["pop"].sum(), "pop_30plus": g.pop_30plus.sum(), "D0": g.D0.sum(),
    "pm25_popw": wmean(g.pm25, g["pop"]),
    **{f"AN_cf{cf}": g[f"AN_cf{cf}_central"].sum() for cf in H["counterfactuals"]},
    "rate_AN_cf5_std": wmean(g.rate_AN_cf5_std, g.pop_30plus)}), include_groups=False).reset_index()
loc["rate_AN_cf5"] = 1e5 * loc.AN_cf5 / loc.pop_30plus
loc = loc.sort_values("rate_AN_cf5_std", ascending=False)
loc.round(2).to_csv(path("tables") / "hia_by_locality.csv", index=False)
print(loc[["locality", "pm25_popw", "AN_cf5", "rate_AN_cf5", "rate_AN_cf5_std"]].round(1).to_string(index=False))

d.to_file(path("processed") / "upz_hia.gpkg")
d.drop(columns="geometry").round(4).to_csv(path("tables") / "hia_by_upz.csv", index=False)
