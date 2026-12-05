import csv
import json
import tempfile
import unittest
from pathlib import Path

from src.transform_data import CSV_FIELDS, run, validate_row


class TransformValidationTests(unittest.TestCase):
    def setUp(self):
        self.config = {
            "project": "MediDigital Pulse",
            "countries": {"EGY": "Egypt", "ITA": "Italy"},
            "year_start": 2000,
            "year_end": 2025,
            "indicators": [
                {
                    "code": "IT.NET.USER.ZS",
                    "name": "Individuals using the Internet (% of population)",
                    "unit": "% of population",
                    "source_organization": "ITU",
                },
                {
                    "code": "IT.CEL.SETS.P2",
                    "name": "Mobile cellular subscriptions (per 100 people)",
                    "unit": "subscriptions per 100 people",
                    "source_organization": "ITU",
                },
            ],
        }
        self.row = {
            "country_code": "EGY",
            "country_name": "Egypt",
            "indicator_code": "IT.NET.USER.ZS",
            "indicator_name": "Individuals using the Internet (% of population)",
            "year": "2023",
            "value": "72.5",
            "unit": "% of population",
            "source_organization": "ITU",
            "observation_status": "",
            "retrieved_at_utc": "2026-11-24T00:00:00+00:00",
            "source_url": "https://data.worldbank.org/indicator/IT.NET.USER.ZS",
        }

    def test_preserves_missing_values_as_valid(self):
        row = dict(self.row, value="")
        normalized, errors = validate_row(row, self.config)
        self.assertEqual(errors, [])
        self.assertIsNotNone(normalized)
        self.assertIsNone(normalized["value"])

    def test_rejects_negative_value(self):
        normalized, errors = validate_row(dict(self.row, value="-1"), self.config)
        self.assertIsNone(normalized)
        self.assertIn("negative_value", errors)

    def test_rejects_percentage_above_100(self):
        normalized, errors = validate_row(dict(self.row, value="101"), self.config)
        self.assertIsNone(normalized)
        self.assertIn("percentage_above_100", errors)

    def test_allows_subscription_density_above_100(self):
        row = dict(
            self.row,
            indicator_code="IT.CEL.SETS.P2",
            indicator_name="Mobile cellular subscriptions (per 100 people)",
            unit="subscriptions per 100 people",
            value="130.5",
            source_url="https://data.worldbank.org/indicator/IT.CEL.SETS.P2",
        )
        normalized, errors = validate_row(row, self.config)
        self.assertEqual(errors, [])
        self.assertEqual(normalized["value"], 130.5)

    def test_rejects_unknown_country(self):
        normalized, errors = validate_row(dict(self.row, country_code="XXX"), self.config)
        self.assertIsNone(normalized)
        self.assertTrue(any(error.startswith("unsupported_country_code") for error in errors))

    def test_rejects_out_of_range_year(self):
        normalized, errors = validate_row(dict(self.row, year="1999"), self.config)
        self.assertIsNone(normalized)
        self.assertTrue(any(error.startswith("year_out_of_configured_range") for error in errors))


class TransformRunTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.input_path = self.root / "data" / "staging" / "input.csv"
        self.config_path = self.root / "config.json"
        self.output_dir = self.root / "data"
        self.config = {
            "project": "MediDigital Pulse",
            "countries": {"EGY": "Egypt"},
            "year_start": 2000,
            "year_end": 2025,
            "indicators": [{
                "code": "IT.NET.USER.ZS",
                "name": "Individuals using the Internet (% of population)",
                "unit": "% of population",
                "source_organization": "ITU",
            }],
        }
        self.config_path.write_text(json.dumps(self.config), encoding="utf-8")
        base = {
            "country_code": "EGY", "country_name": "Egypt",
            "indicator_code": "IT.NET.USER.ZS",
            "indicator_name": "Individuals using the Internet (% of population)",
            "year": "2023", "value": "72.5", "unit": "% of population",
            "source_organization": "ITU", "observation_status": "",
            "retrieved_at_utc": "2026-11-24T00:00:00+00:00",
            "source_url": "https://data.worldbank.org/indicator/IT.NET.USER.ZS",
        }
        self.rows = [dict(base), dict(base, year="2024", value=""), dict(base, year="2025", value="101")]
        self.input_path.parent.mkdir(parents=True)
        with self.input_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows(self.rows)

    def tearDown(self):
        self.temp.cleanup()

    def test_outputs_curated_quarantine_and_quality_report(self):
        report = run(self.input_path, self.output_dir, self.config_path)
        self.assertEqual(report["record_counts"]["input"], 3)
        self.assertEqual(report["record_counts"]["curated"], 2)
        self.assertEqual(report["record_counts"]["quarantined"], 1)
        self.assertEqual(report["record_counts"]["missing_values_preserved_in_curated"], 1)
        curated_path = self.output_dir / "curated" / "medidigital_observations.csv"
        with curated_path.open(encoding="utf-8-sig", newline="") as handle:
            curated = list(csv.DictReader(handle))
        self.assertEqual(len(curated), 2)
        self.assertEqual(curated[1]["value"], "")

    def test_rerun_overwrites_instead_of_appending(self):
        first = run(self.input_path, self.output_dir, self.config_path)
        second = run(self.input_path, self.output_dir, self.config_path)
        self.assertEqual(first["record_counts"], second["record_counts"])
        curated_path = self.output_dir / "curated" / "medidigital_observations.csv"
        with curated_path.open(encoding="utf-8-sig", newline="") as handle:
            curated = list(csv.DictReader(handle))
        self.assertEqual(len(curated), 2)

    def test_all_rows_with_duplicate_business_key_are_quarantined(self):
        duplicate = dict(self.rows[0])
        with self.input_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=CSV_FIELDS)
            writer.writeheader()
            writer.writerows([self.rows[0], duplicate])

        report = run(self.input_path, self.output_dir, self.config_path)
        self.assertEqual(report["record_counts"]["curated"], 0)
        self.assertEqual(report["record_counts"]["quarantined"], 2)
        self.assertEqual(report["duplicate_business_key_groups"], 1)


if __name__ == "__main__":
    unittest.main()
