#!/usr/bin/env python3
"""Validate, profile, and transform MediDigital Pulse staging observations.

Missing source observations are preserved in curated output. Only malformed or
out-of-domain records are quarantined. Outputs are overwritten deterministically
from the staging input, so rerunning this local transformation does not append
or multiply records.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "indicators.json"
DATA_DIR = ROOT / "data"
LOG = logging.getLogger("medidigital_pulse.transform")

CSV_FIELDS = [
    "country_code", "country_name", "indicator_code", "indicator_name",
    "year", "value", "unit", "source_organization", "observation_status",
    "retrieved_at_utc", "source_url",
]
QUARANTINE_FIELDS = CSV_FIELDS + ["rejection_reason"]
BUSINESS_KEY = ("country_code", "indicator_code", "year")
REQUIRED_TEXT_FIELDS = (
    "country_code", "country_name", "indicator_code", "indicator_name",
    "unit", "source_organization", "retrieved_at_utc", "source_url",
)


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        config = json.load(handle)
    for key in ("countries", "indicators", "year_start", "year_end"):
        if key not in config:
            raise ValueError(f"Configuration is missing required key: {key}")
    if not config["countries"] or not config["indicators"]:
        raise ValueError("At least one country and indicator must be configured.")
    return config


def parse_year(value: Any) -> int:
    text = str(value).strip()
    if not text or not text.isdigit():
        raise ValueError(f"Year must be a whole number, received {value!r}")
    return int(text)


def parse_value(value: Any) -> float | None:
    """Return None for a source blank; reject nonnumeric and non-finite values."""
    if value is None or str(value).strip() == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Value must be numeric or blank, received {value!r}") from exc
    if not math.isfinite(number):
        raise ValueError(f"Value must be finite, received {value!r}")
    return number


def validate_row(
    source_row: dict[str, Any],
    config: dict[str, Any],
) -> tuple[dict[str, Any] | None, list[str]]:
    """Validate one row. Missing value is allowed and is not a rejection."""
    row = {field: (source_row.get(field) or "").strip() for field in CSV_FIELDS}
    errors: list[str] = []

    for field in REQUIRED_TEXT_FIELDS:
        if not row[field]:
            errors.append(f"missing_required_field:{field}")

    country_code = row["country_code"].upper()
    indicator_code = row["indicator_code"].upper()
    row["country_code"] = country_code
    row["indicator_code"] = indicator_code

    if country_code and country_code not in config["countries"]:
        errors.append(f"unsupported_country_code:{country_code}")

    indicator_lookup = {item["code"]: item for item in config["indicators"]}
    indicator = indicator_lookup.get(indicator_code)
    if indicator_code and indicator is None:
        errors.append(f"unsupported_indicator_code:{indicator_code}")

    try:
        year = parse_year(row["year"])
        row["year"] = year
        if not int(config["year_start"]) <= year <= int(config["year_end"]):
            errors.append(f"year_out_of_configured_range:{year}")
    except ValueError as exc:
        errors.append(f"invalid_year:{exc}")
        row["year"] = None

    try:
        number = parse_value(row["value"])
        row["value"] = number
        if number is not None:
            if number < 0:
                errors.append("negative_value")
            # Only population share is a percentage bounded by 0 and 100.
            # Subscription density and secure servers per population can exceed 100.
            if indicator_code == "IT.NET.USER.ZS" and number > 100:
                errors.append("percentage_above_100")
    except ValueError as exc:
        errors.append(f"invalid_value:{exc}")
        row["value"] = None

    if indicator is not None and row["unit"] and row["unit"] != indicator["unit"]:
        errors.append("unit_does_not_match_indicator_definition")

    if errors:
        return None, errors

    # Keep a stable output schema and retain blank observation_status if absent.
    row["observation_status"] = row["observation_status"] or ""
    return row, []


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Staging input not found: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing_columns = sorted(set(CSV_FIELDS) - set(reader.fieldnames or []))
        if missing_columns:
            raise ValueError(f"Input CSV is missing required columns: {missing_columns}")
        return list(reader)


def find_duplicate_indices(rows: list[dict[str, Any]]) -> dict[tuple[Any, ...], list[int]]:
    positions: dict[tuple[Any, ...], list[int]] = defaultdict(list)
    for index, row in enumerate(rows):
        key = tuple(row[field] for field in BUSINESS_KEY)
        positions[key].append(index)
    return {key: indexes for key, indexes in positions.items() if len(indexes) > 1}


def summarize_missingness(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], dict[str, int]] = defaultdict(lambda: {"total": 0, "valid": 0, "missing": 0})
    for row in rows:
        key = (row["country_code"], row["indicator_code"])
        grouped[key]["total"] += 1
        if row["value"] is None:
            grouped[key]["missing"] += 1
        else:
            grouped[key]["valid"] += 1
    result = []
    for (country, indicator), counts in sorted(grouped.items()):
        result.append({"country_code": country, "indicator_code": indicator, **counts})
    return result


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            output = dict(row)
            if output.get("value") is None:
                output["value"] = ""
            writer.writerow(output)


def run(
    input_path: Path = DATA_DIR / "staging" / "world_bank_observations.csv",
    output_dir: Path = DATA_DIR,
    config_path: Path = CONFIG_PATH,
) -> dict[str, Any]:
    config = load_config(config_path)
    source_rows = read_csv(input_path)

    accepted_candidates: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for line_number, source in enumerate(source_rows, start=2):
        normalized, errors = validate_row(source, config)
        if errors:
            rejected.append({**source, "rejection_reason": ";".join(errors), "_line_number": line_number})
        else:
            accepted_candidates.append(normalized)

    duplicate_groups = find_duplicate_indices(accepted_candidates)
    duplicate_indices = {index for indexes in duplicate_groups.values() for index in indexes}
    curated: list[dict[str, Any]] = []
    for index, row in enumerate(accepted_candidates):
        if index in duplicate_indices:
            key = tuple(row[field] for field in BUSINESS_KEY)
            rejected.append({**row, "rejection_reason": f"duplicate_business_key:{key}"})
        else:
            curated.append(row)

    curated.sort(key=lambda row: (row["country_code"], row["indicator_code"], row["year"]))
    # Stable order makes local repeat runs reproducible.
    curated_path = output_dir / "curated" / "medidigital_observations.csv"
    quarantine_path = output_dir / "quarantine" / "rejected_records.csv"
    report_path = output_dir / "reports" / "transformation_quality_report.json"

    _write_csv(curated_path, CSV_FIELDS, curated)
    _write_csv(quarantine_path, QUARANTINE_FIELDS, rejected)

    expected_countries = set(config["countries"])
    expected_indicators = {item["code"] for item in config["indicators"]}
    observed_countries = {row["country_code"] for row in curated}
    observed_indicators = {row["indicator_code"] for row in curated}
    missing_values = sum(row["value"] is None for row in curated)
    duplicate_keys = len(duplicate_groups)
    invalid_percentages_in_curated = any(
        row["indicator_code"] == "IT.NET.USER.ZS"
        and row["value"] is not None
        and not 0 <= row["value"] <= 100
        for row in curated
    )
    negative_values_in_curated = any(
        row["value"] is not None and row["value"] < 0 for row in curated
    )
    check_results = {
        "required_schema_columns_present": True,
        "country_codes_within_config": observed_countries.issubset(expected_countries),
        "indicator_codes_within_config": observed_indicators.issubset(expected_indicators),
        "no_duplicate_business_keys_in_curated": duplicate_keys == 0,
        "no_negative_values_in_curated": not negative_values_in_curated,
        "internet_user_percentages_within_0_100": not invalid_percentages_in_curated,
        "missing_source_values_preserved": True,
    }
    report = {
        "project": config.get("project", "MediDigital Pulse"),
        "processed_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "input_file": str(input_path),
        "output_files": {
            "curated": str(curated_path),
            "quarantine": str(quarantine_path),
            "quality_report": str(report_path),
        },
        "record_counts": {
            "input": len(source_rows),
            "curated": len(curated),
            "quarantined": len(rejected),
            "missing_values_preserved_in_curated": missing_values,
        },
        "duplicate_business_key_groups": duplicate_keys,
        "validation_rejection_counts": dict(Counter(
            reason
            for row in rejected
            for reason in row.get("rejection_reason", "").split(";")
            if reason
        )),
        "missingness_by_country_indicator": summarize_missingness(curated),
        "coverage": {
            "countries_returned": sorted(observed_countries),
            "indicators_returned": sorted(observed_indicators),
            "all_configured_countries_present": expected_countries.issubset(observed_countries),
            "all_configured_indicators_present": expected_indicators.issubset(observed_indicators),
        },
        "quality_checks": check_results,
        "quality_status": "PASS" if all(check_results.values()) and not rejected else "REVIEW",
        "design_notes": [
            "Missing source observations are preserved in curated output and are not treated as invalid records.",
            "Only malformed, out-of-domain, or duplicate-key records are quarantined.",
            "Reruns overwrite derived outputs from the same staging input; they do not append duplicate records.",
            "IT.NET.USER.ZS is a population percentage bounded by 0 and 100.",
            "Subscription density and secure-server indicators are not percentages and may exceed 100.",
        ],
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    with report_path.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)

    LOG.info("Input records: %s", len(source_rows))
    LOG.info("Curated records: %s", len(curated))
    LOG.info("Quarantined records: %s", len(rejected))
    LOG.info("Missing values preserved in curated: %s", missing_values)
    LOG.info("Saved curated data to %s", curated_path)
    LOG.info("Saved quarantine data to %s", quarantine_path)
    LOG.info("Saved quality report to %s", report_path)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DATA_DIR / "staging" / "world_bank_observations.csv")
    parser.add_argument("--output-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    run(args.input, args.output_dir, args.config)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
