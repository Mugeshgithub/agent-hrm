# One Postgres for everything (app, chat, law articles with pgvector): one copy, encrypted, automatic backups.
resource "aws_db_subnet_group" "hrm" {
  name       = "hrm"
  subnet_ids = aws_subnet.db[*].id
}

resource "aws_db_parameter_group" "hrm" {
  name   = "hrm-pg17"
  family = "postgres17"
  parameter {
    name         = "rds.force_ssl"
    value        = "1"
    apply_method = "pending-reboot" # what AWS keeps for it: without this line every plan shows a change
  }
}

ephemeral "random_password" "db" { # made while applying, never in the state, never printed
  length  = 40
  special = false
}

resource "aws_db_instance" "hrm" {
  identifier                          = "hrm"
  engine                              = "postgres"
  engine_version                      = "17"
  instance_class                      = "db.t4g.micro"
  allocated_storage                   = 20
  storage_type                        = "gp3"
  storage_encrypted                   = true
  db_name                             = "hrm"
  username                            = "hrm"
  password_wo                         = ephemeral.random_password.db.result
  password_wo_version                 = var.db_password_version
  db_subnet_group_name                = aws_db_subnet_group.hrm.name
  vpc_security_group_ids              = [aws_security_group.db.id]
  parameter_group_name                = aws_db_parameter_group.hrm.name
  publicly_accessible                 = false
  multi_az                            = false
  backup_retention_period             = var.backup_days
  backup_window                       = "00:30-01:00"         # UTC: before the law sync
  maintenance_window                  = "sun:03:00-sun:03:30" # UTC
  auto_minor_version_upgrade          = true
  deletion_protection                 = !var.shutdown
  skip_final_snapshot                 = var.shutdown
  final_snapshot_identifier           = "hrm-final"
  delete_automated_backups            = true
  performance_insights_enabled        = false
  iam_database_authentication_enabled = false
}

resource "aws_ssm_parameter" "db_url" { # free, encrypted; read by the server's role only
  name             = "/hrm/database-url"
  type             = "SecureString"
  value_wo         = "postgresql://hrm:${ephemeral.random_password.db.result}@${aws_db_instance.hrm.address}:5432/hrm?sslmode=verify-full&sslrootcert=/etc/ssl/rds.pem"
  value_wo_version = var.db_password_version
}
