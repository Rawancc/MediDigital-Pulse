from __future__ import annotations

import argparse
import mimetypes
import sys
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError, ProfileNotFound


# AWS configuration
AWS_PROFILE = "medidigital-pulse-s3"
AWS_REGION = "eu-central-1"
S3_BUCKET = "data-pipeline-rm-2026-4827"
S3_PREFIX = "medidigital-pulse"

# Local project configuration
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"


def get_data_files() -> list[Path]:
    """Find all project data files, excluding Git placeholder files."""
    if not DATA_DIR.exists():
        raise FileNotFoundError(f"Data folder not found: {DATA_DIR}")

    files = [
        path
        for path in DATA_DIR.rglob("*")
        if path.is_file()
        and path.name != ".gitkeep"
        and "__pycache__" not in path.parts
    ]

    return sorted(files)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Upload MediDigital Pulse data files to AWS S3."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Actually upload files. Without this option, only preview uploads.",
    )
    args = parser.parse_args()

    try:
        files = get_data_files()
    except (FileNotFoundError, OSError) as exc:
        print(f"ERROR: {exc}")
        return 1

    if not files:
        print("No data files found. Nothing to upload.")
        return 1

    total_bytes = sum(path.stat().st_size for path in files)

    print("=" * 65)
    print("MEDIDIGITAL PULSE - AWS S3 UPLOADER")
    print("=" * 65)
    print(f"Local data folder: {DATA_DIR}")
    print(f"Target bucket:     {S3_BUCKET}")
    print(f"Target prefix:     {S3_PREFIX}/")
    print(f"Files discovered:  {len(files)}")
    print(f"Total size:        {total_bytes:,} bytes")

    if not args.apply:
        print("\nMODE: DRY RUN (no AWS files will be changed)\n")

        for path in files:
            relative_path = path.relative_to(DATA_DIR).as_posix()
            s3_key = f"{S3_PREFIX}/{relative_path}"
            print(f"[PREVIEW] {path.name} -> s3://{S3_BUCKET}/{s3_key}")

        print("\nDry run complete. No files were uploaded.")
        print("Actual uploads require the --apply option.")
        return 0

    print("\nMODE: LIVE UPLOAD")
    print("Connecting to AWS...\n")

    try:
        session = boto3.Session(
            profile_name=AWS_PROFILE,
            region_name=AWS_REGION,
        )
        s3 = session.client("s3")

        uploaded = 0

        for path in files:
            relative_path = path.relative_to(DATA_DIR).as_posix()
            s3_key = f"{S3_PREFIX}/{relative_path}"

            content_type = (
                mimetypes.guess_type(path.name)[0]
                or "application/octet-stream"
            )

            s3.upload_file(
                str(path),
                S3_BUCKET,
                s3_key,
                ExtraArgs={"ContentType": content_type},
            )

            # Verify the uploaded object's size.
            response = s3.head_object(
                Bucket=S3_BUCKET,
                Key=s3_key,
            )

            local_size = path.stat().st_size
            cloud_size = response["ContentLength"]

            if local_size != cloud_size:
                raise RuntimeError(
                    f"Size mismatch for {s3_key}: "
                    f"local={local_size}, cloud={cloud_size}"
                )

            uploaded += 1
            print(f"[UPLOADED] {relative_path} ({cloud_size:,} bytes)")

        print("\n" + "=" * 65)
        print("UPLOAD COMPLETED SUCCESSFULLY")
        print(f"Files uploaded and verified: {uploaded}/{len(files)}")
        print("=" * 65)

        return 0

    except (BotoCoreError, ClientError, ProfileNotFound) as exc:
        print(f"\nAWS ERROR: {exc}")
        return 1
    except Exception as exc:
        print(f"\nERROR: {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())