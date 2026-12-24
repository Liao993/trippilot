# Blanks what must not reach the public log: addresses, IDs and emails.
s#https?://[^[:space:]"']+#<url>#g
s#[[:alnum:]._-]+\.databricks\.com#<host>#g
s#[[:alnum:]._+-]+@[[:alnum:].-]+#<email>#g
s#[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}#<id>#g
s#[0-9a-f]{16,}#<id>#g
s#[0-9]{9,}#<id>#g
