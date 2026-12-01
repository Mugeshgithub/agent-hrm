-- 0004: emails sent by the app itself (mailer.py). Only new columns: what is there is not changed, so the version before this one still runs.
-- sending_since: the seconds at which HR pressed Send, until the email service has answered (kept when its answer is not known).
-- send_error: the last refusal's kind, or 'unknown'. Never an address or a text. sent_how: 'app' or 'hand'. provider_id: the email service's number.
ALTER TABLE outbox ADD COLUMN sending_since DOUBLE PRECISION, ADD COLUMN send_error TEXT COLLATE "C", ADD COLUMN sent_how TEXT COLLATE "C", ADD COLUMN provider_id TEXT COLLATE "C";
ALTER TABLE candidate_outbox ADD COLUMN sending_since DOUBLE PRECISION, ADD COLUMN send_error TEXT COLLATE "C", ADD COLUMN sent_how TEXT COLLATE "C", ADD COLUMN provider_id TEXT COLLATE "C";
