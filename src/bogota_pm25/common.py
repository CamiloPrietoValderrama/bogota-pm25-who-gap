"""Shared configuration, paths, metadata and loaders."""
from __future__ import annotations

import io
import shutil
import subprocess
import tempfile
import unicodedata
import zipfile
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
CFG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))


def path(key: str) -> Path:
    p = ROOT / CFG["paths"][key]
    if key in ("processed", "tables", "figures"):
        p.mkdir(parents=True, exist_ok=True)
    return p


# --- Station metadata -------------------------------------------------------
# code, column name in the RMCAB export, full name, lon, lat (WGS84), Envista station id
STATIONS = pd.DataFrame(
    [
        ("CDAR", "Centro de Alto Rendimiento", "Centro de Alto Rendimiento", -74.083967, 4.658479, 5),
        ("GYR", "Guaymaral", "Guaymaral", -74.043783, 4.783746, 8),
        ("KEN", "Kennedy", "Kennedy", -74.161333, 4.625062, 9),
        ("LFR", "Las Ferias", "Las Ferias", -74.082483, 4.690713, 6),
        ("PTE", "Puente Aranda", "Puente Aranda", -74.117483, 4.631779, 13),
        ("MAM", "MinAmbiente", "MinAmbiente", -74.066867, 4.625562, 17),
        ("SCR", "San Cristobal", "San Cristóbal", -74.0838, 4.572662, 24),
        ("MOV2", "Movil Fontibon", "Móvil Fontibón", -74.1485, 4.668, 39),
        ("MOV", "Movil 7ma", "Móvil 7ma", -74.061556, 4.645194, 26),
        ("SUB", "Suba", "Suba", -74.093483, 4.761363, 11),
        ("TUN", "Tunal", "Tunal", -74.130967, 4.576296, 4),
        ("COL", "Colina", "Colina", -74.069472, 4.737194, 38),
        ("USQ", "Usaquen", "Usaquén", -74.030417, 4.710363, 1),
        ("CBV", "Ciudad Bolivar", "Ciudad Bolívar", -74.166278, 4.577806, 37),
        ("USM", "Usme", "Usme", -74.117139, 4.532056, 32),
        ("JAZ", "Jazmin", "Jazmín", -74.114944, 4.6085, 34),
        ("FTB", "Fontibon", "Fontibón", -74.143819, 4.678242, 30),
        ("BOL", "Bolivia", "Bolivia", -74.125883, 4.735879, 27),
        ("CSE", "Carvajal - Sevillana", "Carvajal-Sevillana", -74.148583, 4.595629, 3),
    ],
    columns=["code", "column", "name", "lon", "lat", "envista_id"],
)

# % of the urban population enrolled in the subsidised health-insurance regime,
# by locality code. Source: DANE / SDP, Encuesta Multipropósito 2021.
PCT_SUBSIDISED = {
    1: 8.0, 2: 6.3, 3: 35.4, 4: 30.6, 5: 38.2, 6: 29.1, 7: 28.8, 8: 20.3, 9: 10.6,
    10: 14.3, 11: 11.3, 12: 12.4, 13: 4.7, 14: 29.2, 15: 18.0, 16: 14.2, 17: 29.2,
    18: 32.0, 19: 37.3,
}


def norm(s: str) -> str:
    """Accent-free lower-case key for joining locality names across sources."""
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()


# --- Loaders ----------------------------------------------------------------
def load_hourly(pollutant: str = "PM25") -> pd.DataFrame:
    """Hourly RMCAB export -> DataFrame indexed by hour *start* (local time, UTC-5).

    The Envista export labels each hour by its end (01:00 … 24:00)."""
    f = path("pm25_hourly" if pollutant == "PM25" else "pm10_hourly")
    d = pd.read_csv(f)
    lab = d["fecha_hora"]
    t = pd.to_datetime(lab.str.replace(" 24:00", " 00:00"), format="%d-%m-%Y %H:%M")
    t = t.where(~lab.str.contains(" 24:00"), t + pd.Timedelta(days=1))
    d.index = t - pd.Timedelta(hours=1)
    d.index.name = "hour_start"
    return d.drop(columns="fecha_hora").apply(pd.to_numeric, errors="coerce")


def load_upz() -> gpd.GeoDataFrame:
    """112 urban UPZ polygons with effective public space (m²/inhabitant... see data dictionary)."""
    with zipfile.ZipFile(path("upz_zip")) as z:
        raw = z.read(CFG["paths"]["upz_member"])
    g = gpd.read_file(io.BytesIO(raw)).to_crs(CFG["exposure"]["crs"])
    g["upz_code"] = g["CODIGO_UPZ"].astype(int)
    return g.rename(columns={"NOMBRE": "upz_name_src", "EPE__m2_ha": "epe"})[
        ["upz_code", "upz_name_src", "epe", "geometry"]
    ]


