#!/usr/bin/env python3
"""Fetch and normalize MediDigital Pulse indicators from the World Bank API.

Keeps raw API pages for lineage/reproducibility and writes a long-format CSV
plus a data-quality report. No API key is required.
"""
from __future__ import annotations

import argparse
import csv
import json
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config" / "indicators.json"
DATA_DIR = ROOT / "data"
LOG = logging.getLogger("medidigital_pulse.fetch")

CSV_FIELDS = [
    "country_code", "country_name", "indicator_code", "indicator_name",
    "year", "value", "unit", "source_organization", "observation_status",
    "retrieved_at_utc", "source_url"
]


def load_config(path: Path = CONFIG_PATH) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        cfg = json.load(f)
    for required in ("countries", "indicators", "year_start", "year_end", "api_base_url"):
        if required not in cfg:
            raise ValueError(f"Configuration is missing required key: {required}")
    if not cfg["countries"] or not cfg["indicators"]:
        raise ValueError("At least one country and one indicator must be configured.")
    return cfg


def build_session() -> requests.Session:
    retry = Retry(
        total=5,
        connect=5,
        read=5,
        backoff_factor=1.0,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=frozenset(["GET"]),
        respect_retry_after_header=True,
    )
    adapter = HTTPAdapter(max_retries=retry)
    session = requests.Session()
    session.mount("https://", adapter)
    session.headers.update({
        "User-Agent": "MediDigitalPulse/1.0 (educational research project; contact: project maintainer)",
        "Accept": "application/json",
    })
    return session


