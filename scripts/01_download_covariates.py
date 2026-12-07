"""01 — Provenance of the hybrid-model covariates (run once; outputs are archived in data/raw).

1. SatPM V6.GL.03 annual PM2.5 (WashU ACAG; CC BY 4.0), South America files 2021–2024 from the public
   bucket https://satpmdata.s3.amazonaws.com/V6GL03/CNNPM25/Annual/SA/, clipped to Bogotá.
2. Copernicus DEM GLO-30 tiles N04 W075 and N04 W074 from https://copernicus-dem-30m.s3.amazonaws.com/,
   merged and clipped to Bogotá.
3. OpenStreetMap (ODbL): Overpass API query below, run on 2026-12-07 (osm_base 2026-12-07T02:34:14Z);
   the JSON answer is archived zipped. Overpass is queried from a browser because some networks block it.

   [out:json][timeout:180];(way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$"]
   (4.45,-74.25,4.85,-73.98);way["landuse"="industrial"](4.45,-74.25,4.85,-73.98);
   relation["landuse"="industrial"](4.45,-74.25,4.85,-73.98););out geom;
"""
import _bootstrap  # noqa: F401
import sys, tempfile, urllib.request
from pathlib import Path
import rasterio, xarray as xr
from rasterio.merge import merge
from bogota_pm25.common import path

BBOX = (-74.30, 4.40, -73.95, 4.90)
tmp = Path(tempfile.mkdtemp())
if "--satellite" in sys.argv or "--all" in sys.argv:
    ds = []
    for y in range(2021, 2025):
        f = tmp / f"V6GL03.CNNPM25.SA.{y}01-{y}12.nc"
        urllib.request.urlretrieve(f"https://satpmdata.s3.amazonaws.com/V6GL03/CNNPM25/Annual/SA/{f.name}", f)
        d = xr.open_dataset(f).PM25.sel(lat=slice(BBOX[1], BBOX[3]), lon=slice(BBOX[0], BBOX[2])).load()
        ds.append(d.expand_dims(year=[y]))
    o = xr.concat(ds, "year").to_dataset(name="PM25")
    o.attrs.update(source="SatPM V6.GL.03 annual CNN PM2.5 (Shen et al. 2024), clipped to lon -74.30..-73.95, lat 4.40..4.90",
                   licence="CC BY 4.0")
    o.to_netcdf(path("satellite"))
if "--dem" in sys.argv or "--all" in sys.argv:
    src = []
    for t in ("W075", "W074"):
        n = f"Copernicus_DSM_COG_10_N04_00_{t}_00_DEM"
        urllib.request.urlretrieve(f"https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif", tmp / f"{n}.tif")
        src.append(rasterio.open(tmp / f"{n}.tif"))
    arr, tr = merge(src, bounds=BBOX)
    prof = src[0].profile
    prof.update(height=arr.shape[1], width=arr.shape[2], transform=tr, compress="deflate", predictor=3, tiled=True, driver="GTiff")
    with rasterio.open(path("dem"), "w", **prof) as d:
        d.write(arr)
