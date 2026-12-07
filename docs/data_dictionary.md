# Data dictionary

## results/tables/station_annual_2019_2025.csv — one row per pollutant × station × year
| Column | Description | Unit |
|---|---|---|
| pollutant | PM25 or PM10 | – |
| station | station name as in the RMCAB export | – |
| year | calendar year | – |
| pct_valid_hours | valid hourly values / hours in year | % |
| pct_valid_days | days with ≥ 18 valid hours / days in year | % |
| mean | mean of valid daily means | µg/m³ |
| p99 | 99th percentile of valid daily means | µg/m³ |
| days_gt_15, _37, _45, _75 | valid days with daily mean above the threshold | days |
| valid_year | pct_valid_days ≥ 75 | bool |

## results/tables/station_pm25_window.csv — one row per station
code, column, name (station identifiers); lon, lat (WGS84); envista_id (RMCAB id);
X, Y (EPSG:3116, m); pm25 (mean of valid annual means 2021–2025, µg/m³);
n_valid_years; years_missing (years in the window below 75 % valid days).

## results/tables/daily_exceedance_window.csv — one row per station, 2021–2025
valid_days; days_gt_15; days_gt_37; pct_gt_15; pct_gt_37 (% of valid days).

## results/tables/kriging_cv.csv
method; parameters; rmse, mae (LOSO, µg/m³); rmse_excl_CSE, mae_excl_CSE (same, CSE not predicted).

## results/tables/hia_totals.csv — one row per counterfactual
counterfactual (µg/m³); AN_central, AN_low, AN_high (attributable deaths/year, RR 1.08, 1.06, 1.09);
baseline_deaths (allocated natural deaths ≥ 30 y/year in urban UPZ); pct_of_baseline.

## results/tables/hia_by_locality.csv — one row per locality
pop, pop_30plus (persons); D0 (baseline deaths/year); pm25_popw (population-weighted PM2.5);
AN_cf25 … AN_cf5 (central attributable deaths/year); rate_AN_cf5 (per 100,000 adults ≥ 30 y).

## results/tables/upz_exposure_vulnerability.csv — one row per UPZ (main analytic table)
| Column | Description | Unit / source |
|---|---|---|
| upz_code, upz_name | UPZ identifier and name | SDP |
| loc_code, locality | locality | SDP |
| pop, pop_30plus | mean population 2021–2025, total and ≥ 30 y | persons, SDP |
| area_km2 | UPZ area | km² |
| pm25 | UPZ exposure used in the analysis (pm25_units by default; config exposure.upz_weighting) | µg/m³ |
| pm25_units | residential-unit-weighted mean of kriging at block points, 2021–2025 | µg/m³ |
| pm25_area, pm25_max | mean and max of kriged 250 m grid cells | µg/m³ |
| units | residential properties (strata 1–6) in the UPZ's blocks | count, SDP |
| estrato_mean | unit-weighted mean socio-economic stratum | 1–6 |
| pct_units_e12 | % residential units in strata 1–2 | % |
| krig_sd | mean kriging standard deviation | µg/m³ |
| epe | effective public space | m²/inhabitant, DADEP |
| pct_u5, pct_65plus | population share < 5 y, ≥ 65 y | % |
| pct_subsidised | subsidised health-insurance regime (locality value) | %, EM 2021 |
| PAF_cf25 … PAF_cf5 | population attributable fraction vs counterfactual | % |
| D0 | allocated baseline natural deaths ≥ 30 y | deaths/year |
| AN_cf5_central/low/high | attributable deaths vs 5 µg/m³ | deaths/year |
| rate_AN_cf5 | AN_cf5_central per 100,000 adults ≥ 30 y | rate |
| z_* | z-scores of the four index components | – |
| vuln_index, vuln_rank | vulnerability index and rank (1 = most vulnerable) | – |
| deprivation_quintile | population quintile of −estrato_mean (5 = most deprived) | – |

`results/tables/hia_by_upz.csv` holds every attributable-death column (all counterfactuals × RR bounds).

## data/processed/
PM25_daily.csv, PM10_daily.csv (daily means, one column per station); pm25_grid.csv (x, y in
EPSG:3116, pm25, krig_sd, upz_code); upz_exposure.gpkg, upz_hia.gpkg, upz_final.gpkg (UPZ polygons
with the columns above).

## data/processed/blocks.csv (one row per urban block with residential units)
block_code, estrato_block (official block stratum, 0 = not stratified), units, units_e1…units_e6,
estrato_mean, upz_code, pm25 and krig_sd (kriging at the representative point), x, y (EPSG:3116).
