"""AWS Lambda processor for MediDigital Pulse World Bank observations.

Set the MEDIDIGITAL_BUCKET environment variable in the Lambda configuration
before deploying this module. Unit tests mock boto3 and never call AWS.
"""

import csv
import io
import json
import logging
import os
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Do not hard-code the real project bucket in a public source repository.
BUCKET = os.environ.get("MEDIDIGITAL_BUCKET", "YOUR_BUCKET_NAME")
PREFIX = "medidigital-pulse"

INPUT_KEY = f"{PREFIX}/curated/medidigital_observations.csv"
SUMMARY_KEY = f"{PREFIX}/processed/country_indicator_summary.csv"
REPORT_KEY = f"{PREFIX}/reports/lambda_processing_report.json"

EXPECTED_COUNTRIES = {"EGY", "ITA", "LBY", "MAR", "TUN"}
EXPECTED_INDICATORS = {
    "IT.NET.USER.ZS",
    "IT.NET.BBND.P2",
    "IT.CEL.SETS.P2",
    "IT.NET.SECR.P6",
}
EXPECTED_YEARS = set(range(2000, 2026))

REQUIRED_COLUMNS = {
    "country_code",
    "country_name",
    "indicator_code",
    "indicator_name",
    "year",
    "value",
    "unit",
    "source_organization",
    "observation_status",
    "retrieved_at_utc",
    "source_url",
}

SUMMARY_COLUMNS = [
    "country_code",
    "country_name",
    "indicator_code",
    "indicator_name",
    "unit",
    "observation_count",
    "available_value_count",
    "missing_value_count",
    "minimum_value",
    "maximum_value",
    "average_value",
    "latest_available_year",
    "latest_available_value",
]


