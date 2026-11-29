# deploy/start.py: what the API image runs first. Reads the settings that are secret from AWS with the server's role, puts them in this process's
# environment, and becomes the command. They are never on the disk, in the image or in the repository, and never printed.
#   HRM_SECRET_ID       the Secrets Manager entry the owner fills in by hand: a JSON object of settings (ANTHROPIC_API_KEY, ...)
#   HRM_DB_PARAMETER    the Parameter Store entry Terraform writes: the database's address with its password
# Neither set (a run on a developer's machine): the environment is used as it is.
import json
import os
import sys

ALLOWED = {"ANTHROPIC_API_KEY", "OPENAI_API_KEY", "HRM_SESSION_SECRET", "PISTE_CLIENT_ID", "PISTE_CLIENT_SECRET", "PISTE_ENV",
           "LAW_SYNC_GITHUB_TOKEN", "LAW_SYNC_GITHUB_REPO", "LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_HOST"}


def load(env, client):
    """Add the secret settings to `env`. `client(name)` gives an AWS client. Says which names are wrong, never a value."""
    if env.get("HRM_SECRET_ID"):
        try:
            values = json.loads(client("secretsmanager").get_secret_value(SecretId=env["HRM_SECRET_ID"])["SecretString"])
        except ValueError:
            raise SystemExit("The secret is not a JSON object.") from None
        if not isinstance(values, dict) or (wrong := [k for k in values if k not in ALLOWED]):
            raise SystemExit(f"The secret holds settings this app does not take from it: {', '.join(sorted(wrong))}" if isinstance(values, dict)
                             else "The secret is not a JSON object.")
        env.update({k: str(v) for k, v in values.items() if str(v).strip()})
    if env.get("HRM_DB_PARAMETER"):
        env["DATABASE_URL"] = client("ssm").get_parameter(Name=env["HRM_DB_PARAMETER"], WithDecryption=True)["Parameter"]["Value"]
        env["LABOUR_DB_URL"] = env["DATABASE_URL"]


def main():
    if len(sys.argv) < 2:
        raise SystemExit("Usage: start.py <command>")
    if os.environ.get("HRM_SECRET_ID") or os.environ.get("HRM_DB_PARAMETER"):
        import boto3
        load(os.environ, boto3.client)
    os.execvp(sys.argv[1], sys.argv[1:])


if __name__ == "__main__":
    main()
