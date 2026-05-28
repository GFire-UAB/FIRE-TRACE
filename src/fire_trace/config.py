"""General configuration values for FIRE-TRACE.

This module contains only method constants and calibration search ranges. Calibrated
best parameters are intentionally stored outside ``src`` because they are dataset-
dependent outputs of the calibration stage.
"""

from __future__ import annotations

PROCESSING_MODE_THRESHOLD = 0.0001  # 0.01% expressed as a fraction
LWIR_ACTIVE_THRESHOLD = 100
BURNED_NBTR_ROI_THRESHOLD = 150

# Fixed processing parameters used by every configuration.
EDGE_FIXED_SETTINGS = {
    "gamma": 4,
    "ksize": 7,
}

NBTR_SIGMA_BY_MODE = {
    "burning": 2,
    "burned": 3,
}

ROI_PADDING_BY_MODE = {
    "burning": 250,
    "burned": 20,
}

HULL_STD_FACTOR_BY_MODE = {
    "burning": 0.25,
    "burned": 1.0,
}

TRIMMING_DISTANCE = 10
POINT_REDUCTION_DISTANCE = 2
ALPHA_SHAPE_VALUE = 60

# Internal Canny settings. These are fixed implementation details, not exposed as
# calibration parameters.
GRADIENT_FILTER_THRESHOLD = 1
CANNY_L2_GRADIENT = False

# Coarse calibration ranges. These are the only parameters searched by the coarse
# calibration script.
COARSE_SEARCH_RANGES = {
    "burning": {
        "lwir": {
            "vmin_percentile": [10, 20, 30, 40, 50, 60, 70, 80, 90],
            "vmax_percentile": [90, 95, 97, 98, 99, 99.5, 99.8, 99.9],
        },
        "nbtr": {
            "vmin_percentile": [10, 20, 30, 40, 50, 60, 70, 80, 90],
            "vmax_percentile": [90, 95, 97, 98, 99, 99.5, 99.8, 99.9],
        },
    },
    "burned": {
        "nbtr": {
            "vmin_percentile": [10, 20, 30, 40, 50, 60, 70, 80, 90],
            "vmax_percentile": [80, 90, 95, 97, 98, 99, 99.5, 99.8, 99.9],
        },
    },
}

METRIC_NAMES = ["hd_norm", "assd_norm", "f2", "sc"]


def edge_parameters(percentile_parameters: dict) -> dict:
    """Merge calibrated percentile parameters with fixed edge settings."""
    return {**percentile_parameters, **EDGE_FIXED_SETTINGS}
