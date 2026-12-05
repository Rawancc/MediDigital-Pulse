# MediDigital Pulse

**An AWS-backed data engineering pipeline and interactive analytics dashboard for exploring digital connectivity across Egypt, Italy, Libya, Morocco, and Tunisia.**

MediDigital Pulse collects World Bank digital connectivity indicators, preserves source responses, normalizes and validates observations, stores project datasets in Amazon S3, and uses AWS Lambda to generate country–indicator summaries and a machine-readable processing report. A Streamlit dashboard provides interactive trend exploration and country comparisons.

**Live dashboard:** [Open MediDigital Pulse](https://medidigital-pulse.streamlit.app/) — deployed on Streamlit Community Cloud and verified for public access.

> **Project snapshot:** 5 countries × 4 indicators × 26 years (2000–2025) = **520 expected observations**. The verified processing run contained **428 non-missing values** and **92 source-missing values**. Missing observations were preserved rather than replaced with zero.

## Dashboard

The dashboard is built with Streamlit, Pandas, and Plotly. It supports:

- Country and indicator selection
- Historical trend exploration over a selectable year range
- Latest-available country comparisons
- Dataset-wide quality checks and completeness visualization
- Filtered observation tables and CSV downloads

### Run the dashboard locally

From the repository root:

```bash
python -m pip install -r requirements.txt
python -m streamlit run dashboard.py
```

The dashboard reads `data/curated/medidigital_observations.csv` and falls back to the staging dataset when the curated file is unavailable. It is read-only and does not call AWS during normal dashboard use.

### Dashboard screenshots

#### Dashboard overview

![MediDigital Pulse dashboard overview](docs/images/dashboard-overview.png)

#### Data quality and completeness

![MediDigital Pulse data quality](docs/images/data-quality.png)

## Countries and indicators

Countries: Egypt (`EGY`), Italy (`ITA`), Libya (`LBY`), Morocco (`MAR`), and Tunisia (`TUN`).

| Indicator code | Indicator | Unit |
|---|---|---|
| `IT.NET.USER.ZS` | Individuals using the Internet | Percent of population |
| `IT.NET.BBND.P2` | Fixed broadband subscriptions | Per 100 people |
| `IT.CEL.SETS.P2` | Mobile cellular subscriptions | Per 100 people |
| `IT.NET.SECR.P6` | Secure Internet servers | Per 1 million people |

**Source:** World Bank Indicators API. Indicator data are attributed to the relevant source organizations, including the International Telecommunication Union (ITU).

## Architecture

```mermaid
flowchart TD
    A[World Bank Indicators API] --> B[Python ingestion]
    B --> C[Raw JSON snapshots and metadata]
    B --> D[Staging CSV]
    D --> E[Python normalization and validation]
    E --> F[Curated observations CSV]
    E --> G[Quarantine output]
    E --> H[Ingestion and transformation quality reports]
    C --> I[Amazon S3 project data lake]
    F --> I
    G --> I
    H --> I
    I --> J[AWS Lambda processor]
    J --> K[Country–indicator summary CSV]
    J --> L[Lambda processing report JSON]
    F --> M[Streamlit dashboard]
    M --> N[Streamlit Community Cloud]
```

The Lambda function was manually invoked in the verified run. An automatic S3 event trigger was not configured; the project does not claim event-driven execution. The public dashboard uses the curated CSV in the GitHub repository and does not make AWS calls during normal use.

## Verified processing results

The verified Lambda execution processed the 520-row expected panel and generated 20 country–indicator summary groups:

- **520** observations processed
- **428** non-missing observations
- **92** missing observations preserved
- **0** invalid records in the verified dataset
- **0** duplicate observation keys
- **0** missing country/indicator/year combinations
- **PASS** data-quality status

The World Bank API snapshot reflects the data available when it was retrieved. Values may change when the source is refreshed.

## Data-quality rules

- Validate required schema fields, configured country and indicator codes, and the 2000–2025 year range.
- Detect duplicate natural keys: `(country_code, indicator_code, year)`.
- Preserve missing source observations as blank/null values; do not impute them as zero.
- Reject malformed, non-finite, or negative numeric values.
- Constrain `IT.NET.USER.ZS` to 0–100 because it is a population percentage.
- Do not cap subscription density or secure-server indicators at 100; those measures can legitimately exceed 100.
- Retain quarantined records and machine-readable quality reports for traceability.

See [`docs/data_dictionary.md`](docs/data_dictionary.md) and [`docs/data_quality_rules.md`](docs/data_quality_rules.md).

## Technology

- Python, Pandas, `requests`, and `boto3`
- Amazon S3 for raw, staging, curated, quarantine, reports, and processed data
- AWS Lambda for serverless aggregation and report generation
- AWS IAM for scoped permissions
- Streamlit and Plotly for the interactive dashboard
- `unittest` for automated tests

## Repository structure

```text
.
├── .streamlit/
│   └── config.toml
├── config/
│   └── indicators.json
├── dashboard.py
├── data/
│   ├── raw/                 # Source API JSON snapshots and metadata
│   ├── staging/             # Normalized staging observations
│   ├── curated/             # Validated observations used by dashboard
│   ├── quarantine/          # Rejected records
│   ├── reports/             # Ingestion, transformation, and Lambda reports
│   └── processed/           # Country–indicator summary output
├── docs/
│   ├── images/              # Dashboard screenshots
│   └── ...                  # Architecture, data dictionary, quality rules, guides
├── src/                     # Ingestion, transformation, and S3 upload code
├── tests/                   # Automated unit tests
├── requirements.txt
├── run_pipeline.py
└── README.md
```

## Run the data pipeline locally

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Run ingestion and transformation separately:

```bash
python src/fetch_world_bank.py
python src/transform_data.py
```

Run the automated tests:

```bash
python -m unittest discover -s tests -v
```

The repository's current test suite contains 12 tests covering normalization, missing-value handling, validation rules, duplicate-key handling, output generation, and rerun behavior.

### AWS operations

The AWS upload and Lambda steps require correctly configured AWS CLI credentials and IAM permissions. They are separate from running the dashboard. Review the scripts and AWS cost controls before invoking cloud operations. Do not commit AWS credentials, access keys, MFA codes, or local AWS credential files.

The Lambda function was manually invoked for the verified run. Deployment packages, account-specific credential files, and IAM policy artifacts are intentionally not included in this repository.

## Documentation

- [`docs/architecture.md`](docs/architecture.md)
- [`docs/data_dictionary.md`](docs/data_dictionary.md)
- [`docs/data_quality_rules.md`](docs/data_quality_rules.md)
- [`docs/dashboard_guide.md`](docs/dashboard_guide.md)
- [`docs/aws_cost_control.md`](docs/aws_cost_control.md)
- [`docs/portfolio_summary.md`](docs/portfolio_summary.md)

## Limitations and attribution

- The Lambda processor aggregates and validates observations; it is not a forecasting or causal-inference model.
- Missing data is reported, not statistically imputed.
- The dashboard is a read-only analytical interface and does not call AWS during normal use.
- This project is not an official World Bank product.
- Review the World Bank's data terms and attribution requirements before redistributing source datasets.
- Add a license for your own code only after selecting and verifying an appropriate license; do not assume that the code license also applies to third-party data.
