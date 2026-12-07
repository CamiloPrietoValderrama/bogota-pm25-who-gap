# Independent methods review: checklist

Purpose: an independent second review of the code and assumptions before manuscript drafting.
Reviewers should read `docs/methods.md`, `config.yaml` and the scripts. For each item, the review should state:

* agree, minor concern, or major concern;
* the reason;
* a concrete alternative with a reference, where one exists.

## A. Data and QC
1. Is converting hour-ending labels (01:00–24:00) to hour-start before the daily aggregation correct (`common.load_hourly`)?
2. Are the completeness rules (≥ 18 h per day, ≥ 75 % of days per year) appropriate? Do they match WHO and US EPA practice?
3. The station window mean is the mean of the annual means for valid years only. Are there biases when a station is missing different years? (CSE is missing 2022–2023, MOV2 2021, COL 2021 and 2025, USQ 2021.)
4. Should 2020 (COVID-19 lockdown) be part of any sensitivity analysis?

## B. Exposure model
5. The variogram is fixed: exponential, range 6 km, no nugget, with sill equal to the sample variance. It was chosen by LOSO among a small grid of options (`kriging_cv.csv`). Is this defensible with n = 19? Would a likelihood or REML fit, or universal kriging with a covariate, be preferable?
6. CSE (32.8 µg/m³) is a local hotspot and dominates the cross-validation error. Are there risks in letting a single station drive the surface in Kennedy, Bosa and Ciudad Bolívar?
7. UPZ exposure is the mean of 250 m cells whose centroid falls in the UPZ. Should it be population-weighted within the UPZ, for example with manzana-level population?
8. Is the plan to replace or complement kriging adequate? The plan is a land-use regression or hybrid model with satellite AOD, CAMS reanalysis, ERA5 meteorology and land use.

## C. Health impact assessment
9. RR = 1.08 (1.06–1.09) per 10 µg/m³ for natural mortality at age ≥ 30 (Chen & Hoek 2020). Is this appropriate for a Latin American city? Should a sensitivity analysis use GEMM or GBD MR-BRT functions?
10. Is the log-linear form, with a zero effect below the counterfactual, correctly implemented (`04_hia.py`)?
11. Baseline deaths come from 2022–2024 locality data and are allocated to UPZ by population aged ≥ 30. This removes between-UPZ variation in baseline rates within a locality. How should this be described or improved?
12. Natural deaths are defined by excluding external causes with a regular expression on the 6/67 cause list (`04_hia.py`). Is the pattern complete and specific?
13. Uncertainty currently comes only from the RR. How should the kriging variance be propagated (Monte Carlo design)?

## D. Vulnerability index and equity
14. Are the four components and equal weights reasonable? Is the public-space deficit transform, −ln(1 + EPE), sensible?
15. Deprivation is measured at locality level and assigned to all UPZ in a locality. Is this ecological mismatch acceptable? A planned alternative is socioeconomic estrato by block.
16. Exposure by deprivation quintile is not monotonic: Q1–2 ≈ 14.3–14.4 and Q3–5 ≈ 15.8–16.8 µg/m³. Is quintile analysis the right summary? Would a concentration index or Gini-type measure be better?

## E. Reproducibility and code quality
17. Does `python run_all.py` reproduce `results/` exactly from `data/raw/`?
18. Are there hard-coded values that should be in `config.yaml`? (Examples are the station coordinates and the % subsidised by locality in `common.py`.)
19. Any bugs, silent failures or unit errors?

## F. Framing
20. Is the "compliant but harmful" framing supported by the results? The results are 0 deaths at the national standard and about 2,500 deaths per year at the WHO AQG. Is anything overstated?
