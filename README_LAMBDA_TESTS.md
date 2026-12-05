# MediDigital Pulse Lambda tests

This package contains a clean source copy of the Lambda processor and offline unit tests.

## Files

- `src/lambda_function.py` — Lambda implementation. The real S3 bucket name is not hard-coded; configure `MEDIDIGITAL_BUCKET` in AWS Lambda before deploying this source.
- `tests/test_lambda_function.py` — 18 unit tests covering valid full-panel processing, summaries, missing observations, duplicates, malformed/non-finite/negative numbers, indicator-specific bounds, years, schema, unexpected codes, and the mocked S3 handler.

## Run

From the repository root:

```cmd
python -m unittest discover -s tests -v
```

The handler test mocks `boto3.client`; no AWS requests are made and no AWS resources are changed.

**Important:** This is a repository source copy for review and testing. It does not update the currently deployed AWS Lambda function. If this code is deployed later, set the `MEDIDIGITAL_BUCKET` Lambda environment variable to the intended bucket name first.
