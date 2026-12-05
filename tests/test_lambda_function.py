"""Offline unit tests for MediDigital Pulse's Lambda processor."""

import csv
import io
import json
import unittest
from unittest.mock import patch

from src import lambda_function


COUNTRIES = {
    "EGY": "Egypt",
    "ITA": "Italy",
    "LBY": "Libya",
    "MAR": "Morocco",
    "TUN": "Tunisia",
}
INDICATORS = {
    "IT.NET.USER.ZS": ("Individuals using the Internet", "% of population", "45.5"),
    "IT.NET.BBND.P2": ("Fixed broadband subscriptions", "per 100 people", "110.5"),
    "IT.CEL.SETS.P2": ("Mobile cellular subscriptions", "per 100 people", "125.5"),
    "IT.NET.SECR.P6": ("Secure Internet servers", "per 1 million people", "210.5"),
}
YEARS = range(2000, 2026)
CSV_FIELDS = [
    "country_code", "country_name", "indicator_code", "indicator_name", "year",
    "value", "unit", "source_organization", "observation_status",
    "retrieved_at_utc", "source_url",
]


def make_rows():
    """Build the complete 5 x 4 x 26 panel with one legitimate missing value."""
    rows = []
    for country_code, country_name in COUNTRIES.items():
        for indicator_code, (indicator_name, unit, base_value) in INDICATORS.items():
            for year in YEARS:
                value = base_value
                if country_code == "EGY" and indicator_code == "IT.NET.USER.ZS" and year == 2000:
                    value = ""  # One source-missing observation.
                rows.append({
                    "country_code": country_code,
                    "country_name": country_name,
                    "indicator_code": indicator_code,
                    "indicator_name": indicator_name,
                    "year": str(year),
                    "value": value,
                    "unit": unit,
                    "source_organization": "International Telecommunication Union",
                    "observation_status": "missing" if value == "" else "available",
                    "retrieved_at_utc": "2026-12-01T00:00:00Z",
                    "source_url": "https://api.worldbank.org/v2/",
                })
    return rows


def to_csv(rows, fields=None):
    output = io.StringIO(newline="")
    writer = csv.DictWriter(
        output, fieldnames=fields or CSV_FIELDS, lineterminator="\n", extrasaction="ignore"
    )
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def find_row(rows, country="EGY", indicator="IT.NET.USER.ZS", year="2001"):
    return next(
        row for row in rows
        if row["country_code"] == country
        and row["indicator_code"] == indicator
        and row["year"] == year
    )


