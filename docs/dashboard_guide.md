# MediDigital Pulse Dashboard

## Purpose

The Streamlit dashboard is a local, read-only presentation layer over the curated World Bank observations. It does not call AWS, mutate data, fill missing observations, or create cloud resources.

## Install and run (Windows)

From the project root (the folder containing `src`, `data`, and `README.md`):

```cmd
python -m pip install -r requirements-dashboard.txt
python -m streamlit run dashboard.py
```

Alternatively, double-click `run_dashboard.bat`. It expects the existing virtual environment at `..\.venv`; if it is not present, it falls back to `python` from PATH.

The app reads `data/curated/medidigital_observations.csv`. If that file is absent, it attempts `data/staging/world_bank_observations.csv`. Run `python src\transform_data.py` first if neither file is available.

## Dashboard pages

- **Trends:** selected indicator over time for one or more countries; missing observations remain gaps.
- **Country comparison:** latest available values and country-level summary statistics. Latest years can differ, and the app displays the relevant year to avoid implying a same-year comparison.
- **Data quality:** duplicate-key, year, negative-value, Internet-use percentage-range, and expected-panel checks; completeness by country and indicator.
- **Data explorer:** filtered records, indicator reference table, and CSV download.

## Important interpretation notes

- The four indicators do not share the same unit. Do not compare their raw magnitudes with one another.
- Mobile and fixed-broadband subscriptions per 100 people can exceed 100 because subscriptions are not the same as unique people.
- Only `IT.NET.USER.ZS` is constrained to 0–100 because it measures individuals using the Internet as a percentage of population.
- Missing values are not zero and are not interpolated.
- The latest available year can differ by country because the source data can have different reporting coverage.
- The dashboard's quick checks complement, but do not replace, the unit tests and ingestion/transformation/Lambda quality reports.

## Screenshot for a portfolio

Select one indicator, keep all five countries selected, use 2000–2025, and capture the Trends and Data quality tabs. Include a caption with the data snapshot date and clearly state that it is a local dashboard built over a World Bank API snapshot.
