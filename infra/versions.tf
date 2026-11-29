terraform {
  required_version = ">= 1.11" # write-only arguments
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.0" }
    random = { source = "hashicorp/random", version = "~> 3.7" }
  }
  backend "s3" { # terraform init -backend-config="bucket=<state_bucket>"
    key          = "hrm/terraform.tfstate"
    region       = "eu-west-3"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = "eu-west-3" # Paris
  default_tags { tags = { app = "hrm" } }
}

# the owner's own values are in terraform.tfvars, which git ignores (the repository is public)
variable "domain" {
  type    = string
  default = "hr.cognivexai.eu"
}

variable "alert_email" {
  type        = string
  description = "Gets the budget and server alerts"
}

variable "monthly_budget_usd" {
  type        = number
  default     = 43 # €40 at 1.0957 (ECB, 27 Nov 2026): AWS budgets are in dollars
  description = "Alerts at 50, 80 and 100%. It warns, it does not stop spending."
}

variable "backup_days" {
  type    = number
  default = 7
}

variable "db_password_version" {
  type        = number
  default     = 1
  description = "Raise by one to set a new database password, then restart the API (docs/aws.md)"
}

data "aws_caller_identity" "me" {}
