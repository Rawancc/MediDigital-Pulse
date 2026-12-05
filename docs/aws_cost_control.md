# AWS Cost-Control and Shutdown Checklist

## While developing

- Use the `medidigital-pulse-s3` assumed-role profile for S3 operations.
- Use the `medidigital-developer` IAM user only for the narrowly scoped Lambda invocation permission.
- Avoid using the root user for normal work; do not create root access keys.
- Keep S3 event notifications disabled unless a carefully filtered event-driven design is intentionally implemented and tested.
- Avoid provisioning databases, NAT gateways, EC2 instances, provisioned Lambda concurrency, or other resources not needed by this project.
- Check AWS Billing and Cost Explorer periodically. Credit balance is not a guarantee that every service or usage type is free.

## Before leaving the project idle

1. Keep a complete local backup of the source code, `data/`, `docs/`, `tests/`, and `artifacts/lambda/` outputs.
2. Confirm that the S3 summary and Lambda report have been downloaded locally.
3. Review the Lambda function and its triggers. Delete the function only if it is no longer needed for a live portfolio demonstration.
4. Review `/aws/lambda/project1-csv-data-processor` in CloudWatch Logs. Logs can continue to incur storage charges; retain or delete them intentionally.
5. S3 storage continues to incur charges while objects remain stored. Download and verify the bucket contents before deleting any object or bucket.
6. Disable or remove credentials that are no longer required. Do not leave long-lived access keys enabled.
7. Recheck Billing/Cost Explorer after cleanup.

## Important

There is no universal AWS sleep switch. Keeping S3 data stored is not the same as running compute, and an idle Lambda generally does not incur invocation/duration charges, but ancillary services and stored objects can still cost money. Always inspect the account's actual resources and billing data before assuming the account is at zero cost.
