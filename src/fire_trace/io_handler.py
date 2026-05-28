"""Input and output helpers for geospatial rasters and shapefiles."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import reproject


def load_data(lwir_path: str | Path, rgbn_path: str | Path) -> tuple[dict, dict]:
    """Load LWIR and the NIR band from RGBN, resampled to the LWIR grid."""
    lwir_path = Path(lwir_path)
    rgbn_path = Path(rgbn_path)

    with rasterio.open(rgbn_path) as src_rgbn, rasterio.open(lwir_path) as src_lwir:
        if src_rgbn.crs != src_lwir.crs:
            raise ValueError("CRS mismatch. Reproject the inputs externally before running FIRE-TRACE.")
        if src_rgbn.count < 4:
            raise ValueError(f"RGBN raster must contain at least four bands: {rgbn_path}")

        nir = np.empty((src_lwir.height, src_lwir.width), dtype=np.float32)
        reproject(
            source=src_rgbn.read(4),
            destination=nir,
            src_transform=src_rgbn.transform,
            src_crs=src_rgbn.crs,
            dst_transform=src_lwir.transform,
            dst_crs=src_lwir.crs,
            dst_nodata=np.nan,
            resampling=Resampling.bilinear,
        )

        lwir = src_lwir.read(1).astype(np.float32)
        lwir_mask = src_lwir.read_masks(1).astype(bool)
        nir_mask = ~np.isnan(nir)
        valid_mask = lwir_mask & nir_mask

        arrays = {
            "lwir": np.where(valid_mask, lwir, np.nan),
            "nir": np.where(valid_mask, nir, np.nan),
            "trimming": valid_mask,
        }
        metadata = {"crs": src_lwir.crs, "transform": src_lwir.transform}
        return arrays, metadata


def read_polygons_from_shapefile(shapefile_path: str | Path, target_crs=None):
    """Read a shapefile, optionally reproject it, and dissolve all features."""
    gdf = gpd.read_file(shapefile_path)
    if gdf.empty:
        raise ValueError(f"No geometries found in shapefile: {shapefile_path}")
    if target_crs is not None and gdf.crs != target_crs:
        gdf = gdf.to_crs(target_crs)
    return gdf.geometry.union_all() if hasattr(gdf.geometry, "union_all") else gdf.unary_union


def write_polygons(polygons, crs, output_path: str | Path) -> None:
    """Write one or more polygons to a shapefile."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    gdf = gpd.GeoDataFrame(geometry=list(polygons), crs=crs)
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notnull()]
    if gdf.empty:
        raise ValueError("No valid polygons were generated.")
    gdf.to_file(output_path)
