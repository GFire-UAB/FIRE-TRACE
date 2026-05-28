#!/usr/bin/env python
"""Run FIRE-TRACE extraction for all cases in an Input directory."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from fire_trace.pipeline import extract_all


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract wildfire perimeters with calibrated FIRE-TRACE parameters.")
    parser.add_argument("--input", default="Input", help="Input folder containing one subfolder per wildfire case.")
    parser.add_argument("--output", default="Output", help="Output folder where extracted shapefiles will be written.")
    parser.add_argument("--parameters", default="config/best_parameters.json", help="JSON file with calibrated parameters.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output shapefiles.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    parameter_path = Path(args.parameters)
    with parameter_path.open("r", encoding="utf-8") as handle:
        parameters = json.load(handle)

    results = extract_all(args.input, args.output, parameters=parameters, overwrite=args.overwrite)
    Path(args.output).mkdir(parents=True, exist_ok=True)
    print("Extraction finished.")
    print(f"Parameters: {parameter_path}")
    for result in results:
        status = "skipped" if result.get("skipped") else "written"
        reason = f" ({result.get('skip_reason')})" if result.get("skip_reason") else ""
        print(f"- {result['case']} ({result['mode']}): {status}{reason} -> {result.get('output')}")


if __name__ == "__main__":
    main()
