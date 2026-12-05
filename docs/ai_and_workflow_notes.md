# Project workflow, tool use, and explaining your implementation

## Terminal versus console

Using Command Prompt, AWS CLI, and Python scripts is a normal professional workflow for data engineering. The AWS Console and CLI are two interfaces to AWS APIs; neither makes a project inherently more or less authentic. Python/Boto3 and AWS CLI are commonly used to make work reproducible and scriptable.

## Be able to explain these project decisions

1. **Natural key:** one observation is identified by `(country_code, indicator_code, year)`.
2. **Missing values:** a blank means the source has no observation for that country/indicator/year; it is not zero. The pipeline preserves it.
3. **Validation boundaries:** subscription counts per 100 people may exceed 100; the Internet-use percentage is bounded from 0 to 100.
4. **Data layers:** raw API responses support lineage; staging is normalized input; curated is the validated analytical table; quarantine and reports record quality outcomes.
5. **Cloud processing:** the pipeline runner uploads curated data to S3 and invokes Lambda. Lambda reads the curated CSV and writes an aggregate CSV and quality JSON. It is manually invoked rather than triggered by an S3 event.
6. **Permissions:** the S3 uploader assumes a role restricted to the project prefix; the developer identity can invoke the named Lambda function.
7. **Dashboard:** Streamlit is a local, read-only interface. It reads the curated CSV and does not incur AWS compute charges.

## AI assistance and academic/professional integrity

Do not claim that every line was independently authored if that is not true. Follow the disclosure rules of the school, employer, or application. You can accurately describe your own work as designing, integrating, testing, debugging, and validating the pipeline with AI assistance, provided that reflects what you actually did.

There is no reliable universal marker in a Python file or a terminal transcript that proves AI was used. Reviewers are more likely to assess whether you understand the code, can explain design decisions, identify limitations, and make a small change without blindly copying instructions. Do not fabricate authorship history or commits.

## Suggested practical ownership check

Before an interview, be able to:

- Explain `fetch_world_bank.py`, `transform_data.py`, `upload_to_s3.py`, `run_pipeline.py`, and the Lambda handler at a high level.
- Trace one observation from World Bank API JSON through staging, curated CSV, S3, Lambda summary, and dashboard.
- Explain the report's 520 total, 428 available, and 92 missing values.
- Change one dashboard filter or chart label yourself and rerun the app.
- Explain what would happen if a duplicate key or negative value appeared.
- State the limitations: source data snapshot, missingness, no forecasting/causal inference, and manual Lambda invocation.
