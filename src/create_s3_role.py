import json
import sys

import boto3
from botocore.exceptions import ClientError


AWS_PROFILE = "medidigital-pulse"
AWS_REGION = "eu-central-1"

BUCKET = "data-pipeline-rm-2026-4827"
PREFIX = "medidigital-pulse"

ROLE_NAME = "MediDigitalPulseS3UploaderRole"
POLICY_NAME = "MediDigitalPulseS3PrefixAccess"


def main():
    session = boto3.Session(
        profile_name=AWS_PROFILE,
        region_name=AWS_REGION,
    )

    sts = session.client("sts")
    iam = session.client("iam")

    identity = sts.get_caller_identity()
    account_id = identity["Account"]
    current_arn = identity["Arn"]

    print("Authenticated AWS identity:", current_arn)

    if not current_arn.endswith(":root"):
        print("ERROR: This setup expects your current root login.")
        print("No IAM resources were changed.")
        return 1

    # Trust only the root principal of this AWS account.
    trust_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {
                    "AWS": f"arn:aws:iam::{account_id}:root"
                },
                "Action": "sts:AssumeRole",
                "Condition": {
                    "ArnEquals": {
                        "aws:PrincipalArn":
                            f"arn:aws:iam::{account_id}:root"
                    }
                },
            }
        ],
    }

    # Allow listing only within the project prefix.
    # Allow reading and uploading objects, but not deleting them.
    access_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "ListMediDigitalPrefix",
                "Effect": "Allow",
                "Action": "s3:ListBucket",
                "Resource": f"arn:aws:s3:::{BUCKET}",
                "Condition": {
                    "StringLike": {
                        "s3:prefix": [
                            PREFIX,
                            f"{PREFIX}/*",
                        ]
                    }
                },
            },
            {
                "Sid": "ReadAndUploadMediDigitalObjects",
                "Effect": "Allow",
                "Action": [
                    "s3:GetObject",
                    "s3:PutObject",
                ],
                "Resource": (
                    f"arn:aws:s3:::{BUCKET}/{PREFIX}/*"
                ),
            },
        ],
    }

    role_arn = (
        f"arn:aws:iam::{account_id}:role/{ROLE_NAME}"
    )

    try:
        try:
            iam.create_role(
                RoleName=ROLE_NAME,
                AssumeRolePolicyDocument=json.dumps(trust_policy),
                Description=(
                    "Restricted access for MediDigital Pulse S3 uploads"
                ),
                MaxSessionDuration=3600,
            )
            print("Created IAM role.")

        except iam.exceptions.EntityAlreadyExistsException:
            iam.update_assume_role_policy(
                RoleName=ROLE_NAME,
                PolicyDocument=json.dumps(trust_policy),
            )
            print("Updated existing IAM role trust policy.")

        iam.put_role_policy(
            RoleName=ROLE_NAME,
            PolicyName=POLICY_NAME,
            PolicyDocument=json.dumps(access_policy),
        )

        print("\nRole setup completed.")
        print("Role name:", ROLE_NAME)
        print("Role ARN:", role_arn)
        print("Bucket:", BUCKET)
        print("Allowed prefix:", PREFIX + "/")
        print("Allowed actions: ListBucket, GetObject, PutObject")
        print("Delete permissions: NONE")

        return 0

    except ClientError as exc:
        print("\nAWS ERROR:", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())