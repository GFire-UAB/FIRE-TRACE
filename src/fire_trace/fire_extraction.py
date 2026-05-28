"""FIRE-TRACE perimeter extraction algorithms."""

from __future__ import annotations

import geopandas as gpd
import numpy as np

from . import data_processing, shape_reconstruction
from .config import (
    ALPHA_SHAPE_VALUE,
    BURNED_NBTR_ROI_THRESHOLD,
    HULL_STD_FACTOR_BY_MODE,
    LWIR_ACTIVE_THRESHOLD,
    NBTR_SIGMA_BY_MODE,
    POINT_REDUCTION_DISTANCE,
    ROI_PADDING_BY_MODE,
    TRIMMING_DISTANCE,
    edge_parameters,
)
from .finding_edges import canny_edges
from .io_handler import write_polygons


def _extract_from_arrays(
    arrays: dict,
    metadata: dict,
    output_path,
    params_edging: dict,
    mode: str,
    padding: int,
    trimming: int,
    nbtr_sigma: float,
    hull_std_factor: float,
) -> None:
    """Shared extraction implementation for burning and burned modes."""
    data_processing.compute_nbtr(arrays, sigma=nbtr_sigma)

    if mode == "burning":
        filters = {"lwir": {"more": LWIR_ACTIVE_THRESHOLD}}
    elif mode == "burned":
        filters = {"nbtr": {"more": BURNED_NBTR_ROI_THRESHOLD}}
    else:
        raise ValueError(f"Unsupported processing mode: {mode}")

    arrays_cropped, cropped_metadata = data_processing.crop_to_region_of_interest(arrays, filters, metadata, padding)
    mask_edges = np.zeros(arrays_cropped[next(iter(arrays_cropped))].shape, dtype=bool)

    for band, band_parameters in params_edging.items():
        band_edges = canny_edges(
            arrays_cropped[band],
            **edge_parameters(band_parameters),
        )
        mask_edges |= band_edges

    mask_trimmed = data_processing.trim_mask(mask_edges, arrays_cropped["trimming"], trimming)
    edge_points = data_processing.extract_points_from_mask(mask_trimmed, cropped_metadata)
    hull = shape_reconstruction.convex_hull(edge_points)
    hull_mask = data_processing.polygon_to_mask(hull, mask_trimmed.shape[0], mask_trimmed.shape[1], cropped_metadata)

    hull_nbtr = hull_mask.astype(np.uint8) * arrays_cropped["nbtr"]
    values = hull_nbtr[hull_mask]
    mean_value = np.nanmean(values)
    std_value = np.nanstd(values)
    mask_trimmed[hull_nbtr > mean_value + hull_std_factor * std_value] = True

    points = data_processing.extract_points_from_mask(mask_trimmed, cropped_metadata)
    reduced_points = data_processing.reduce_density(points, min_distance=POINT_REDUCTION_DISTANCE, crs=cropped_metadata["crs"])
    polygons = shape_reconstruction.concave_hulls(reduced_points, alpha=ALPHA_SHAPE_VALUE)

    polygon_gdf = gpd.GeoDataFrame(geometry=polygons, crs=cropped_metadata["crs"])
    edge_gdf = gpd.GeoDataFrame(geometry=[edge_points], crs=cropped_metadata["crs"])
    filtered = gpd.sjoin(polygon_gdf, edge_gdf, how="inner", predicate="intersects")
    write_polygons(filtered.geometry, cropped_metadata["crs"], output_path)


def fire_extraction_burning(
    arrays: dict,
    metadata: dict,
    output_path,
    params_edging: dict,
    padding: int = ROI_PADDING_BY_MODE["burning"],
    trimming: int = TRIMMING_DISTANCE,
) -> None:
    """Extract a perimeter for a burning scene using LWIR and NBTR edges."""
    _extract_from_arrays(
        arrays=arrays,
        metadata=metadata,
        output_path=output_path,
        params_edging=params_edging,
        mode="burning",
        padding=padding,
        trimming=trimming,
        nbtr_sigma=NBTR_SIGMA_BY_MODE["burning"],
        hull_std_factor=HULL_STD_FACTOR_BY_MODE["burning"],
    )


def fire_extraction_burned(
    arrays: dict,
    metadata: dict,
    output_path,
    params_edging: dict,
    padding: int = ROI_PADDING_BY_MODE["burned"],
    trimming: int = TRIMMING_DISTANCE,
) -> None:
    """Extract a perimeter for a burned scene using NBTR edges."""
    _extract_from_arrays(
        arrays=arrays,
        metadata=metadata,
        output_path=output_path,
        params_edging=params_edging,
        mode="burned",
        padding=padding,
        trimming=trimming,
        nbtr_sigma=NBTR_SIGMA_BY_MODE["burned"],
        hull_std_factor=HULL_STD_FACTOR_BY_MODE["burned"],
    )
