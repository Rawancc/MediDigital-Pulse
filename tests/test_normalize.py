import unittest
from src.fetch_world_bank import normalize_observation


class NormalizeObservationTests(unittest.TestCase):
    def setUp(self):
        self.indicator = {
            "code": "IT.NET.USER.ZS",
            "name": "Individuals using the Internet (% of population)",
            "unit": "% of population",
            "source_organization": "International Telecommunication Union (ITU)",
            "source_url": "https://data.worldbank.org/indicator/IT.NET.USER.ZS",
        }

    def test_normalizes_numeric_observation(self):
        row = {
            "country": {"id": "EGY", "value": "Egypt"},
            "countryiso3code": "EGY",
            "date": "2023",
            "value": "72.2",
            "indicator": {"id": "IT.NET.USER.ZS", "value": self.indicator["name"]},
            "obs_status": "",
        }
        result = normalize_observation(row, self.indicator, "2026-11-24T00:00:00+00:00", 2000, 2025)
        self.assertEqual(result["country_code"], "EGY")
        self.assertEqual(result["year"], 2023)
        self.assertAlmostEqual(result["value"], 72.2)

    def test_keeps_missing_value_as_none_not_zero(self):
        row = {
            "country": {"id": "LBY", "value": "Libya"},
            "countryiso3code": "LBY",
            "date": "2023",
            "value": None,
            "indicator": {"id": "IT.NET.USER.ZS", "value": self.indicator["name"]},
        }
        result = normalize_observation(row, self.indicator, "2026-11-24T00:00:00+00:00", 2000, 2025)
        self.assertIsNone(result["value"])

    def test_rejects_out_of_range_year(self):
        row = {
            "country": {"id": "EGY", "value": "Egypt"},
            "countryiso3code": "EGY",
            "date": "1999",
            "value": "10",
            "indicator": {"id": "IT.NET.USER.ZS", "value": self.indicator["name"]},
        }
        with self.assertRaises(ValueError):
            normalize_observation(row, self.indicator, "2026-11-24T00:00:00+00:00", 2000, 2025)


if __name__ == "__main__":
    unittest.main()
