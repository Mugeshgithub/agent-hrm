# The app on AWS

One server in Stockholm (eu-north-1), described in [infra/](../infra/) (Terraform) and [deploy/](../deploy/) (Docker). Why: entries 54 and 55 of
[decisions.md](decisions.md).

| What | Where | $ a month |
|---|---|---|
| API, web app, HTTPS, daily jobs, law sync | EC2 t4g.small, 20 GB, public address | 17.88 |
| Database, one copy, 1 day of backups | RDS db.t4g.micro, 20 GB | 14.08 |
| Secrets | Secrets Manager, one entry | 0.40 |
| Images, files, alarms | ECR, S3, CloudWatch | about 1.30 |

$33.66, before VAT, at AWS's prices of 29 November 2026. The nightly evals stay on GitHub.

**Demo data only.** The account is on the AWS Free plan: it ends on 19 May 2027, or when its credits run out, and is then suspended. Before any
real person's data: the Paid plan, then `backup_days = 7`.

## Backups and deleted data

**Deleted data normally leaves backups within about 7 days.** The database's automatic backups are kept 1 day (7 at most, `backup_days`). In S3, the old version of a deleted file is
marked for removal 6 days after the deletion, rounded up by S3 to the next midnight UTC, and removed in the background, sometimes a little later. So do not
promise an exact day: "deleted from our system today, and backup copies are erased automatically, normally within about 7 days".

- **Undo:** for 6 days a deleted file can be brought back in the S3 console, by the account's owner, not by the app.
- **After restoring the database,** people erased since that backup are back: run the retention job, and erase again anyone who withdrew.
- **Manual snapshots never expire.** Deleting the database also makes a last one ("hrm-final"): delete each by hand within 7 days, or the sentence above is
  not true. Terraform's own state bucket holds no personal data.
- The server's logs stay on the server, 30 MB at most per container, and hold no conversation.

## What the owner sets up, once

1. An AWS account with MFA, and in AWS Settings a project of its own for the app. No spend limit on it: reaching one stops the project, and
   its data is deleted after 90 days.
2. On the Mac: the AWS CLI and Docker, then `aws login --region eu-north-1`, choosing that project. Terraform itself runs in Docker
   ([infra/tf.sh](../infra/tf.sh)).
3. `infra/terraform.tfvars` (ignored by git): `alert_email = "..."` and `account_id = "..."`, the project's account: Terraform and
   `release.sh` refuse any other.

## Creating it (only after the plan is approved)

```bash
infra/tf.sh bootstrap init && infra/tf.sh bootstrap apply              # the records bucket, once for all
infra/tf.sh init -backend-config="bucket=<state_bucket printed above>"
infra/tf.sh plan -out=hrm.tfplan                                       # read it
infra/tf.sh apply hrm.tfplan
```

4. Confirm the alert email AWS sends.
5. DNS: an `A` record `hr` pointing to `server_address`.
6. Secrets Manager, entry `hrm/app`: paste a JSON object with `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `HRM_SESSION_SECRET` (a new random
   one), `PISTE_CLIENT_ID`, `PISTE_CLIENT_SECRET`, `PISTE_ENV`. No Langfuse keys until the CV check is done.
7. Email: the three `CNAME` records of `infra/tf.sh output email_dns_records`, and the link AWS sends to the HR address (`hr_email`). Only that address
   can receive the app's emails until AWS takes SES out of its sandbox (a request in the SES console, before real users).
8. `deploy/release.sh`, then the [go-live steps](#go-live): the law articles, the first HR account, the timers.
9. An outside monitor (UptimeRobot, free) on `https://hr.cognivexai.eu/api/health`: it answers only if the app and its database do. The alarms
   watch the machine and the disk, not the app.

## Go-live

Once, on a new server, in this order. Steps 2 to 4 run in a shell on the server: `aws ssm start-session --target <server_id>` (`infra/tf.sh output server_id`).

