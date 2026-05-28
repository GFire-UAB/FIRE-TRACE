"""Canny edge detection based on gradient percentiles."""

from __future__ import annotations

import cv2
import numpy as np

from .config import CANNY_L2_GRADIENT, GRADIENT_FILTER_THRESHOLD


def compute_gradient(image: np.ndarray, ksize: int = 7) -> np.ndarray:
    """Compute Sobel gradient magnitude."""
    gx = cv2.Sobel(image.copy(), cv2.CV_64F, 1, 0, ksize=ksize)
    gy = cv2.Sobel(image, cv2.CV_64F, 0, 1, ksize=ksize)
    return np.hypot(gx, gy)


def get_vmin_vmax(image: np.ndarray, vmin_percentile: float, vmax_percentile: float, ksize: int = 7) -> tuple[int, int]:
    """Compute Canny thresholds as percentiles of the gradient distribution."""
    gradient = compute_gradient(image, ksize=ksize)
    gradient[gradient < GRADIENT_FILTER_THRESHOLD] = np.nan
    vmin = np.nanpercentile(gradient, vmin_percentile)
    vmax = np.nanpercentile(gradient, vmax_percentile)
    return int(vmin), int(vmax)


def canny_edges(
    array: np.ndarray,
    vmin_percentile: float,
    vmax_percentile: float,
    gamma: float = 4,
    ksize: int = 7,
) -> np.ndarray:
    """Run Canny edge detection after gamma correction.

    The same ksize value is used for the Sobel gradient kernel and for the
    Canny aperture size, keeping both edge-detection settings tied together.
    """
    array = np.nan_to_num(array, nan=0, posinf=255, neginf=0)
    image = np.clip((array.astype(np.float32) / 255) ** gamma * 255, 0, 255).astype(np.uint8)
    vmin, vmax = get_vmin_vmax(image, vmin_percentile, vmax_percentile, ksize=ksize)
    return cv2.Canny(image, vmin, vmax, apertureSize=ksize, L2gradient=CANNY_L2_GRADIENT).astype(bool)
