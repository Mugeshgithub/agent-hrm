# The app on AWS

One server in Paris (eu-west-3), described in [infra/](../infra/) (Terraform) and [deploy/](../deploy/) (Docker). Why: entry 54 of
[decisions.md](decisions.md).

| What | Where | $ a month |
|---|---|---|
| API, web app, HTTPS, daily jobs, law sync | EC2 t4g.small, 20 GB, public address | 19.23 |
| Database, one copy, 7 days of backups | RDS db.t4g.micro, 20 GB | 15.80 |
| Secrets | Secrets Manager, one entry | 0.40 |
| Images, files, alarms | ECR, S3, CloudWatch | about 1.30 |

Prices read on 29 November 2026, before VAT. The nightly evals stay on GitHub.

## Backups and deleted data

**Deleted data leaves backups within 7 days.** The database's automatic backups are kept 7 days. In S3, the old version of a deleted file is
removed 6 days after the deletion, rounded up by S3 to the next midnight UTC, so on day 7 (S3 then removes it in the background).

- **Undo:** for up to 7 days a deleted file can be brought back in the S3 console, by the account's owner, not by the app.
- **After restoring the database,** people erased since that backup are back: run the retention job, and erase again anyone who withdrew.
- **Manual snapshots never expire.** Deleting the database also makes a last one ("hrm-final"): delete each by hand within 7 days, or the sentence above is
  not true. Terraform's own state bucket holds no personal data.
- The server's logs stay on the server, 30 MB at most per container, and hold no conversation.

## What the owner sets up, once

1. An AWS account with MFA on the root user, and IAM Identity Center with one user for daily work (AdministratorAccess).
2. On the Mac: `brew install awscli`, `brew tap hashicorp/tap && brew install hashicorp/tap/terraform`, then `aws configure sso` and
   `aws sso login` (Terraform 1.11 or newer).
3. `infra/terraform.tfvars` (ignored by git): `alert_email = "..."`.

## Creating it (only after the plan is approved)

```bash
cd infra/bootstrap && terraform init && terraform apply                       # the state's bucket
cd .. && terraform init -backend-config="bucket=<state_bucket printed above>"
terraform plan -out=hrm.tfplan                                                # read it
terraform apply hrm.tfplan
```

4. Confirm the alert email AWS sends.
5. DNS: an `A` record `hr` pointing to `server_address`.
6. Secrets Manager, entry `hrm/app`: paste a JSON object with `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `HRM_SESSION_SECRET` (a new random
   one), `PISTE_CLIENT_ID`, `PISTE_CLIENT_SECRET`, `PISTE_ENV`. No Langfuse keys until the CV check is done.
7. `deploy/release.sh`, then the go-live steps (their own PR): the law articles, the first HR account, the timers.

## Day to day

- **Deploy:** `aws sso login`, then `deploy/release.sh` on an up-to-date `main`. A version that does not start is replaced by the one before
  (a database migration is not undone).
- **A shell on the server:** `aws ssm start-session --target <server_id>`. There is no SSH.
- **A job by hand:** `sudo hrm-job python recruitment_jobs.py`.
- **A new database password:** raise `db_password_version`, `terraform apply`, then on the server `sudo docker restart hrm-api-1`
  (the app reads the address when it starts).
- **Checks without AWS:** `terraform fmt -check -recursive`, `terraform validate`, `terraform test`.
