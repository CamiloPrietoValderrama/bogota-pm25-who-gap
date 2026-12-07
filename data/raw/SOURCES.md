# Raw data sources

All files were downloaded on 2026-12-06 (America/Bogota) and are archived here unchanged.

| SHA-256 | File | Bytes | Publisher | Access |
|---|---|---|---|---|
| `dde8b8ab99e168fac7ece4f91fc978c97919003014071788c2b12d8a6a2fa8ac` | `mortality/SDS_mortalidad_causa_localidad_2005_2025.csv` | 35,214,404 | Secretaría Distrital de Salud (SDS) | https://datosabiertos.bogota.gov.co/dataset/mortalidad-en-bogota-d-c (resource b12e3b26-2b37-4e6b-b819-3c890ce6394c, published as osb_demografia-causasmortalidadin.csv, renamed here; CC BY 4.0) |
| `a7ad5aad19081af63d85bfc5ff80db5d066030d2a06e6a88df71ba9eb2dbe4eb` | `population/202503_upz_proyeccion_retroproyeccion_poblacion_2005_2035.ods` | 1,954,607 | Secretaría Distrital de Planeación (SDP) | https://datosabiertos.bogota.gov.co/dataset/proyecciones-y-retroproyecciones-de-poblacion-2005-2035 (resource 96583ea9-9c0b-40c3-9797-156d173eb734; CC BY 4.0) |
| `ef567cab2494ca6370d4d51338e68b38778bd1ab52e3c64e2d55d29364b7d2be` | `public_space/upz_indicador_espacio_publico_geojson.zip` | 867,343 | Departamento Administrativo de la Defensoría del Espacio Público (DADEP) | https://datosabiertos.bogota.gov.co, effective public space indicator by UPZ (GeoJSON, published by DADEP) |
| `11fe2a868e8881d42fa4a47c2026e260fe56df7102a0c892a8e2fe13633eb88c` | `rmcab/RMCAB_PM10_horario_2019-2025.csv` | 5,211,638 | Secretaría Distrital de Ambiente (SDA), Red de Monitoreo de Calidad del Aire de Bogotá (RMCAB) | http://rmcab.ambientebogota.gov.co, Envista report API; see scripts/01_download_rmcab.js |
| `8d4ddb3cb29f47d60f132fbcd9de787cf2addbef952e4ddc22488704a41a6bfa` | `rmcab/RMCAB_PM25_horario_2019-2025.csv` | 4,572,552 | Secretaría Distrital de Ambiente (SDA), Red de Monitoreo de Calidad del Aire de Bogotá (RMCAB) | http://rmcab.ambientebogota.gov.co, Envista report API; see scripts/01_download_rmcab.js |
| `8eabb8620dd71f2d5316ab4dd08e64798456fe9b019aaa4174264793f871c708` | `stratification/esoc.zip` | 14,727,242 | Secretaría Distrital de Planeación (SDP) | https://datosabiertos.bogota.gov.co, socio-economic stratum by cadastral property (Esoc.csv: lot code, CHIP, stratum; one row per property; CC BY 4.0) |
| `3b8cb4d1f1c92eef09f88250c5fef290978fd0f1cd2d9924f18f44b5a99faba5` | `stratification/manzanaestratificacion.gpkg` | 39,698,432 | Secretaría Distrital de Planeación (SDP) | https://datosabiertos.bogota.gov.co, urban blocks with socio-economic stratum (layer ManzanaEstratificacion, 44,260 blocks, local CRS "CarMAGBOG"; CC BY 4.0) |
| `ebac85596f12ab8e5ca5fd84dea5c04baf85a51c1d76bb60198df23dd2238834` | `dem/copernicus_dem_glo30_bogota.tif` | 5,019,054 | Copernicus DEM GLO-30 (ESA / Airbus; © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018, provided under COPERNICUS by the European Union and ESA) | https://copernicus-dem-30m.s3.amazonaws.com/, tiles N04 W075 and N04 W074, merged and clipped by scripts/01_download_covariates.py |
| `7f0acb60c672fdc9eeb9fedd098cd56c186861ea0d89af391a7a9da9a1089a9e` | `osm/osm_bogota_roads_industrial_20261207.zip` | 2,741,978 | OpenStreetMap contributors (ODbL 1.0) | Overpass API, query in scripts/01_download_covariates.py, osm_base 2026-12-07T02:34:14Z |
| `eb0bef5c2c679dde75fbc1c4e7e313e4e9cba44f08137aeb8dd6fa783dfb1786` | `satellite/satpm_v6gl03_bogota_2021_2024.nc` | 39,739 | Atmospheric Composition Analysis Group, Washington University in St. Louis: SatPM V6.GL.03 (Shen et al. 2024, ACS ES&T Air; CC BY 4.0) | https://satpmdata.s3.amazonaws.com/V6GL03/CNNPM25/Annual/SA/ (2021–2024 annual files), clipped by scripts/01_download_covariates.py |

The two stratification files and the hybrid-model covariates (dem, osm, satellite) were obtained on 2026-12-07.

Hourly RMCAB values are the validated averages served by the portal on the download date; SDA may revise values later.
