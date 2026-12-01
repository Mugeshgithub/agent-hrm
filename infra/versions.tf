terraform {
  required_version = ">= 1.11" # write-only arguments
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.7" }
  }
  backend "s3" { # terraform init -backend-config="bucket=<state_bucket>"
    key          = "hrm/terraform.tfstate"
    region       = "eu-north-1"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region              = "eu-north-1"     # Stockholm, the one region of this AWS account
  allowed_account_ids = [var.account_id] # any other account is refused before anything is read or changed
  default_tags { tags = { app = "hrm" } }
}

# the owner's own values are in terraform.tfvars, which git ignores (the repository is public)
variable "domain" {
  type    = string
  default = "hr.cognivexai.eu"
}

variable "account_id" {
  type        = string
  description = "The only AWS account this may touch (the HRM project)"
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "Twelve digits."
  }
}

variable "alert_email" {
  type        = string
  description = "Gets the budget and server alerts"
}

variable "hr_email" {
  type        = string
  default     = "hr@cognivexai.eu"
  description = "Replies and bounces of the app's emails, and the first address it may write to (deploy/compose.yml has it too)"
}

variable "monthly_budget_usd" {
  type        = number
  default     = 43 # €40 at 1.0957 (ECB, 27 Nov 2026): AWS budgets are in dollars
  description = "Alerts at 50, 80 and 100%. It warns, it does not stop spending."
}

variable "backup_days" {
  type        = number
  default     = 1 # the AWS Free plan's limit: demo data only. 7 before any real person's data (docs/aws.md)
  description = "Days the database's automatic backups are kept"
  validation {
    condition     = var.backup_days >= 1 && var.backup_days <= 7
    error_message = "1 to 7: deleted data leaves backups within 7 days."
  }
}

variable "shutdown" {
  type        = bool
  default     = false
  description = "true only while shutting everything down (docs/aws.md): the data may then be deleted, with no last copy"
}

variable "db_password_version" {
  type        = number
  default     = 1
  description = "Raise by one to set a new database password, then restart the API (docs/aws.md)"
}

data "aws_caller_identity" "me" {}
