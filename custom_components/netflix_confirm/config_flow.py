"""Config flow for Netflix Confirm integration."""

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from .const import (
    DOMAIN,
    CONF_EMAIL,
    CONF_APP_PASSWORD,
    CONF_SENDER,
    CONF_KEYWORDS,
    DEFAULT_SENDER,
    DEFAULT_KEYWORDS,
)

class NetflixConfirmConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Netflix Confirm."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        """Handle the initial step."""
        errors = {}
        if user_input is not None:
            return self.async_create_entry(
                title=user_input[CONF_EMAIL], data=user_input
            )

        data_schema = vol.Schema(
            {
                vol.Required(CONF_EMAIL): str,
                vol.Required(CONF_APP_PASSWORD): str,
                vol.Optional(CONF_SENDER, default=DEFAULT_SENDER): str,
                vol.Optional(CONF_KEYWORDS, default=DEFAULT_KEYWORDS): str,
            }
        )

        return self.async_show_form(
            step_id="user", data_schema=data_schema, errors=errors
        )