#!/bin/bash
# deploy/release.sh, on the owner's Mac after `aws login --region eu-north-1`: build main's current commit for the server, send it to AWS, start it there.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "Uncommitted changes: commit or stash them first." >&2; exit 1; }
git fetch -q origin main
[ "$(git rev-parse HEAD)" = "$(git rev-parse origin/main)" ] || { echo "Not on GitHub's main: only merged code is deployed." >&2; exit 1; }
region=eu-north-1; export AWS_REGION=$region; tag=$(git rev-parse --short=12 HEAD)
account=$(aws sts get-caller-identity --query Account --output text)
allowed=$(sed -nE 's/^account_id *= *"([0-9]{12})".*/\1/p' infra/terraform.tfvars)
[ -n "$allowed" ] && [ "$account" = "$allowed" ] || { echo "Signed in to another AWS account than the one in infra/terraform.tfvars: nothing sent." >&2; exit 1; }
registry="$account.dkr.ecr.$region.amazonaws.com"
aws ecr get-login-password --region $region | docker login -u AWS --password-stdin "$registry" > /dev/null
for image in api web; do
  if aws ecr describe-images --region $region --repository-name "hrm-$image" --image-ids imageTag="$tag" > /dev/null 2>&1; then continue; fi
  docker buildx build --platform linux/arm64 --provenance=false --push -t "$registry/hrm-$image:$tag" "$([ $image = web ] && echo web || echo .)"
done
server=$(aws ec2 describe-instances --region $region --filters Name=tag:Name,Values=hrm Name=instance-state-name,Values=running --query 'Reservations[0].Instances[0].InstanceId' --output text)
id=$(aws ssm send-command --region $region --instance-ids "$server" --document-name AWS-RunShellScript --parameters "commands=[\"hrm-deploy $tag\"]" --query Command.CommandId --output text)
aws ssm wait command-executed --region $region --command-id "$id" --instance-id "$server" || true
aws ssm get-command-invocation --region $region --command-id "$id" --instance-id "$server" --query '[Status,StandardOutputContent,StandardErrorContent]' --output text