def _read_ods(f: Path, header: int) -> pd.DataFrame:
    try:
        return pd.read_excel(f, header=header, engine="odf")
    except ImportError:
        # Fallback: convert with LibreOffice if odfpy is unavailable.
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if soffice is None:
            raise
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([soffice, "--headless", "--convert-to", "xlsx", "--outdir", tmp, str(f)],
                           check=True, capture_output=True)
            return pd.read_excel(Path(tmp) / (f.stem + ".xlsx"), header=header)


def load_population() -> pd.DataFrame:
    """Mean population by UPZ over the exposure window, with age groups used downstream."""
    p = _read_ods(path("population"), header=4)
    w0, w1 = CFG["period"]["window_start"], CFG["period"]["window_end"]
    p = p[p["AÑO"].between(w0, w1)].copy()
    p["upz_code"] = p["Código UPZ"].astype(int)

    def lower_age(c: str):
        part = c.split("_")[1] if c.startswith("Total_") else ""
        return int(part[:2]) if part[:2].isdigit() else None

    age_cols = {c: lower_age(c) for c in p.columns if lower_age(c) is not None}
    p["pop"] = p["Total"]
    p["pop_u5"] = p["Total_0_4"]
    p["pop_65plus"] = p[[c for c, a in age_cols.items() if a >= 65]].sum(axis=1)
    p["pop_30plus"] = p[[c for c, a in age_cols.items() if a >= CFG["hia"]["min_age"]]].sum(axis=1)
    keys = ["upz_code", "Código Localidad", "Nombre Localidad", "Nombre UPZ"]
    out = p.groupby(keys)[["pop", "pop_u5", "pop_65plus", "pop_30plus"]].mean().reset_index()
    return out.rename(columns={"Código Localidad": "loc_code", "Nombre Localidad": "locality",
                               "Nombre UPZ": "upz_name"})


def station_points() -> gpd.GeoDataFrame:
    g = gpd.GeoDataFrame(STATIONS.copy(), geometry=gpd.points_from_xy(STATIONS.lon, STATIONS.lat), crs=4326)
    g = g.to_crs(CFG["exposure"]["crs"])
    g["X"], g["Y"] = g.geometry.x, g.geometry.y
    return g


def zscore(s: pd.Series) -> pd.Series:
    return (s - s.mean()) / s.std()


def wmean(x, w) -> float:
    return float(np.average(x, weights=w))


def load_blocks() -> gpd.GeoDataFrame:
    """Urban blocks (manzanas) with residential units and socio-economic stratum (SDP, 2025).

    Residential units = cadastral properties with a residential stratum 1–6 in the SDP
    property-stratum file (one row per property). Lot code = sector(6) + '0' + block(2) + lot(3),
    so the block code is lot[:6] + lot[7:9]. Returns block representative points in the analysis CRS
    with: block_code, estrato_block (official block stratum, 0 = not stratified),
    units, estrato_mean (unit-weighted), units_e1..units_e6.
    """
    with zipfile.ZipFile(path("properties_zip")) as z, z.open(CFG["paths"]["properties_member"]) as f:
        p = pd.read_csv(f, sep=";", dtype={"ESoCLote": str, "ESoChip": str, "ESoEstrato": int},
                        encoding="utf-8-sig")
    assert p.ESoCLote.str.len().eq(12).all() and p.ESoCLote.str[6].eq("0").all(), "unexpected lot code format"
    p = p[p.ESoEstrato.between(1, 6)]
    p["block_code"] = p.ESoCLote.str[:6] + p.ESoCLote.str[7:9]
    u = pd.crosstab(p.block_code, p.ESoEstrato).reindex(columns=range(1, 7), fill_value=0)
    u.columns = [f"units_e{c}" for c in u.columns]
    u["units"] = u.sum(axis=1)
    u["estrato_mean"] = sum(c * u[f"units_e{c}"] for c in range(1, 7)) / u.units
    b = gpd.read_file(path("blocks"), columns=["CODIGO_MANZANA", "ESTRATO"])
    b = b.rename(columns={"CODIGO_MANZANA": "block_code", "ESTRATO": "estrato_block"})
    b["geometry"] = b.geometry.representative_point()
    b = b.to_crs(CFG["exposure"]["crs"]).merge(u.reset_index(), on="block_code", how="left")
    b.attrs["units_unmatched"] = int(u.units[~u.index.isin(b.block_code)].sum())
    b.attrs["units_total"] = int(u.units.sum())
    for c in [*u.columns]:
        if c != "estrato_mean":
            b[c] = b[c].fillna(0).astype(int)
    return b