def process_csv(csv_text):
    """Validate World Bank observations and aggregate by country and indicator."""
    reader = csv.DictReader(io.StringIO(csv_text, newline=""))

    if not reader.fieldnames:
        raise ValueError("CSV has no header row.")

    reader.fieldnames = [name.strip() for name in reader.fieldnames]
    missing_columns = REQUIRED_COLUMNS - set(reader.fieldnames)
    if missing_columns:
        raise ValueError(f"Missing required columns: {sorted(missing_columns)}")

    groups = defaultdict(list)
    seen_keys = set()
    countries = set()
    indicators = set()
    years = set()

    total_rows = 0
    available_values = 0
    missing_values = 0
    invalid_rows = 0
    duplicate_rows = 0
    invalid_examples = []

    for row_number, row in enumerate(reader, start=2):
        total_rows += 1

        if None in row:
            invalid_rows += 1
            invalid_examples.append(f"Row {row_number}: unexpected extra CSV fields")
            continue

        row = {
            key.strip(): (value or "").strip()
            for key, value in row.items()
            if key is not None
        }

        country = row["country_code"]
        indicator = row["indicator_code"]

        try:
            year = int(row["year"])
        except (ValueError, TypeError):
            invalid_rows += 1
            invalid_examples.append(f"Row {row_number}: invalid year")
            continue

        key = (country, indicator, year)
        if key in seen_keys:
            duplicate_rows += 1
            continue
        seen_keys.add(key)

        if country not in EXPECTED_COUNTRIES:
            invalid_rows += 1
            invalid_examples.append(f"Row {row_number}: unexpected country {country}")
            continue

        if indicator not in EXPECTED_INDICATORS:
            invalid_rows += 1
            invalid_examples.append(f"Row {row_number}: unexpected indicator {indicator}")
            continue

        if year not in EXPECTED_YEARS:
            invalid_rows += 1
            invalid_examples.append(f"Row {row_number}: year outside 2000-2025")
            continue

        if not row["country_name"] or not row["indicator_name"]:
            invalid_rows += 1
            invalid_examples.append(f"Row {row_number}: missing country or indicator name")
            continue

        raw_value = row["value"]
        if raw_value == "":
            # Missing source observations are preserved; they are not zero-filled.
            missing_values += 1
            value = None
        else:
            try:
                value = Decimal(raw_value)
            except (InvalidOperation, ValueError):
                value = None

            if value is None or not value.is_finite() or value < 0:
                invalid_rows += 1
                invalid_examples.append(f"Row {row_number}: invalid or negative value")
                continue

            # Internet use is a population percentage. Subscription density and
            # secure-server measures are not percentages and may exceed 100.
            if indicator == "IT.NET.USER.ZS" and value > 100:
                invalid_rows += 1
                invalid_examples.append(
                    f"Row {row_number}: internet-user percentage exceeds 100"
                )
                continue
            available_values += 1

        countries.add(country)
        indicators.add(indicator)
        years.add(year)

        group_key = (
            country,
            row["country_name"],
            indicator,
            row["indicator_name"],
            row["unit"],
        )
        groups[group_key].append({"year": year, "value": value})

    expected_keys = {
        (country, indicator, year)
        for country in EXPECTED_COUNTRIES
        for indicator in EXPECTED_INDICATORS
        for year in EXPECTED_YEARS
    }
    missing_combinations = expected_keys - seen_keys

    quality_pass = (
        total_rows == len(expected_keys)
        and invalid_rows == 0
        and duplicate_rows == 0
        and len(missing_combinations) == 0
        and countries == EXPECTED_COUNTRIES
        and indicators == EXPECTED_INDICATORS
    )

    if not quality_pass:
        raise ValueError(
            "Data quality validation failed. "
            f"Rows={total_rows}, invalid={invalid_rows}, "
            f"duplicates={duplicate_rows}, "
            f"missing combinations={len(missing_combinations)}. "
            f"Examples={invalid_examples[:10]}"
        )

    summary_rows = []
    for group_key, observations in sorted(groups.items()):
        country, country_name, indicator, indicator_name, unit = group_key
        available = [item for item in observations if item["value"] is not None]
        values = [item["value"] for item in available]

        if values:
            minimum = min(values)
            maximum = max(values)
            average = sum(values) / Decimal(len(values))
            latest = max(available, key=lambda item: item["year"])
            latest_year = latest["year"]
            latest_value = latest["value"]
        else:
            minimum = maximum = average = None
            latest_year = latest_value = None

        summary_rows.append({
            "country_code": country,
            "country_name": country_name,
            "indicator_code": indicator,
            "indicator_name": indicator_name,
            "unit": unit,
            "observation_count": len(observations),
            "available_value_count": len(available),
            "missing_value_count": len(observations) - len(available),
            "minimum_value": str(minimum) if minimum is not None else "",
            "maximum_value": str(maximum) if maximum is not None else "",
            "average_value": (
                str(average.quantize(Decimal("0.000001")))
                if average is not None else ""
            ),
            "latest_available_year": latest_year if latest_year is not None else "",
            "latest_available_value": str(latest_value) if latest_value is not None else "",
        })

    summary_file = io.StringIO(newline="")
    writer = csv.DictWriter(
        summary_file,
        fieldnames=SUMMARY_COLUMNS,
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(summary_rows)

    report = {
        "project": "MediDigital Pulse",
        "pipeline_component": "AWS Lambda World Bank Data Processor",
        "processed_at_utc": datetime.now(timezone.utc).isoformat(),
        "source": f"s3://{BUCKET}/{INPUT_KEY}",
        "output_summary": f"s3://{BUCKET}/{SUMMARY_KEY}",
        "records_received": total_rows,
        "unique_observation_keys": len(seen_keys),
        "records_with_values": available_values,
        "records_with_missing_values": missing_values,
        "invalid_records": invalid_rows,
        "duplicate_records": duplicate_rows,
        "countries": sorted(countries),
        "indicators": sorted(indicators),
        "year_range": {
            "minimum": min(years) if years else None,
            "maximum": max(years) if years else None,
        },
        "country_indicator_groups": len(summary_rows),
        "data_quality": {
            "status": "PASS",
            "expected_observations": len(expected_keys),
            "actual_observations": total_rows,
            "missing_combinations": len(missing_combinations),
            "missing_values_preserved": True,
            "missing_values_filled_with_zero": False,
            "duplicate_check": "PASS",
            "validation_errors": invalid_examples,
        },
        "processing_note": (
            "Subscription rates per 100 people may exceed 100. "
            "Only the internet-user percentage is constrained to 0-100."
        ),
    }
    return summary_file.getvalue(), report


def lambda_handler(event, context):
    """Read the curated CSV from S3 and write summary and report objects."""
    if not BUCKET or BUCKET == "YOUR_BUCKET_NAME":
        raise RuntimeError(
            "Set the MEDIDIGITAL_BUCKET environment variable before invoking Lambda."
        )

    s3 = boto3.client("s3")
    logger.info("Starting MediDigital Pulse processing.")
    logger.info("Reading s3://%s/%s", BUCKET, INPUT_KEY)

    response = s3.get_object(Bucket=BUCKET, Key=INPUT_KEY)
    csv_text = response["Body"].read().decode("utf-8-sig")
    summary_csv, report = process_csv(csv_text)

    s3.put_object(
        Bucket=BUCKET,
        Key=SUMMARY_KEY,
        Body=summary_csv.encode("utf-8"),
        ContentType="text/csv",
    )
    s3.put_object(
        Bucket=BUCKET,
        Key=REPORT_KEY,
        Body=json.dumps(report, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    logger.info(
        "Processing complete: %s records, %s summary groups.",
        report["records_received"],
        report["country_indicator_groups"],
    )

    return {
        "statusCode": 200,
        "message": "MediDigital Pulse processing completed successfully.",
        "records_processed": report["records_received"],
        "summary_groups": report["country_indicator_groups"],
        "missing_values_preserved": True,
        "data_quality_status": "PASS",
        "outputs": [SUMMARY_KEY, REPORT_KEY],
    }
