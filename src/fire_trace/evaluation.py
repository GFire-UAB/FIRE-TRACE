"""Evaluation metrics for extracted wildfire perimeters."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import MultiPolygon, Polygon

import geopandas as gpd



def dice_sorensen_coefficient(poly_real, poly_sim) -> float:
    """Compute the Sørensen-Dice coefficient."""
    intersection = poly_real.intersection(poly_sim).area
    total = poly_real.area + poly_sim.area
    return 1.0 if total == 0 and intersection == 0 else (2 * intersection / total if total > 0 else 0.0)


def probability_of_detection(poly_real, poly_sim) -> float:
    """Compute probability of detection using the reference and simulated areas."""
    hits = poly_real.intersection(poly_sim).area
    misses = poly_real.area - hits
    return hits / (hits + misses) if (hits + misses) > 0 else 1.0


def false_alarm_ratio(poly_real, poly_sim) -> float:
    """Compute the false alarm ratio."""
    hits = poly_real.intersection(poly_sim).area
    false_alarms = poly_sim.area - hits
    return false_alarms / (hits + false_alarms) if (hits + false_alarms) > 0 else 0.0


def f2_score(pod_value: float, far_value: float) -> float:
    """Compute the spatial F2 score from recall and false alarm ratio."""
    recall = pod_value
    precision = 1 - far_value
    beta_squared = 4
    if precision + recall == 0:
        return 0.0
    return (1 + beta_squared) * precision * recall / (beta_squared * precision + recall)


def _largest_polygon(geometry):
    if geometry.is_empty:
        return None
    if isinstance(geometry, Polygon):
        return geometry
    if isinstance(geometry, MultiPolygon):
        return max(geometry.geoms, key=lambda polygon: polygon.area)
    return None


def _polygon_points(polygon) -> np.ndarray:
    if polygon is None or polygon.is_empty:
        return np.zeros((0, 2))
    points = [np.array(polygon.exterior.coords)]
    for interior in polygon.interiors:
        points.append(np.array(interior.coords))
    return np.vstack(points)


def normalized_hausdorff_similarity(poly_real, poly_sim) -> float:
    """Compute HD_norm = 1 - HD / dmax for the largest polygons."""
    real = _largest_polygon(poly_real)
    sim = _largest_polygon(poly_sim)
    pts_real = _polygon_points(real)
    pts_sim = _polygon_points(sim)
    if len(pts_real) == 0 or len(pts_sim) == 0:
        return 0.0

    tree_real = cKDTree(pts_real)
    tree_sim = cKDTree(pts_sim)
    d_sim_to_real, _ = tree_real.query(pts_sim, k=1)
    d_real_to_sim, _ = tree_sim.query(pts_real, k=1)
    hd = max(d_sim_to_real.max(), d_real_to_sim.max())
    dmax = _combined_bbox_diagonal(real, sim)
    return max(0.0, 1.0 - hd / dmax) if dmax > 0 else 1.0


def normalized_assd_similarity(poly_real, poly_sim) -> float:
    """Compute ASSD_norm = 1 - ASSD / dmax for the largest polygons."""
    real = _largest_polygon(poly_real)
    sim = _largest_polygon(poly_sim)
    pts_real = _polygon_points(real)
    pts_sim = _polygon_points(sim)
    if len(pts_real) == 0 or len(pts_sim) == 0:
        return 0.0

    tree_real = cKDTree(pts_real)
    tree_sim = cKDTree(pts_sim)
    d_sim_to_real, _ = tree_real.query(pts_sim, k=1)
    d_real_to_sim, _ = tree_sim.query(pts_real, k=1)
    assd_value = (d_sim_to_real.mean() + d_real_to_sim.mean()) / 2.0
    dmax = _combined_bbox_diagonal(real, sim)
    return max(0.0, 1.0 - assd_value / dmax) if dmax > 0 else 1.0


def _combined_bbox_diagonal(poly_real, poly_sim) -> float:
    minx = min(poly_real.bounds[0], poly_sim.bounds[0])
    miny = min(poly_real.bounds[1], poly_sim.bounds[1])
    maxx = max(poly_real.bounds[2], poly_sim.bounds[2])
    maxy = max(poly_real.bounds[3], poly_sim.bounds[3])
    return float(np.hypot(maxx - minx, maxy - miny))


def _read_and_dissolve(path: str | Path, target_crs=None):
    """Read and dissolve geometries from a shapefile."""
    gdf = gpd.read_file(path)
    if gdf.empty:
        raise ValueError(f"No geometries found in shapefile: {path}")
    if target_crs is not None and gdf.crs != target_crs:
        gdf = gdf.to_crs(target_crs)
    geometry = gdf.geometry.union_all() if hasattr(gdf.geometry, "union_all") else gdf.unary_union
    return geometry, gdf.crs


def compute_metrics(reference_shp: str | Path, extracted_shp: str | Path) -> dict[str, float]:
    """Compute only the metrics reported in the paper: HD_norm, ASSD_norm, F2, and SC."""
    reference, reference_crs = _read_and_dissolve(reference_shp)
    extracted, _ = _read_and_dissolve(extracted_shp, target_crs=reference_crs)
    pod = probability_of_detection(reference, extracted)
    far = false_alarm_ratio(reference, extracted)
    return {
        "hd_norm": normalized_hausdorff_similarity(reference, extracted),
        "assd_norm": normalized_assd_similarity(reference, extracted),
        "f2": f2_score(pod, far),
        "sc": dice_sorensen_coefficient(reference, extracted),
    }


def radar_area(metrics: dict[str, float], metric_names: list[str] | tuple[str, ...] = ("hd_norm", "assd_norm", "f2", "sc")) -> float:
    """Compute the artificial radar-plot area used to rank parameter configurations."""
    values = [metrics[name] for name in metric_names]
    if len(values) < 3:
        return 0.0
    area = 0.0
    x0, y0 = values[0], 0.0
    for index in range(1, len(values) - 1):
        x1, y1 = 0.0, values[index]
        x2, y2 = values[index + 1], values[index + 1]
        area += abs(x0 * (y1 - y2) + x1 * (y2 - y0) + x2 * (y0 - y1)) / 2.0
    return area
