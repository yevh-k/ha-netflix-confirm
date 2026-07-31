"""Sensor platform for Netflix Confirm integration."""

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([NetflixConfirmSensor(coordinator)])


class NetflixConfirmSensor(SensorEntity):
    """Sensor showing the status of the Netflix Confirm integration."""

    def __init__(self, coordinator):
        self.coordinator = coordinator
        self._attr_name = "Netflix Confirm"
        self._attr_unique_id = f"netflix_confirm_{coordinator.email_addr}"
        self._attr_icon = "mdi:email-check"

    @property
    def state(self):
        """Return the state of the sensor."""
        return self.coordinator.status

    @property
    def extra_state_attributes(self):
        """Return extra state attributes."""
        return {
            "last_email": self.coordinator.last_email,
            "last_email_time": self.coordinator.last_email_time,
            "monitored_sender": self.coordinator.sender,
        }
