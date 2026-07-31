"""Constants for Netflix Confirm integration."""

DOMAIN = "netflix_confirm"

CONF_EMAIL = "email"
CONF_APP_PASSWORD = "app_password"
CONF_SENDER = "sender"
CONF_KEYWORDS = "keywords"

DEFAULT_SENDER = "info@account.netflix.com"
DEFAULT_KEYWORDS = "Netflix,підтвердження,домогосподарство,важливо,verify,confirm"

EVENT_EMAIL_RECEIVED = "netflix_confirm_email_received"
ATTR_SUBJECT = "subject"
ATTR_LINK = "link"
ATTR_SENDER = "sender"
ATTR_TIMESTAMP = "timestamp"