class ProcessCsvTests(unittest.TestCase):
    def setUp(self):
        self.rows = make_rows()

    def process_rows(self, rows):
        return lambda_function.process_csv(to_csv(rows))

    def summary_for(self, summary_csv, country, indicator):
        return next(
            row for row in csv.DictReader(io.StringIO(summary_csv))
            if row["country_code"] == country and row["indicator_code"] == indicator
        )

    def test_valid_full_panel_generates_twenty_summary_groups(self):
        summary_csv, report = self.process_rows(self.rows)
        summaries = list(csv.DictReader(io.StringIO(summary_csv)))

        self.assertEqual(report["records_received"], 520)
        self.assertEqual(report["records_with_values"], 519)
        self.assertEqual(report["records_with_missing_values"], 1)
        self.assertEqual(report["country_indicator_groups"], 20)
        self.assertEqual(report["data_quality"]["status"], "PASS")
        self.assertEqual(len(summaries), 20)

    def test_missing_observation_is_preserved_in_group_summary(self):
        summary_csv, report = self.process_rows(self.rows)
        row = self.summary_for(summary_csv, "EGY", "IT.NET.USER.ZS")

        self.assertEqual(row["observation_count"], "26")
        self.assertEqual(row["available_value_count"], "25")
        self.assertEqual(row["missing_value_count"], "1")
        self.assertEqual(report["data_quality"]["missing_values_preserved"], True)
        self.assertFalse(report["data_quality"]["missing_values_filled_with_zero"])

    def test_subscription_density_above_100_is_accepted(self):
        summary_csv, report = self.process_rows(self.rows)
        row = self.summary_for(summary_csv, "EGY", "IT.NET.BBND.P2")

        self.assertEqual(row["minimum_value"], "110.5")
        self.assertEqual(report["data_quality"]["status"], "PASS")

    def test_group_with_all_missing_values_has_blank_statistics(self):
        for row in self.rows:
            if row["country_code"] == "EGY" and row["indicator_code"] == "IT.NET.USER.ZS":
                row["value"] = ""
        summary_csv, report = self.process_rows(self.rows)
        row = self.summary_for(summary_csv, "EGY", "IT.NET.USER.ZS")

        self.assertEqual(row["observation_count"], "26")
        self.assertEqual(row["available_value_count"], "0")
        self.assertEqual(row["missing_value_count"], "26")
        self.assertEqual(row["minimum_value"], "")
        self.assertEqual(row["maximum_value"], "")
        self.assertEqual(row["average_value"], "")
        self.assertEqual(row["latest_available_year"], "")
        self.assertEqual(report["records_with_missing_values"], 26)

    def test_duplicate_observation_key_is_rejected(self):
        rows = self.rows + [dict(self.rows[0])]
        with self.assertRaisesRegex(ValueError, "duplicates=1"):
            self.process_rows(rows)

    def test_missing_expected_observation_is_rejected(self):
        rows = self.rows[1:]
        with self.assertRaisesRegex(ValueError, "missing combinations=1"):
            self.process_rows(rows)

    def test_malformed_numeric_value_is_rejected(self):
        find_row(self.rows)["value"] = "not-a-number"
        with self.assertRaisesRegex(ValueError, "invalid or negative value"):
            self.process_rows(self.rows)

    def test_negative_value_is_rejected(self):
        find_row(self.rows)["value"] = "-0.01"
        with self.assertRaisesRegex(ValueError, "invalid or negative value"):
            self.process_rows(self.rows)

    def test_internet_user_percentage_above_100_is_rejected(self):
        find_row(self.rows)["value"] = "100.01"
        with self.assertRaisesRegex(ValueError, "internet-user percentage exceeds 100"):
            self.process_rows(self.rows)

    def test_non_finite_numeric_value_is_rejected(self):
        find_row(self.rows)["value"] = "NaN"
        with self.assertRaisesRegex(ValueError, "invalid or negative value"):
            self.process_rows(self.rows)

    def test_invalid_year_is_rejected(self):
        find_row(self.rows)["year"] = "not-a-year"
        with self.assertRaisesRegex(ValueError, "invalid year"):
            self.process_rows(self.rows)

    def test_year_outside_expected_range_is_rejected(self):
        find_row(self.rows)["year"] = "1999"
        with self.assertRaisesRegex(ValueError, "year outside 2000-2025"):
            self.process_rows(self.rows)

    def test_unexpected_country_is_rejected(self):
        find_row(self.rows)["country_code"] = "XXX"
        with self.assertRaisesRegex(ValueError, "unexpected country XXX"):
            self.process_rows(self.rows)

    def test_unexpected_indicator_is_rejected(self):
        find_row(self.rows)["indicator_code"] = "UNKNOWN.INDICATOR"
        with self.assertRaisesRegex(ValueError, "unexpected indicator UNKNOWN.INDICATOR"):
            self.process_rows(self.rows)

    def test_missing_required_column_is_rejected(self):
        fields = [field for field in CSV_FIELDS if field != "source_url"]
        with self.assertRaisesRegex(ValueError, "Missing required columns"):
            lambda_function.process_csv(to_csv(self.rows, fields=fields))

    def test_empty_csv_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "CSV has no header row"):
            lambda_function.process_csv("")


class LambdaHandlerTests(unittest.TestCase):
    def test_handler_reads_s3_and_writes_summary_and_report(self):
        input_csv = to_csv(make_rows()).encode("utf-8")
        s3_mock = unittest.mock.MagicMock()
        s3_mock.get_object.return_value = {"Body": io.BytesIO(input_csv)}

        with patch.object(lambda_function, "BUCKET", "unit-test-bucket"), \
             patch.object(lambda_function.boto3, "client", return_value=s3_mock):
            result = lambda_function.lambda_handler({}, None)

        self.assertEqual(result["statusCode"], 200)
        self.assertEqual(result["records_processed"], 520)
        self.assertEqual(result["summary_groups"], 20)
        self.assertTrue(result["missing_values_preserved"])
        self.assertEqual(s3_mock.get_object.call_count, 1)
        self.assertEqual(s3_mock.put_object.call_count, 2)

        writes = s3_mock.put_object.call_args_list
        written_keys = {call.kwargs["Key"] for call in writes}
        self.assertEqual(written_keys, {lambda_function.SUMMARY_KEY, lambda_function.REPORT_KEY})

        report_call = next(call for call in writes if call.kwargs["Key"] == lambda_function.REPORT_KEY)
        saved_report = json.loads(report_call.kwargs["Body"].decode("utf-8"))
        self.assertEqual(saved_report["data_quality"]["status"], "PASS")

    def test_handler_refuses_to_run_without_bucket_configuration(self):
        with patch.object(lambda_function, "BUCKET", "YOUR_BUCKET_NAME"):
            with self.assertRaisesRegex(RuntimeError, "MEDIDIGITAL_BUCKET"):
                lambda_function.lambda_handler({}, None)


if __name__ == "__main__":
    unittest.main()
