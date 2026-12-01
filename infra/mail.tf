# Email (mailer.py): the app writes as no-reply@<domain>. The three DKIM records sign each email, so DMARC passes; the domain's own mail (Zoho) is not touched.
# While SES is in its sandbox, it only delivers to addresses verified here: that is the hr address and nothing else.
resource "aws_sesv2_email_identity" "domain" {
  email_identity = var.domain
  dkim_signing_attributes {
    next_signing_key_length = "RSA_2048_BIT"
  }
}

resource "aws_sesv2_email_identity" "hr" {
  email_identity = var.hr_email
}

output "email_dns_records" {
  value       = [for t in aws_sesv2_email_identity.domain.dkim_signing_attributes[0].tokens : "CNAME  ${t}._domainkey.${var.domain}  ->  ${t}.dkim.amazonses.com"]
  description = "Three CNAME records to add to the domain"
}
