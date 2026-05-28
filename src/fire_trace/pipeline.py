"""High-level extraction pipeline."""

from __future__ import annotations

from pathlib import Path

from . import data_processing, fire_extraction, io_handler

SHAPEFILE_EXTENSIONS = [".shp", ".shx", ".dbf", ".prj", ".cpg"]


def find_case_inputs(case_dir: str | Path) -> tuple[Path, Path, Path | None]:
    """Find LWIR, RGBN, and optional perimeter shapefile inside a case directory."""
    case_dir = Path(case_dir)
    lwir_files = sorted(list(case_dir.glob("LWIR*.tif")) + list(case_dir.glob("LWIR*.tiff")))
    rgbn_files = sorted(list(case_dir.glob("RGBN*.tif")) + list(case_dir.glob("RGBN*.tiff")))
    perimeter = case_dir / "perimeter.shp"

    if not lwir_files:
        raise FileNotFoundError(f"No LWIR*.tif or LWIR*.tiff file found in {case_dir}")
    if not rgbn_files:
        raise FileNotFoundError(f"No RGBN*.tif or RGBN*.tiff file found in {case_dir}")
    return lwir_files[0], rgbn_files[0], perimeter if perimeter.exists() else None


def iter_case_directories(input_dir: str | Path):
    """Yield every direct subfolder in the Input directory as a case."""
    input_dir = Path(input_dir)
    for case_dir in sorted(path for path in input_dir.iterdir() if path.is_dir()):
        yield case_dir


def extract_case(case_dir: str | Path, output_root: str | Path, parameters: dict | None = None, overwrite: bool = False) -> dict:
    """Extract the perimeter for one case and return run metadata."""
    case_dir = Path(case_dir)
    output_root = Path(output_root)
    if parameters is None:
        raise ValueError("A calibrated parameter dictionary is required. Load it from a JSON file or use the calibration output.")

    lwir_path, rgbn_path, perimeter_path = find_case_inputs(case_dir)
    arrays, metadata = io_handler.load_data(lwir_path, rgbn_path)
    mode = data_processing.select_processing_mode(arrays)

    if mode not in parameters:
        return {
            "case": case_dir.name,
            "mode": mode,
            "output": None,
            "reference": perimeter_path,
            "skipped": True,
            "skip_reason": "no_parameters_for_mode",
        }

    case_output_dir = output_root / case_dir.name
    output_shp = case_output_dir / "perimeter.shp"
    if output_shp.exists() and not overwrite:
        return {"case": case_dir.name, "mode": mode, "output": output_shp, "reference": perimeter_path, "skipped": True}

    if mode == "burning":
        fire_extraction.fire_extraction_burning(arrays, metadata, output_shp, parameters["burning"])
    else:
        fire_extraction.fire_extraction_burned(arrays, metadata, output_shp, parameters["burned"])

    return {"case": case_dir.name, "mode": mode, "output": output_shp, "reference": perimeter_path, "skipped": False}


def extract_all(input_dir: str | Path = "Input", output_dir: str | Path = "Output", parameters: dict | None = None, overwrite: bool = False) -> list[dict]:
    """Extract perimeters for all cases in the input directory."""
    results = []
    for case_dir in iter_case_directories(input_dir):
        results.append(extract_case(case_dir, output_dir, parameters=parameters, overwrite=overwrite))
    return results
