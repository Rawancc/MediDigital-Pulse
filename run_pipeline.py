from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
AWS_PROFILE_LAMBDA = "medidigital-developer"
AWS_PROFILE_S3 = "medidigital-pulse-s3"
AWS_REGION = "eu-central-1"
BUCKET = "data-pipeline-rm-2026-4827"
PREFIX = "medidigital-pulse"
FUNCTION_NAME = "project1-csv-data-processor"
ARTIFACTS = ROOT / "artifacts" / "lambda"


def run(command: list[str], label: str, *, cwd: Path = ROOT) -> str:
    print(f"\n{'=' * 72}\n{label}\n{'=' * 72}")
    print("$", subprocess.list2cmdline(command))
    result = subprocess.run(command, cwd=cwd, text=True, capture_output=True)
    if result.stdout:
        print(result.stdout.rstrip())
    if result.stderr:
        print(result.stderr.rstrip(), file=sys.stderr)
    if result.returncode != 0:
        raise RuntimeError(f"Step failed: {label} (exit code {result.returncode})")
    return result.stdout


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the MediDigital Pulse local-to-AWS data pipeline."
    )
    parser.add_argument(
        "--skip-fetch", action="store_true",
        help="Reuse existing raw/staging data instead of fetching World Bank data."
    )
    parser.add_argument(
        "--skip-tests", action="store_true",
        help="Skip the local unit test suite."
    )
    parser.add_argument(
        "--skip-upload", action="store_true",
        help="Do not upload local data files to S3."
    )
    parser.add_argument(
        "--skip-lambda", action="store_true",
        help="Do not invoke the AWS Lambda processor."
    )
    args = parser.parse_args()

    if not (ROOT / "src" / "fetch_world_bank.py").is_file():
        print("ERROR: Run this script from the MediDigital Pulse project root.")
        return 2
    if shutil.which("aws") is None:
        print("ERROR: AWS CLI was not found on PATH. Open a new terminal and run aws --version.")
        return 2

    ARTIFACTS.mkdir(parents=True, exist_ok=True)

    try:
        if not args.skip_fetch:
            run([sys.executable, "src/fetch_world_bank.py"], "1/6 — Fetch World Bank data")
        else:
            print("\nSkipping World Bank fetch; reusing existing local data.")

        run([sys.executable, "src/transform_data.py"], "2/6 — Transform and validate data")

        if not args.skip_tests:
            run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
                "3/6 — Run unit tests",
            )
        else:
            print("\nSkipping unit tests by request.")

        if not args.skip_upload:
            run(
                [sys.executable, "src/upload_to_s3.py", "--apply"],
                "4/6 — Upload data to S3 using the restricted S3 role",
            )
        else:
            print("\nSkipping S3 upload by request.")

        if not args.skip_lambda:
            response_file = ARTIFACTS / "pipeline_lambda_response.json"
            invoke_cmd = [
                "aws", "lambda", "invoke",
                "--function-name", FUNCTION_NAME,
                "--cli-binary-format", "raw-in-base64-out",
                "--payload", "{}",
                "--profile", AWS_PROFILE_LAMBDA,
                "--region", AWS_REGION,
                str(response_file),
            ]
            metadata = run(invoke_cmd, "5/6 — Invoke the existing AWS Lambda processor")
            try:
                meta_obj = json.loads(metadata)
            except json.JSONDecodeError as exc:
                raise RuntimeError("Could not parse AWS Lambda invocation metadata.") from exc
            if meta_obj.get("FunctionError"):
                raise RuntimeError(f"Lambda reported FunctionError: {meta_obj['FunctionError']}")

            payload = json.loads(response_file.read_text(encoding="utf-8"))
            print("Lambda response:", json.dumps(payload, indent=2))
            if payload.get("statusCode") != 200 or payload.get("data_quality_status") != "PASS":
                raise RuntimeError("Lambda response did not report statusCode 200 and data_quality_status PASS.")

            run(
                [
                    "aws", "s3", "cp",
                    f"s3://{BUCKET}/{PREFIX}/processed/country_indicator_summary.csv",
                    str(ARTIFACTS / "country_indicator_summary.csv"),
                    "--profile", AWS_PROFILE_S3, "--region", AWS_REGION,
                ],
                "6/6 — Download and verify the Lambda summary output",
            )
            run(
                [
                    "aws", "s3", "cp",
                    f"s3://{BUCKET}/{PREFIX}/reports/lambda_processing_report.json",
                    str(ARTIFACTS / "lambda_processing_report.json"),
                    "--profile", AWS_PROFILE_S3, "--region", AWS_REGION,
                ],
                "Download the Lambda quality report",
            )

            report = json.loads(
                (ARTIFACTS / "lambda_processing_report.json").read_text(encoding="utf-8")
            )
            quality = report.get("data_quality", {})
            if quality.get("status") != "PASS":
                raise RuntimeError("Downloaded Lambda report does not show data_quality.status=PASS.")
            print("\nVerified report:")
            print(f"  Records: {report.get('records_received')}")
            print(f"  Values present: {report.get('records_with_values')}")
            print(f"  Missing values preserved: {report.get('records_with_missing_values')}")
            print(f"  Country-indicator groups: {report.get('country_indicator_groups')}")
            print(f"  Quality status: {quality.get('status')}")
        else:
            print("\nSkipping Lambda invocation by request.")

        print("\n" + "=" * 72)
        print("MEDIDIGITAL PULSE PIPELINE COMPLETED")
        print("=" * 72)
        print(f"Project root: {ROOT}")
        print(f"Lambda artifacts: {ARTIFACTS}")
        return 0

    except (RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"\nPIPELINE FAILED: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
