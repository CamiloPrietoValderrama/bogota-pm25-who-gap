"""Spatial covariates for the hybrid exposure model, evaluated at arbitrary points (EPSG:3116).

sat_pm25            SatPM V6.GL.03 annual PM2.5, mean 2021–2024, bilinear at 0.01°
major_road_km_500m  km of motorway/trunk/primary (incl. links) within 500 m, per km²
all_road_km_300m    km of motorway…tertiary (incl. links) within 300 m, per km²
industrial_pct_1km  % of the 1 km disc covered by OSM landuse=industrial
elevation_m         Copernicus GLO-30 DEM
"""
from __future__ import annotations

import json
import zipfile

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import xarray as xr
from pyproj import Transformer
from scipy.interpolate import RegularGridInterpolator
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from .common import CFG, path

CRS = CFG["exposure"]["crs"]
MAJOR = {"motorway", "trunk", "primary"}
_to_ll = Transformer.from_crs(CRS, 4326, always_xy=True)
_to_xy = Transformer.from_crs(4326, CRS, always_xy=True)


def _osm():
    with zipfile.ZipFile(path("osm_zip")) as z:
        j = json.load(z.open(CFG["paths"]["osm_member"]))
    roads, ind = [], []
    for e in j["elements"]:
        t = e.get("tags", {})
        if e["type"] == "way" and "highway" in t:
            xy = np.array(_to_xy.transform([p["lon"] for p in e["geometry"]], [p["lat"] for p in e["geometry"]])).T
            roads.append((t["highway"].replace("_link", ""), LineString(xy)))
        elif t.get("landuse") == "industrial":
            rings = [e["geometry"]] if e["type"] == "way" else \
                    [m["geometry"] for m in e.get("members", []) if m.get("role") == "outer" and "geometry" in m]
            for r in rings:
                if len(r) >= 4:
                    xy = np.array(_to_xy.transform([p["lon"] for p in r], [p["lat"] for p in r])).T
                    pg = Polygon(xy)
                    ind.append(pg if pg.is_valid else pg.buffer(0))
    return roads, unary_union(ind)


def _densify(lines, step):
    pts = []
    for ln in lines:
        n = max(int(ln.length // step), 1)
        d = (np.arange(n) + 0.5) * ln.length / n
        pts.append(np.array([ln.interpolate(v).coords[0] for v in d]))
    return np.vstack(pts), step


def covariates(x: np.ndarray, y: np.ndarray) -> pd.DataFrame:
    step = CFG["hybrid"]["densify_m"]
    out = pd.DataFrame(index=range(len(x)))
    # satellite
    s = xr.open_dataset(path("satellite")).PM25.mean("year")
    f = RegularGridInterpolator((s.lat.values, s.lon.values), s.values, bounds_error=False, fill_value=np.nan)
    lon, lat = _to_ll.transform(x, y)
    out["sat_pm25"] = f(np.c_[lat, lon])
    # roads
    roads, ind = _osm()
    pts = np.c_[x, y]
    for name, classes, r in [("major_road_km_500m", MAJOR, 500),
                             ("all_road_km_300m", None, 300)]:
        rp, _ = _densify([g for c, g in roads if classes is None or c in classes], step)
        n = np.array([len(v) for v in cKDTree(rp).query_ball_point(pts, r)])
        out[name] = n * step / 1000 / (np.pi * (r / 1000) ** 2)
    # industrial area share in 1 km disc, from a 25 m lattice of points inside industrial polygons
    g = 25
    minx, miny, maxx, maxy = ind.bounds
    gx, gy = np.meshgrid(np.arange(minx, maxx, g) + g / 2, np.arange(miny, maxy, g) + g / 2)
    lat_pts = gpd.GeoSeries(gpd.points_from_xy(gx.ravel(), gy.ravel()))
    inside = np.c_[gx.ravel(), gy.ravel()][lat_pts.within(ind).values]
    n = np.array([len(v) for v in cKDTree(inside).query_ball_point(pts, 1000)])
    out["industrial_pct_1km"] = 100 * n * g * g / (np.pi * 1000 ** 2)
    # elevation
    with rasterio.open(path("dem")) as r:
        out["elevation_m"] = np.array([v[0] for v in r.sample(zip(lon, lat))], dtype=float)
    return out
