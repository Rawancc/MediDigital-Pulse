# MediDigital Pulse — Data Quality Rules

## Record identity

The business key is `(country_code, indicator_code, year)`. A repeated business
key is quarantined rather than silently keeping an arbitrary copy.

## Structural checks

- Required country, indicator, year, descriptive metadata, source and retrieval
  timestamp fields must be present.
- Country and indicator codes must exist in `config/indicators.json`.
- Year must be an integer within the configured inclusive range.
- Observations must be numeric or blank, and numeric values must be finite.

## Domain checks

- Negative indicator values are rejected.
- `IT.NET.USER.ZS` is a population percentage and must be between 0 and 100.
- Subscription density and secure-server indicators are rates per population;
  values above 100 are possible and must not be rejected as percentages.
- The unit in each row must match the indicator configuration.

## Missing observations

A blank World Bank observation is a source-data gap, not a malformed record.
It remains in the curated output and is counted in the quality report. It is
not replaced with zero and is not sent to quarantine.

## Outputs

- `data/curated/medidigital_observations.csv`: records that pass validation.
- `data/quarantine/rejected_records.csv`: rejected records and reasons.
- `data/reports/transformation_quality_report.json`: run counts, missingness,
  coverage and validation results.

The transformation overwrites these derived outputs from the staging CSV on
each run. It does not append to old outputs, so rerunning the same input does
not multiply records.
