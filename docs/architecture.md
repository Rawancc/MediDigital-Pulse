# MediDigital Pulse — Architecture and Operations

## Logical architecture

```mermaid
flowchart LR
  API[World Bank API] --> ING[Python ingestion]
  ING --> RAW[S3 raw JSON + metadata]
  ING --> STG[Local staging CSV]
  STG --> TR[Python transformation + validation]
  TR --> CUR[Curated CSV]
  TR --> Q[Quarantine CSV]
  TR --> R[Quality reports]
  CUR --> S3[(Amazon S3 data lake)]
  RAW --> S3
  Q --> S3
  R --> S3
  S3 --> L[AWS Lambda]
  L --> SUM[Country-indicator summary CSV]
  L --> REP[Lambda quality report JSON]
  SUM --> S3
  REP --> S3
```

## Processing sequence

1. Retrieve selected World Bank Indicators API series for five countries and four indicators across 2000–2025.
2. Retain API response JSON and source metadata.
3. Normalize observations into a staging CSV.
4. Validate schema, key uniqueness, country/indicator/year coverage, missingness, and value constraints.
5. Write curated and quarantine CSVs plus ingestion/transformation reports.
6. Upload local `data/` objects to `s3://data-pipeline-rm-2026-4827/medidigital-pulse/` using the S3-only assumed role.
7. Invoke `project1-csv-data-processor` manually.
8. Lambda reads the curated CSV and writes the 20-group summary and processing report to S3.
9. The runner downloads these two results to `artifacts/lambda/` for local review.

## IAM boundary

The S3 uploader role is named `MediDigitalPulseS3UploaderRole`. It has `s3:ListBucket` restricted by `s3:prefix` to `medidigital-pulse/`, and `s3:GetObject`/`s3:PutObject` restricted to `arn:aws:s3:::data-pipeline-rm-2026-4827/medidigital-pulse/*`. It intentionally has no `s3:DeleteObject` permission.

The Lambda execution role needs `s3:GetObject` on the curated CSV and `s3:PutObject` on the processed summary and Lambda report keys, as well as its basic CloudWatch Logs permissions.

The developer IAM user should have permission to assume only the uploader role and permission to invoke only the named Lambda function. Avoid using the AWS root identity for normal development and never create root access keys.

## Manual invocation design

The S3 bucket notification configuration is intentionally empty. The pipeline runner invokes Lambda after upload. This avoids recursive invocation because the Lambda writes objects into the same S3 bucket.

## Verified reference execution

The successful execution returned:

- `records_processed`: 520
- `summary_groups`: 20
- `records_with_values`: 428
- `records_with_missing_values`: 92
- `invalid_records`: 0
- `duplicate_records`: 0
- `missing_combinations`: 0
- `data_quality.status`: `PASS`

These are the values from the documented run on 2026-11-30; future source refreshes can change observed values or missingness.
