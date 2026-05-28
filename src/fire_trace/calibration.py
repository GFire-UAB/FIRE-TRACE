"""Coarse-grid calibration for FIRE-TRACE."""

from __future__ import annotations

import json
import traceback
from itertools import product
from pathlib import Path

from .config import COARSE_SEARCH_RANGES, METRIC_NAMES
from .evaluation import compute_metrics, radar_area
from .pipeline import extract_case, iter_case_directories


def _valid_pairs(vmin_values, vmax_values):
    for vmin, vmax in product(vmin_values, vmax_values):
        if vmin < vmax:
            yield vmin, vmax


def generate_coarse_configurations(mode: str, search_ranges: dict | None = None) -> list[dict]:
    """Generate coarse parameter configurations for a processing mode."""
    search_ranges = search_ranges or COARSE_SEARCH_RANGES
    mode_ranges = search_ranges[mode]
    band_names = list(mode_ranges)
    band_pairs = []
    for band in band_names:
        values = mode_ranges[band]
        band_pairs.append(list(_valid_pairs(values["vmin_percentile"], values["vmax_percentile"])))

    configurations = []
    for combined_pairs in product(*band_pairs):
        config = {mode: {}}
        for band, (vmin, vmax) in zip(band_names, combined_pairs):
            config[mode][band] = {
                "vmin_percentile": vmin,
                "vmax_percentile": vmax,
            }
        configurations.append(config)
    return configurations


def _configuration_name(configuration: dict, mode: str) -> str:
    parts = []
    for band, params in configuration[mode].items():
        parts.append(f"{band}_vmin{params['vmin_percentile']}_vmax{params['vmax_percentile']}")
    return "__".join(parts).replace(".", "p")


def calibrate(
    input_dir: str | Path = "Input",
    calibration_dir: str | Path = "Calibration",
    modes: tuple[str, ...] = ("burning", "burned"),
    overwrite: bool = False,
) -> dict:
    """Run coarse calibration and write per-case metrics plus best configurations."""
    input_dir = Path(input_dir)
    calibration_dir = Path(calibration_dir)
    calibration_dir.mkdir(parents=True, exist_ok=True)

    case_dirs = list(iter_case_directories(input_dir))
    if not case_dirs:
        raise FileNotFoundError(f"No case folders found in {input_dir}")

    summary = {}
    for mode in modes:
        configurations = generate_coarse_configurations(mode)
        mode_summary = []
        best = None

        for candidate_id, configuration in enumerate(configurations, start=1):
            config_name = _configuration_name(configuration, mode)
            config_dir = calibration_dir / mode / config_name
            output_dir = config_dir / "Output"
            metrics_file = config_dir / "metrics.txt"
            config_dir.mkdir(parents=True, exist_ok=True)

            case_metrics = []
            for case_dir in case_dirs:
                try:
                    result = extract_case(case_dir, output_dir, parameters=configuration, overwrite=overwrite)
                    if result["mode"] != mode or result["reference"] is None or result.get("output") is None:
                        continue
                    metrics = compute_metrics(result["reference"], result["output"])
                    case_metrics.append({"case": case_dir.name, **metrics})
                except Exception as exc:  # Keep calibration running even if one case/configuration fails.
                    case_metrics.append({"case": case_dir.name, "error": str(exc)})
                    (config_dir / "errors.log").write_text(traceback.format_exc(), encoding="utf-8")

            valid_metrics = [m for m in case_metrics if "error" not in m]
            if not valid_metrics:
                continue

            mean_metrics = {metric: sum(m[metric] for m in valid_metrics) / len(valid_metrics) for metric in METRIC_NAMES}
            score = radar_area(mean_metrics, METRIC_NAMES)
            record = {
                "candidate_id": candidate_id,
                "configuration_name": config_name,
                "configuration": configuration[mode],
                "n_cases": len(valid_metrics),
                "mean_metrics": mean_metrics,
                "score": score,
            }
            mode_summary.append(record)

            with metrics_file.open("w", encoding="utf-8") as handle:
                handle.write(f"Configuration: {config_name}\n")
                handle.write(json.dumps(configuration[mode], indent=2))
                handle.write("\n\nPer-case metrics\n")
                for metrics in case_metrics:
                    handle.write(json.dumps(metrics, indent=2))
                    handle.write("\n")
                handle.write("\nMean metrics\n")
                handle.write(json.dumps(mean_metrics, indent=2))
                handle.write(f"\nScore: {score:.6f}\n")

            if best is None or score > best["score"]:
                best = record

        mode_summary.sort(key=lambda item: item["score"], reverse=True)
        summary[mode] = {"best": best, "ranked_configurations": mode_summary}
        summary_path = calibration_dir / mode / "summary_best_configuration.txt"
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        with summary_path.open("w", encoding="utf-8") as handle:
            handle.write(f"Best coarse configuration for {mode}\n")
            handle.write(json.dumps(best, indent=2))
            handle.write("\n\nTop 10 configurations\n")
            handle.write(json.dumps(mode_summary[:10], indent=2))
            handle.write("\n")

    (calibration_dir / "calibration_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    best_parameters = {
        mode: mode_summary["best"]["configuration"]
        for mode, mode_summary in summary.items()
        if mode_summary.get("best") is not None
    }
    (calibration_dir / "best_parameters.json").write_text(json.dumps(best_parameters, indent=2), encoding="utf-8")
    return summary
