"""Binary sensor platform for Energy Hub Poland."""

from __future__ import annotations

import logging
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import EntityCategory
from homeassistant.util import dt as dt_util

from .const import (
    CONF_OPERATION_MODE,
    CONF_SPIKE_THRESHOLD,
    DOMAIN,
    ICONS,
    MODE_DYNAMIC,
)
from .coordinator import EnergyHubDataCoordinator
from .entity import EnergyHubEntity as EnergyHubBaseEntity
from .tariffs import find_optimal_usage_block

_LOGGER = logging.getLogger(__package__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: Any,
) -> None:
    """Set up the binary sensor platform."""
    coordinator: EnergyHubDataCoordinator = hass.data[DOMAIN][entry.entry_id]
    config = {**entry.data, **entry.options}
    mode = config.get(CONF_OPERATION_MODE)
    _LOGGER.debug(
        "Setting up binary sensors for mode: %s (entry_id: %s)", mode, entry.entry_id
    )

    entities = [ApiStatusBinarySensor(coordinator, entry)]

    if mode == MODE_DYNAMIC:
        entities.append(PriceSpikeBinarySensor(coordinator, entry))
        entities.append(NegativePriceBinarySensor(coordinator, entry))
        entities.append(OptimalUsageWindowBinarySensor(coordinator, entry))

    async_add_entities(entities, update_before_add=True)


class OptimalUsageWindowBinarySensor(EnergyHubBaseEntity, BinarySensorEntity):
    """Binary sensor that is ON inside the cheapest 2-hour dynamic-price block."""

    def __init__(
        self, coordinator: EnergyHubDataCoordinator, entry: ConfigEntry
    ) -> None:
        """Initialize the optimal usage window sensor."""
        super().__init__(coordinator, entry)
        self._attr_translation_key = "optimal_usage_window"
        self._attr_unique_id = f"optimal_usage_window_{entry.entry_id}"
        self._attr_icon = "mdi:calendar-check"

    @property
    def is_on(self) -> bool:
        """Return true while the current Poland hour belongs to the cheapest block."""
        if not self.coordinator.data:
            return False
        today = self.coordinator.data.get("today") or {}
        now = dt_util.now().astimezone(ZoneInfo("Europe/Warsaw"))
        candidate_hours = {
            hour: price for hour, price in today.items() if hour >= now.hour
        }
        if not candidate_hours:
            return False
        result = find_optimal_usage_block(candidate_hours, duration_hours=2)
        if result is None:
            return False
        block, _ = result
        return now.hour in block


class ApiStatusBinarySensor(EnergyHubBaseEntity, BinarySensorEntity):
    """Binary sensor for monitoring API connection status."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self, coordinator: EnergyHubDataCoordinator, entry: ConfigEntry
    ) -> None:
        """Initialize the API status binary sensor."""
        super().__init__(coordinator, entry)
        self._attr_translation_key = "api_status"
        self._attr_unique_id = f"api_status_{entry.entry_id}"
        self._attr_icon = ICONS.get("api_status")

    @property
    def is_on(self) -> bool:
        """Return true when the coordinator has healthy data and connectivity."""
        data_status = getattr(self.coordinator, "data_status", "ok")
        return bool(self.coordinator.api_connected) and data_status not in {
            "error",
            "unavailable",
        }


class PriceSpikeBinarySensor(EnergyHubBaseEntity, BinarySensorEntity):
    """Binary sensor that turns ON when current price is significantly above average."""

    def __init__(
        self, coordinator: EnergyHubDataCoordinator, entry: ConfigEntry
    ) -> None:
        """Initialize the price spike binary sensor."""
        super().__init__(coordinator, entry)
        self._attr_translation_key = "price_spike"
        self._attr_unique_id = f"price_spike_{entry.entry_id}"

    @property
    def is_on(self) -> bool:
        """Determine if current price exceeds average by configured threshold."""
        if not self.coordinator.data:
            return False

        today_avg = self.coordinator.data.get("today_avg")

        if today_avg is None:
            today_prices = self.coordinator.data.get("today", {})
            if today_prices:
                today_avg = sum(today_prices.values()) / len(today_prices)
        now = dt_util.now()
        poland_tz = ZoneInfo("Europe/Warsaw")
        poland_now = now.astimezone(poland_tz)

        current_price = self.coordinator.data.get("today", {}).get(poland_now.hour)

        if today_avg is None or current_price is None:
            return False

        config = getattr(self, "_config", {})
        threshold = config.get(CONF_SPIKE_THRESHOLD, 30)

        if today_avg == 0:
            return current_price > 0

        return current_price > today_avg * (1 + threshold / 100)


class NegativePriceBinarySensor(EnergyHubBaseEntity, BinarySensorEntity):
    """Binary sensor that turns ON when the dynamic price is negative."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self, coordinator: EnergyHubDataCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator, entry)
        self._attr_translation_key = "negative_price"
        self._attr_unique_id = f"negative_price_{entry.entry_id}"
        self._attr_icon = ICONS.get("negative_price")

    @property
    def is_on(self) -> bool:
        if not self.coordinator.data:
            return False
        now = dt_util.now()
        poland_tz = ZoneInfo("Europe/Warsaw")
        poland_now = now.astimezone(poland_tz)
        current_price = self.coordinator.data.get("today", {}).get(poland_now.hour)
        return current_price is not None and current_price < 0
