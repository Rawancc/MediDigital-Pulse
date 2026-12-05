# Portfolio Summary — MediDigital Pulse

## Suggested CV entry

**MediDigital Pulse | AWS Cloud Data Engineering Project**

- Built a Python data pipeline that ingests World Bank digital-connectivity indicators for Egypt, Italy, Libya, Morocco, and Tunisia across 2000–2025, retaining raw API responses and source metadata for lineage.
- Implemented normalization and data-quality checks for schema, expected panel coverage, duplicate keys, invalid values, and missing observations; preserved missing values rather than imputing zero.
- Organized raw, staging, curated, quarantine, report, and processed datasets in Amazon S3, and automated scoped uploads using Boto3 and an IAM assumed role.
- Deployed an AWS Lambda processor to validate 520 observations and generate 20 country-indicator summary groups and a machine-readable quality report; the verified run had zero invalid records and zero duplicate keys.

## Accurate description

This is a batch data-engineering and serverless aggregation pipeline. Lambda is manually invoked by the runner; it is not currently an automatically event-triggered streaming pipeline. Do not describe it as real-time, predictive, or production-scale unless those capabilities are separately implemented and tested.
