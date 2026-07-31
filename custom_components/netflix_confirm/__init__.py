"""The Netflix Confirm integration."""

import asyncio
import email
import imaplib
import logging
import re
import threading
import time
from datetime import datetime

from bs4 import BeautifulSoup
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    DOMAIN,
    CONF_EMAIL,
    CONF_APP_PASSWORD,
    CONF_SENDER,
    CONF_KEYWORDS,
    EVENT_EMAIL_RECEIVED,
    ATTR_SUBJECT,
    ATTR_LINK,
    ATTR_SENDER,
    ATTR_TIMESTAMP,
    DEFAULT_SENDER,
    DEFAULT_KEYWORDS,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS = ["sensor"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Netflix Confirm from a config entry."""
    hass.data.setdefault(DOMAIN, {})
    config = entry.data

    email_addr = config.get(CONF_EMAIL)
    password = config.get(CONF_APP_PASSWORD)
    sender = config.get(CONF_SENDER, DEFAULT_SENDER)
    keywords_str = config.get(CONF_KEYWORDS, DEFAULT_KEYWORDS)
    keywords = [k.strip() for k in keywords_str.split(",") if k.strip()]

    coordinator = NetflixCoordinator(hass, email_addr, password, sender, keywords)
    hass.data[DOMAIN][entry.entry_id] = coordinator

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    coordinator.start()

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    coordinator = hass.data[DOMAIN].pop(entry.entry_id, None)
    if coordinator:
        coordinator.stop()

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    return unload_ok


class NetflixCoordinator:
    """Coordinates IMAP IDLE listening and event firing."""

    def __init__(self, hass, email_addr, password, sender, keywords):
        self.hass = hass
        self.email_addr = email_addr
        self.password = password
        self.sender = sender
        self.keywords = keywords
        self._running = False
        self._thread = None
        self.last_email = None
        self.last_email_time = None
        self.status = "idle"

    def start(self):
        """Start the IMAP listener thread."""
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        """Stop the IMAP listener thread."""
        self._running = False
        if self._thread:
            self._thread.join(timeout=10)

    def _run(self):
        """Main loop with reconnect logic."""
        while self._running:
            try:
                self.status = "connecting"
                self._connect_and_listen()
            except Exception as e:
                _LOGGER.error(f"IMAP error: {e}")
                self.status = f"error: {str(e)[:50]}"
                time.sleep(30)

    def _connect_and_listen(self):
        """Connect to Gmail IMAP and listen for new emails."""
        mail = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30)
        mail.login(self.email_addr, self.password)
        mail.select("inbox")
        self.status = "connected"
        _LOGGER.info("IMAP connected successfully")

        # Process any existing unseen emails on startup
        self._process_unseen(mail)

        # Main IDLE/polling loop
        idle_counter = 0
        while self._running:
            try:
                # Simple polling approach (more compatible across platforms)
                # For true IDLE we would need raw socket handling, which is fragile in threads
                time.sleep(30)
                idle_counter += 1
                self._process_unseen(mail)

                # Periodic NOOP to keep connection alive (every ~15 min)
                if idle_counter >= 30:
                    mail.noop()
                    idle_counter = 0
            except Exception as e:
                _LOGGER.warning(f"Listen error: {e}")
                break

        try:
            mail.close()
            mail.logout()
        except Exception:
            pass

    def _process_unseen(self, mail):
        """Fetch and process unseen emails from the monitored sender."""
        try:
            status, data = mail.search(None, f'FROM "{self.sender}" UNSEEN')
            if status != "OK":
                return

            msg_ids = data[0].split()
            if not msg_ids:
                return

            _LOGGER.info(f"Found {len(msg_ids)} new email(s)")

            for msg_id in msg_ids:
                status, msg_data = mail.fetch(msg_id, "(RFC822)")
                if status != "OK":
                    continue

                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)
                subject = msg["Subject"] or "(no subject)"

                # Filter by keywords
                if self.keywords:
                    if not any(kw.lower() in subject.lower() for kw in self.keywords):
                        mail.store(msg_id, '+FLAGS', '\\Seen')
                        continue

                body = self._get_body(msg)
                link = self._find_link(body)

                self.last_email = subject
                self.last_email_time = datetime.now().isoformat()
                self.status = "email_received"

                # Fire Home Assistant event
                event_data = {
                    ATTR_SUBJECT: subject,
                    ATTR_LINK: link,
                    ATTR_SENDER: self.sender,
                    ATTR_TIMESTAMP: self.last_email_time,
                }

                self.hass.add_job(
                    self.hass.bus.async_fire, EVENT_EMAIL_RECEIVED, event_data
                )
                # The URL contains a one-time token and must not be written to logs.
                _LOGGER.info("Event fired for email: %s", subject)

                # Mark as seen
                mail.store(msg_id, '+FLAGS', '\\Seen')
        except Exception as e:
            _LOGGER.error(f"Error processing emails: {e}")

    def _get_body(self, msg):
        """Extract HTML or text body from email message."""
        if msg.is_multipart():
            # Prefer HTML
            for part in msg.walk():
                ct = part.get_content_type()
                if ct == "text/html":
                    payload = part.get_payload(decode=True)
                    if payload:
                        return payload.decode(
                            part.get_content_charset() or "utf-8", errors="replace"
                        )
            # Fallback to plain text
            for part in msg.walk():
                ct = part.get_content_type()
                if ct == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        return payload.decode(
                            part.get_content_charset() or "utf-8", errors="replace"
                        )
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                return payload.decode(
                    msg.get_content_charset() or "utf-8", errors="replace"
                )
        return ""

    def _find_link(self, html_body):
        """Find confirmation link in email HTML body."""
        patterns = [
            r"https?://www\.netflix\.com/account/update-primary-location[^\s<>\"']*",
            r"https?://www\.netflix\.com/ManageAccountAccess\?[^\"\\s]+",
            r"https?://www\.netflix\.com/[^\"\\s]*confirm[^\"\\s]*",
            r"https?://www\.netflix\.com/[^\"\\s]*verify[^\"\\s]*",
            r"https?://[^\"\\s]*netflix\.com/[^\"\\s]*",
        ]
        for pattern in patterns:
            match = re.search(pattern, html_body, re.IGNORECASE)
            if match:
                return match.group(0).replace("&amp;", "&")

        # BeautifulSoup fallback
        try:
            soup = BeautifulSoup(html_body, "html.parser")
            for a_tag in soup.find_all("a", href=True):
                href = a_tag["href"]
                if "netflix.com" in href.lower():
                    return href
        except Exception:
            pass
        return None
