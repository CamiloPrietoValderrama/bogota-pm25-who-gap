# Methods (technical summary)

## Study area and period
Urban Bogotá: 112 UPZ with resident population (7.86 million, mean 2021–2025). Main exposure
window 2021–2025; the full record 2019–2025 is used for station trends. 2020 is outside the window
because of COVID-19 lockdown effects on emissions.

## Air-quality data
Hourly PM2.5 (and PM10) from the 19 RMCAB stations with a PM2.5 monitor, downloaded from the
Envista report service (validated hourly averages). Hour labels are hour-ending local time (UTC−5)
and are shifted to hour-start before aggregation.

* Valid day: ≥ 18 valid hours (75 %). Valid station-year: ≥ 75 % valid days.
* Station window mean: mean of the annual means of the valid years in 2021–2025.
* Exceedance: share of valid days with daily mean > 15 µg/m³ (WHO 2021 24-h AQG) and > 37 µg/m³
  (Colombian 24-h standard, Res. 2254/2017).

## Exposure model
Ordinary kriging of the 19 harmonised station means, exponential variogram with sill = sample
variance of the station means. Automatic variogram fitting with 19 points produced a flat surface
and was not used; the practical range (1–20 km) and nugget share (0 or 0.2) were chosen by
leave-one-station-out (LOSO) cross-validation: range 10 km, no nugget (LOSO RMSE 4.36 µg/m³,
MAE 2.66). Kriging was compared with IDW (power 1–3) and the global mean
(`results/tables/kriging_cv.csv`). Predictions are made on a 250 m grid in EPSG:3116 and at the
interior point of every residential block. UPZ exposure is the mean of block predictions weighted
by residential units (`exposure.upz_weighting: residential_units`); the area mean of grid cells
whose centroid falls inside the UPZ is a sensitivity scenario.

## Health impact assessment
Log-linear concentration–response function for long-term PM2.5 and natural-cause mortality in
adults ≥ 30 y: RR = 1.08 (95 % CI 1.06–1.09) per 10 µg/m³ (Chen & Hoek 2020, the systematic review
underpinning the WHO 2021 AQG).

AN = D₀ · [1 − exp(−β · max(C − C_cf, 0))], β = ln(RR)/10.

* C: UPZ mean PM2.5 2021–2025.
* C_cf: 25 (current national annual standard = WHO IT-2), 15 (national standard from 2030 under Res. 2254/2017 = WHO IT-3), 10 (IT-4), 5 µg/m³ (AQG).
* Sensitivity (planned): RR 1.095 (1.064–1.127), Orellano et al. 2024, Int J Public Health 69:1607683.
* D₀: natural deaths at age ≥ 30, mean of 2022–2024 (SDS; 2020–2021 excluded because of COVID-19
  excess mortality). Natural = every PAHO 6/67 group except external causes, by an exact label
  crosswalk (data/reference/cause_crosswalk_667.csv); missing causes are excluded and reported.
  Locality × sex × 5-year age rates are applied to each UPZ's population by age and sex
  (D₀,u = Σ r_l,a,s · P_u,a,s). Unknown sex is redistributed within locality × age.
* Age-standardised attributable rates use the urban population of Bogotá ≥ 30 y (2022–2024) as standard.
* Uncertainty (scripts/08_uncertainty.py, 1,000 Monte Carlo iterations, fixed seed): (1) exposure by
  Gaussian conditional simulation of the ordinary-kriging field, with the exact OK posterior covariance
  on a 1 km grid around residential blocks and the simulated residual added to the kriging mean at each
  block; (2) log RR ~ Normal, SE from the 95 % CI; (3) baseline deaths ~ Poisson(3-year total)/3 by UPZ.
  The sources are drawn independently and reported alone and combined. Station means are treated as
  known; their uncertainty is covered by the sensitivity analyses. Because the threshold function is
  convex, exposure uncertainty raises the expected burden above high counterfactuals (15 and 25 µg/m³)
  relative to the plug-in estimate from the smooth kriging mean.

## Vulnerability index
Mean of the z-scores of four UPZ indicators (higher = more vulnerable):