1. **Deploy:** `deploy/release.sh`. The API makes the tables when it starts. A production server never gets the demo staff, so nobody can sign in yet.
2. **The labour code:** `sudo hrm-job python labour_code/sync.py`. The first load adds every article, more than 50, so it ends with "review"
   and switches nothing: read its log, then `sudo hrm-job python labour_code/sync.py approve`. Until then the assistant says the law
   database isn't available, and everything else works.
3. **The first HR person:** `sudo hrm-job python accounts.py first-hr "<name>" <email>`. It works only while nobody exists yet: it makes them
   (H001, HR) and prints a link to set their password, once, for 7 days. The link is a key to the account: open it, and paste it nowhere. A new
   one later: `sudo hrm-job python accounts.py link H001`. HR adds everyone else in the app.
4. **The timers** (law sync 02:30, recruitment 03:30, onboarding 08:00, leave at the start of a year and of a month, Paris time):
   `sudo systemctl enable --now hrm-law-sync.timer hrm-recruitment.timer hrm-onboarding.timer hrm-year-start.timer hrm-month-end.timer`, then
   `systemctl list-timers 'hrm-*'` shows the next runs. To stop them: the same with `disable --now`.
5. **The outside monitor** (item 9 above).
6. **On the Mac:** `python labour_code/schedule.py remove`: the law sync now runs on the server.

## Day to day

- **Deploy:** `aws login --region eu-north-1`, then `deploy/release.sh` on an up-to-date `main`. A version that does not start is replaced by the one before
  (a database migration is not undone).
- **Back to an older version** that still starts but misbehaves: in a shell on the server, `sudo hrm-deploy <first 12 characters of the commit>`. The last 4
  versions are kept. A migration is not undone, and data written since stays.
- **A shell on the server:** `aws ssm start-session --target <server_id>`. There is no SSH.
- **A job by hand:** `sudo hrm-job python recruitment_jobs.py`.
- **A new database password:** raise `db_password_version`, `infra/tf.sh apply`, then on the server `sudo docker restart hrm-api-1`
  (the app reads the address when it starts).
- **Checks without AWS:** `infra/tf.sh fmt -check -recursive`, `infra/tf.sh validate`, `infra/tf.sh test` (they ask for the sign-in, but reach nothing).

## Shutting everything down, and rebuilding

To save credits when the app is not used. **Everything in it is deleted for good**: the database and its backups, the files, the images and the
pasted keys. Only for demo data.

**Down** (about 15 minutes; each command shows what it will do and waits for `yes`):

1. GoDaddy: delete the `A` record `hr`. AWS gives the address to someone else afterwards, and the name must not point at them.
2. `infra/tf.sh apply -var shutdown=true`: changes protections only (the database, files, images and secret may now be deleted). It should say
   "0 to add" and "0 to destroy".
3. `infra/tf.sh destroy -var shutdown=true`. It should end with "40 destroyed". If it stops halfway, run this line again, not line 2 (which
   would put back what is already gone).
4. Check: `infra/tf.sh state list` prints nothing but `data.` lines.

Without line 2, destroy stops at the database and at the files: nothing with data in it is deleted by accident.

**What stays:** Terraform's records bucket (less than a cent a month) and the Docker images on the Mac. The records bucket cannot go: it is not part
of what `destroy` knows (it has its own folder, `bootstrap`), `prevent_destroy` refuses there too, `tf.sh` refuses the command, and AWS refuses to delete a bucket that
is not empty. Nothing to make again in `bootstrap`.

**Up again** (about 30 minutes):

1. `infra/tf.sh plan -out=hrm.tfplan`, read it ("40 to add"), `infra/tf.sh apply hrm.tfplan`.
2. Confirm the alert email and the HR address again; GoDaddy: the `A` record `hr` with the new `server_address`, and the three new email `CNAME` records
   (the old three go).
3. Paste the keys into `hrm/app` again (a new `HRM_SESSION_SECRET` signs everyone out, which is fine).
4. `deploy/release.sh`, then the [go-live steps](#go-live) again (not 6): law articles, first HR account, timers.

At most 5 rebuilds a week: Let's Encrypt limits the HTTPS certificates of one name. A shutdown does not stop the Free plan's end date.