def to_number(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Expected a numeric observation or null, got {value!r}") from exc


def normalize_observation(
    observation: dict[str, Any],
    indicator: dict[str, str],
    retrieved_at: str,
    year_start: int,
    year_end: int,
) -> dict[str, Any]:
    country = observation.get("country") or {}
    country_code = observation.get("countryiso3code") or country.get("id")
    country_name = country.get("value")
    year_raw = observation.get("date")
    if not country_code or not country_name or not year_raw:
        raise ValueError(f"API response is missing country/year fields: {observation}")
    year = int(year_raw)
    if not year_start <= year <= year_end:
        raise ValueError(f"Observation year {year} outside configured range {year_start}:{year_end}")
    actual_indicator = (observation.get("indicator") or {}).get("id")
    if actual_indicator and actual_indicator != indicator["code"]:
        raise ValueError(f"Indicator mismatch: expected {indicator['code']}, received {actual_indicator}")

    return {
        "country_code": country_code,
        "country_name": country_name,
        "indicator_code": indicator["code"],
        "indicator_name": indicator["name"],
        "year": year,
        # Preserve missing observations as blank, never convert them to zero.
        "value": to_number(observation.get("value")),
        "unit": indicator["unit"],
        "source_organization": indicator["source_organization"],
        "observation_status": observation.get("obs_status") or "",
        "retrieved_at_utc": retrieved_at,
        "source_url": indicator["source_url"],
    }


def fetch_indicator(
    session: requests.Session,
    base_url: str,
    countries: list[str],
    indicator: dict[str, str],
    year_start: int,
    year_end: int,
    raw_dir: Path,
) -> tuple[list[dict[str, Any]], int]:
    country_path = ";".join(countries)
    url = f"{base_url.rstrip('/')}/country/{country_path}/indicator/{indicator['code']}"
    params = {
        "format": "json",
        "date": f"{year_start}:{year_end}",
        "per_page": 20000,
        "page": 1,
    }
    normalized: list[dict[str, Any]] = []
    pages_downloaded = 0
    while True:
        LOG.info("Requesting %s (page %s)", indicator["code"], params["page"])
        response = session.get(url, params=params, timeout=(10, 45))
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, list) or len(payload) < 2:
            raise RuntimeError(f"Unexpected World Bank API response for {indicator['code']}: {payload!r}")
        metadata, rows = payload[0], payload[1]
        if not isinstance(rows, list):
            raise RuntimeError(f"World Bank API did not return an observation list for {indicator['code']}.")

        pages_downloaded += 1
        raw_file = raw_dir / f"{indicator['code'].replace('.', '_')}_page_{params['page']}.json"
        with raw_file.open("w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

        retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for row in rows:
            normalized.append(normalize_observation(
                row, indicator, retrieved_at, year_start, year_end
            ))

        total_pages = int(metadata.get("pages", 1))
        if params["page"] >= total_pages:
            break
        params["page"] += 1

    return normalized, pages_downloaded


def make_quality_report(
    rows: list[dict[str, Any]],
    cfg: dict[str, Any],
    page_count: int,
    retrieved_at: str,
) -> dict[str, Any]:
    keys = [(r["country_code"], r["indicator_code"], r["year"]) for r in rows]
    duplicate_count = len(keys) - len(set(keys))
    non_missing = sum(r["value"] is not None for r in rows)
    expected_countries = set(cfg["countries"])
    observed_countries = {r["country_code"] for r in rows}
    expected_indicators = {i["code"] for i in cfg["indicators"]}
    observed_indicators = {r["indicator_code"] for r in rows}
    observed_years = [r["year"] for r in rows]
    return {
        "project": cfg.get("project", "MediDigital Pulse"),
        "retrieved_at_utc": retrieved_at,
        "source": cfg.get("data_source"),
        "year_range_requested": f"{cfg['year_start']}:{cfg['year_end']}",
        "countries_requested": sorted(expected_countries),
        "indicators_requested": sorted(expected_indicators),
        "api_pages_downloaded": page_count,
        "total_observations": len(rows),
        "non_missing_observations": non_missing,
        "missing_observations": len(rows) - non_missing,
        "duplicate_business_keys": duplicate_count,
        "unique_countries_returned": sorted(observed_countries),
        "unique_indicators_returned": sorted(observed_indicators),
        "observed_year_min": min(observed_years) if observed_years else None,
        "observed_year_max": max(observed_years) if observed_years else None,
        "country_coverage_complete": expected_countries.issubset(observed_countries),
        "indicator_coverage_complete": expected_indicators.issubset(observed_indicators),
        "primary_key": ["country_code", "indicator_code", "year"],
        "notes": [
            "Blank values represent missing observations; they are not zero.",
            "Latest reporting years may differ by country and indicator.",
            "The API response snapshots are retained in data/raw/api_responses/ for lineage.",
        ],
    }


def run(config_path: Path = CONFIG_PATH, output_dir: Path = DATA_DIR) -> dict[str, Any]:
    cfg = load_config(config_path)
    raw_dir = output_dir / "raw" / "api_responses"
    staging_dir = output_dir / "staging"
    reports_dir = output_dir / "reports"
    for directory in (raw_dir, staging_dir, reports_dir):
        directory.mkdir(parents=True, exist_ok=True)

    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    all_rows: list[dict[str, Any]] = []
    pages = 0
    with build_session() as session:
        for indicator in cfg["indicators"]:
            rows, indicator_pages = fetch_indicator(
                session=session,
                base_url=cfg["api_base_url"],
                countries=list(cfg["countries"].keys()),
                indicator=indicator,
                year_start=int(cfg["year_start"]),
                year_end=int(cfg["year_end"]),
                raw_dir=raw_dir,
            )
            all_rows.extend(rows)
            pages += indicator_pages

    # Fail early if the API unexpectedly returns duplicate country/indicator/year keys.
    business_keys = [(r["country_code"], r["indicator_code"], r["year"]) for r in all_rows]
    if len(business_keys) != len(set(business_keys)):
        raise RuntimeError("Duplicate country/indicator/year keys detected. Inspect raw API responses.")

    # Sort for stable, reproducible output.
    all_rows.sort(key=lambda r: (r["country_code"], r["indicator_code"], r["year"]))
    csv_path = staging_dir / "world_bank_observations.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)

    report = make_quality_report(all_rows, cfg, pages, retrieved_at)
    report_path = reports_dir / "ingestion_quality_report.json"
    with report_path.open("w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    metadata_path = output_dir / "raw" / "source_metadata.json"
    with metadata_path.open("w", encoding="utf-8") as f:
        json.dump({
            "retrieved_at_utc": retrieved_at,
            "data_source": cfg.get("data_source"),
            "api_base_url": cfg["api_base_url"],
            "countries": cfg["countries"],
            "year_range": [cfg["year_start"], cfg["year_end"]],
            "indicators": cfg["indicators"],
            "attribution": "World Development Indicators (World Bank); underlying indicator providers are listed per indicator.",
        }, f, ensure_ascii=False, indent=2)

    LOG.info("Saved %s normalized observations to %s", len(all_rows), csv_path)
    LOG.info("Saved quality report to %s", report_path)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=CONFIG_PATH, help="Path to indicators.json")
    parser.add_argument("--output-dir", type=Path, default=DATA_DIR, help="Output data directory")
    parser.add_argument("--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    try:
        report = run(args.config, args.output_dir)
        print(json.dumps(report, indent=2))
        return 0
    except requests.RequestException as exc:
        LOG.error("World Bank API request failed: %s", exc)
        return 2
    except (ValueError, RuntimeError, OSError, json.JSONDecodeError) as exc:
        LOG.error("Ingestion failed: %s", exc)
        return 3


if __name__ == "__main__":
    sys.exit(main())
