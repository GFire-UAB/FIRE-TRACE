"""Raster processing utilities used by FIRE-TRACE."""

from __future__ import annotations

import geopandas as gpd
import numpy as np
from affine import Affine
from rasterio.features import geometry_mask
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.spatial import cKDTree
from shapely import MultiPoint

from .config import LWIR_ACTIVE_THRESHOLD, PROCESSING_MODE_THRESHOLD


def select_processing_mode(arrays: dict) -> str:
    """Classify the scene as burning or burned using the LWIR active-pixel fraction."""
    lwir = arrays["lwir"]
    valid = np.isfinite(lwir)
    if not np.any(valid):
        raise ValueError("LWIR raster does not contain valid pixels.")
    active_fraction = np.sum(lwir[valid] > LWIR_ACTIVE_THRESHOLD) / np.sum(valid)
    return "burning" if active_fraction > PROCESSING_MODE_THRESHOLD else "burned"


def compute_nbtr(arrays: dict, sigma: float) -> None:
    """Compute the Normalized Burn Thermal Ratio and store it as arrays['nbtr']."""
    nbtr_raw = (arrays["lwir"] - arrays["nir"]) / (arrays["lwir"] + arrays["nir"] + 1e-6)
    nbtr_smooth = gaussian_filter(nbtr_raw, sigma=sigma)
    min_value = np.nanmin(nbtr_smooth)
    max_value = np.nanmax(nbtr_smooth)
    nbtr_norm = (nbtr_smooth - min_value) / (max_value - min_value + 1e-6)
    nbtr_norm = np.nan_to_num(nbtr_norm, nan=0, posinf=1, neginf=0)
    arrays["nbtr"] = (nbtr_norm * 255).astype(np.uint8)


def crop_to_region_of_interest(arrays: dict, filters: dict, metadata: dict, padding: int) -> tuple[dict, dict]:
    """Crop all arrays to the bounding box of pixels satisfying the supplied filters."""
    common_shape = arrays[next(iter(arrays))].shape
    mask = np.ones(common_shape, dtype=bool)

    for band_name, conditions in filters.items():
        if band_name not in arrays:
            raise KeyError(f"Missing band for ROI filter: {band_name}")
        for operator, value in conditions.items():
            if operator == "more":
                mask &= arrays[band_name] > value
            elif operator == "less":
                mask &= arrays[band_name] < value
            elif operator == "equal":
                mask &= arrays[band_name] == value
            elif operator == "different":
                mask &= arrays[band_name] != value
            else:
                raise ValueError(f"Unsupported ROI filter operator: {operator}")

    rows, cols = np.where(mask)
    if len(rows) == 0 or len(cols) == 0:
        raise ValueError("No pixels matched the region-of-interest filters.")

    row_min = max(rows.min() - padding, 0)
    row_max = min(rows.max() + padding, common_shape[0])
    col_min = max(cols.min() - padding, 0)
    col_max = min(cols.max() + padding, common_shape[1])

    cropped_metadata = dict(metadata)
    cropped_metadata["transform"] = metadata["transform"] * Affine.translation(col_min, row_min)
    cropped_arrays = {name: value[row_min:row_max, col_min:col_max] for name, value in arrays.items()}
    return cropped_arrays, cropped_metadata


def expand_false(mask: np.ndarray, distance_pixels: int) -> np.ndarray:
    """Expand invalid areas by a fixed pixel distance."""
    distance_to_false = distance_transform_edt(mask)
    expanded = mask.copy()
    expanded[distance_to_false <= distance_pixels] = False
    return expanded


def trim_mask(mask: np.ndarray, trimming_mask: np.ndarray, distance_pixels: int) -> np.ndarray:
    """Remove detected edges close to invalid-data areas."""
    return expand_false(trimming_mask, distance_pixels) & mask


def extract_points_from_mask(mask: np.ndarray, metadata: dict) -> MultiPoint:
    """Convert non-zero mask pixels to georeferenced points."""
    rows, cols = np.where(mask > 0)
    points = [metadata["transform"] * (col, row) for row, col in zip(rows, cols)]
    if not points:
        raise ValueError("The mask does not contain any points.")
    return MultiPoint(points)


def polygon_to_mask(polygon, height: int, width: int, metadata: dict) -> np.ndarray:
    """Rasterize a polygon to the current raster grid."""
    return geometry_mask(
        geometries=[polygon.__geo_interface__],
        out_shape=(height, width),
        transform=metadata["transform"],
        invert=True,
    )


def reduce_density(points: MultiPoint, min_distance: float, crs) -> gpd.GeoDataFrame:
    """Thin a point cloud by keeping one point within each min-distance neighbourhood."""
    original_crs = crs
    work_crs = crs
    work_points = points

    if crs is not None and crs.is_geographic:
        gdf = gpd.GeoDataFrame(geometry=[points], crs=crs).to_crs(epsg=32629)
        work_crs = gdf.crs
        work_points = gdf.geometry.iloc[0]

    coords = np.array([(point.x, point.y) for point in work_points.geoms])
    if len(coords) == 0:
        raise ValueError("No coordinates available for density reduction.")

    tree = cKDTree(coords)
    selected = []
    used = set()
    for index in range(len(coords)):
        if index in used:
            continue
        neighbours = tree.query_ball_point(coords[index], r=min_distance)
        used.update(neighbours)
        selected.append(index)

    reduced = gpd.GeoDataFrame(geometry=[MultiPoint(coords[selected])], crs=work_crs)
    if original_crs is not None and work_crs != original_crs:
        reduced = reduced.to_crs(original_crs)
    return reduced
