#!/usr/bin/env python
"""Run coarse FIRE-TRACE calibration."""

from __future__ import annotations

import argparse

from fire_trace.calibration import calibrate


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run coarse grid-search calibration for FIRE-TRACE.")
    parser.add_argument("--input", default="Input", help="Input folder containing case folders with LWIR, RGBN and perimeter.shp.")
    parser.add_argument("--calibration-dir", default="Calibration", help="Folder for calibration outputs and metrics.")
    parser.add_argument("--mode", choices=["burning", "burned", "both"], default="both", help="Processing mode to calibrate.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing generated shapefiles.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    modes = ("burning", "burned") if args.mode == "both" else (args.mode,)
    summary = calibrate(args.input, args.calibration_dir, modes=modes, overwrite=args.overwrite)
    print("Calibration finished.")
    for mode, mode_summary in summary.items():
        best = mode_summary.get("best")
        if not best:
            print(f"- {mode}: no valid configuration found")
            continue
        print(f"- {mode}: {best['configuration_name']} | score={best['score']:.6f} | cases={best['n_cases']}")


if __name__ == "__main__":
    main()
