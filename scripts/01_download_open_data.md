# 01 — Open-data inputs

The three non-RMCAB inputs are public files from the Bogotá District open-data
portal. They were downloaded manually on **2026-12-06** and are included in
`data/raw/` so that the pipeline runs offline. SHA-256 checksums are in
`data/raw/SOURCES.md`; `python scripts/00_check_inputs.py` verifies them.

| File | Publisher | Portal entry |
|---|---|---|
| `population/202503_upz_proyeccion_retroproyeccion_poblacion_2005_2035.ods` | Secretaría Distrital de Planeación (SDP) | Population projections and back-projections by UPZ, 2005–2035 (March 2025 release) |
| `public_space/upz_indicador_espacio_publico_geojson.zip` | Departamento Administrativo de la Defensoría del Espacio Público (DADEP) | Effective public space indicator by UPZ (GeoJSON) |
| `mortality/SDS_mortalidad_causa_localidad_2005_2025.csv` | Secretaría Distrital de Salud (SDS), Observatorio de Salud de Bogotá | Deaths by cause, sex, age group and locality, 2005–2025 (resource `b12e3b26-2b37-4e6b-b819-3c890ce6394c`) |

Portal: <https://datosabiertos.bogota.gov.co>. If a file is replaced upstream,
the checksum test will fail; keep the archived copy for exact replication.