1. PM2.5 exposure;
2. % population aged < 5 or ≥ 65 y (SDP projections, mean 2021–2025);
3. public-space deficit, −ln(1 + effective public space, m²/inhabitant) (DADEP);
4. % residential units in socio-economic strata 1–2 (SDP property-stratum file, aggregated from blocks to UPZ).
   Sensitivity: locality % in the subsidised health-insurance regime (Encuesta Multipropósito 2021).

Equal weights; sensitivity to weighting and to dropping each component is planned.

A social vulnerability index (components 2–4, no exposure) is reported separately from the combined
priority index (all four).

## Hybrid exposure model with satellite data (scripts/03b_hybrid.py)
Covariates (src/bogota_pm25/covariates.py): SatPM V6.GL.03 annual PM2.5 (0.01°, mean 2021–2024,
bilinear), which combines MODIS/MISR/VIIRS AOD with GEOS-Chem and is calibrated to ground monitors with a
convolutional neural network; km of major roads within 500 m and of all main roads within 300 m
(OpenStreetMap); % industrial land within 1 km (OpenStreetMap); elevation (Copernicus GLO-30).
Candidate models, compared by leave-one-station-out (LOSO) RMSE and MAE with ordinary kriging:
(i) SatPM as published; (ii) OLS and regression kriging on 1–3 covariates; (iii) satellite offset,
SatPM + ordinary kriging of (station mean − SatPM) with the residual range (4–20 km) and nugget share
(0–0.5) chosen by LOSO. ERA5 and CAMS were not used: at the annual, intra-urban scale they vary little
across the city (CAMS ~40 km) and 19 stations cannot support more covariates.
The satellite offset model (4 km, nugget 0.5) gave the lowest LOSO error (RMSE 4.17 vs 4.36 µg/m³, MAE 2.64
vs 2.66; 2.14 vs 2.29 without Carvajal-Sevillana), but the gain is within the optimism of tuning on 19
stations, and its nugget smooths the Carvajal-Sevillana peak (UPZ Carvajal 20.4 vs 24.8 µg/m³). Land-use
covariates worsened LOSO error. Ordinary kriging, which honours every station, is kept as the main
model; the hybrid and SatPM as published are sensitivity scenarios (sensitivity.csv) and Fig. 10.
SatPM is calibrated with ground monitors that may include RMCAB stations, so its LOSO error is not fully
independent.

## Block-level population weighting
Residential units are counted per urban block (manzana) from the SDP property-stratum file (one row per
cadastral property with a residential stratum 1–6). The block code is the first six digits of the
12-digit lot code plus digits 8–9 (lot = sector(6) + '0' + block(2) + lot(3)); 97.4 % of residential
units (1,978,061 of 2,031,843) link to one of the 44,260 SDP block polygons, and 99.9 % of linked units
fall inside the urban UPZ layer after reprojection from the local "CarMAGBOG" plane to EPSG:3116.
Kriging is evaluated at each block's representative point. The UPZ exposure is the unit-weighted mean
over its blocks (`exposure.upz_weighting`; the area mean of 250 m cells is a sensitivity scenario).
UPZ population is distributed to blocks, and within blocks to strata, in proportion to residential
units, which assumes equal persons per unit within a UPZ.

## Deprivation gradient
UPZ are ranked by the unit-weighted mean socio-economic stratum (lower = more deprived) using
population-weighted fractional ranks; tied values share a rank and a quintile. For each quintile we
report population-weighted PM2.5 and crude and age-standardised attributable death rates, and we
compute population-weighted concentration indices (results/tables/concentration_indices.csv).

## Supplementary update with 2026 data (scripts/09_update_2026.py)
2026 is incomplete (data to 5 December at download) and provisional, so it is not part of the main
analysis. Each station's 2026 mean is compared with its mean over the same calendar days in the valid
years of 2021–2025, which removes the seasonal bias of a partial year. The 2026 surface uses the main
variogram and the same baseline deaths. Carvajal-Sevillana's 2026 mean is cross-checked against IDEAM's
SISAIRE (20.3 µg/m³ for January–October).
