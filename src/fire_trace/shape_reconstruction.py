"""Geometric reconstruction utilities."""

from __future__ import annotations

from alpha_shapes import Alpha_Shaper
from shapely.geometry import Polygon


def convex_hull(points):
    """Return the convex hull of a point set."""
    return points.convex_hull


def concave_hulls(points_gdf, alpha: float = 60):
    """Build concave hull polygons from a GeoDataFrame containing a MultiPoint geometry."""
    points = points_gdf.geometry.get_coordinates(index_parts=True)
    alpha_shape = Alpha_Shaper(points).get_shape(alpha=alpha)
    polygons = list(alpha_shape.geoms) if hasattr(alpha_shape, "geoms") else [alpha_shape]
    return [Polygon(p.exterior) if isinstance(p, Polygon) else p for p in polygons if not p.is_empty]
