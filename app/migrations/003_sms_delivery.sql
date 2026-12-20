-- "sent" only means Textbelt accepted a text. Keep its message id so we can
-- ask afterwards whether the carrier delivered it.
ALTER TABLE notifications ADD COLUMN provider_id VARCHAR;
ALTER TABLE notifications ADD COLUMN delivery_status VARCHAR;
