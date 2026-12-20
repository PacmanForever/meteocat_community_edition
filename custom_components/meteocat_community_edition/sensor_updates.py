"""Update and timestamp sensors for Meteocat."""

from __future__ import annotations

from datetime import datetime
import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
)
from homeassistant.helpers.entity import EntityCategory
from homeassistant.config_entries import ConfigEntry
from homeassistant.util import dt as dt_util
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTRIBUTION,
    DOMAIN,
    MANUFACTURER,
    MODE_EXTERNAL,
)
from .coordinator import MeteocatCoordinator

_LOGGER = logging.getLogger(__name__)

class MeteocatLastUpdateSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Sensor showing last update timestamp."""

    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
        station_code: str | None = None,
    ) -> None:
        """Initialize the last update sensor."""
        super().__init__(coordinator)

        self._entity_name = entity_name
        self._device_name = device_name
        self._mode = mode
        self._station_code = station_code

        self._attr_unique_id = f"{entry.entry_id}_last_update"
        self._attr_has_entity_name = True
        self._attr_translation_key = (
            "last_update" if mode == MODE_EXTERNAL else "last_forecast_update"
        )

        # Set explicit entity_id based on mode
        if mode == MODE_EXTERNAL and station_code:
            base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
            code_lower = station_code.lower()
            self.entity_id = f"sensor.{base_name}_{code_lower}_last_measurements_update"
        else:
            base_name = entity_name.lower().replace(" ", "_")
            self.entity_id = f"sensor.{base_name}_last_measurements_update"

        # Each entry is a separate device under a shared hub
        hub_id = f"{DOMAIN}_hub_external" if mode == MODE_EXTERNAL else f"{DOMAIN}_hub_local"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 Meteocat" if mode == MODE_EXTERNAL else "Predicci\u00f3 Municipi",

        }

        self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        """Return the last update timestamp."""
        if self._mode == MODE_EXTERNAL:
            return self.coordinator.last_measurements_update
        return self.coordinator.last_forecast_update

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:update"


class MeteocatNextForecastUpdateSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Sensor showing next scheduled forecast update timestamp for Meteocat stations."""

    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        station_code: str,
    ) -> None:
        """Initialize the next forecast update sensor."""
        super().__init__(coordinator)

        self._entity_name = entity_name
        self._device_name = device_name
        self._station_code = station_code

        self._attr_unique_id = f"{entry.entry_id}_next_forecast_update"
        self._attr_has_entity_name = True
        self._attr_translation_key = "next_forecast_update"

        base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
        code_lower = station_code.lower()
        self.entity_id = f"sensor.{base_name}_{code_lower}_next_forecast_update"

        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 Meteocat",
        }

        self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        """Return the next forecast update time."""
        return getattr(self.coordinator, "next_forecast_update", None)

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:calendar-clock"


class MeteocatLastForecastUpdateSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Sensor showing last forecast update timestamp for Meteocat stations."""

    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        station_code: str,
    ) -> None:
        """Initialize the last forecast update sensor."""
        super().__init__(coordinator)

        self._entity_name = entity_name
        self._device_name = device_name
        self._station_code = station_code

        self._attr_unique_id = f"{entry.entry_id}_last_forecast_update"
        self._attr_has_entity_name = True
        self._attr_translation_key = "last_forecast_update"

        base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
        code_lower = station_code.lower()
        self.entity_id = f"sensor.{base_name}_{code_lower}_last_forecast_update"

        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 Meteocat",
        }

        self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        """Return the last forecast update time."""
        return getattr(self.coordinator, "last_forecast_update", None)

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:calendar-check"


class MeteocatLastAlertsUpdateSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Sensor showing the last successful SMP alerts update timestamp."""

    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
        station_code: str | None = None,
    ) -> None:
        """Initialize the last alerts update sensor."""
        super().__init__(coordinator)

        self._attr_unique_id = f"{entry.entry_id}_last_alerts_update"
        self._attr_has_entity_name = True
        self._attr_translation_key = "last_alerts_update"

        if mode == MODE_EXTERNAL and station_code:
            base_name = entity_name.replace(
                f" {station_code}", ""
            ).lower().replace(" ", "_")
            self.entity_id = (
                f"sensor.{base_name}_{station_code.lower()}_last_alerts_update"
            )
        else:
            base_name = entity_name.lower().replace(" ", "_")
            self.entity_id = f"sensor.{base_name}_last_alerts_update"

        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estació Meteocat" if mode == MODE_EXTERNAL else "Predicció Municipi",
        }
        self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> datetime | None:
        """Return the last successful SMP alerts update time."""
        return self.coordinator.last_alert_update

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:alert-circle"


class MeteocatLastQuotesUpdateSensor(
    CoordinatorEntity[MeteocatCoordinator], SensorEntity
):
    """Sensor showing the last successful API quota query timestamp."""

    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
        station_code: str | None = None,
    ) -> None:
        """Initialize the last quotes update sensor."""
        super().__init__(coordinator)

        self._attr_unique_id = f"{entry.entry_id}_last_quotes_update"
        self._attr_has_entity_name = True
        self._attr_translation_key = "last_quotes_update"

        if mode == MODE_EXTERNAL and station_code:
            base_name = entity_name.replace(
                f" {station_code}", ""
            ).lower().replace(" ", "_")
            self.entity_id = (
                f"sensor.{base_name}_{station_code.lower()}_last_quotes_update"
            )
        else:
            base_name = entity_name.lower().replace(" ", "_")
            self.entity_id = f"sensor.{base_name}_last_quotes_update"

        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estació Meteocat" if mode == MODE_EXTERNAL else "Predicció Municipi",
        }
        self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self) -> datetime | None:
        """Return the last successful quota query timestamp."""
        updated_at = self.coordinator.data.get("quotes_updated_at")
        if not isinstance(updated_at, str):
            return None
        return dt_util.parse_datetime(updated_at)

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:clock-check"


class MeteocatNextUpdateSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Sensor showing next scheduled update timestamp.

    This diagnostic sensor displays when the next automatic data update will occur.

    Data source: coordinator.next_scheduled_update
    - Updated automatically when coordinator schedules the next update
    - Reflects actual scheduled time (not calculated from last update)
    - Shows exact time configured in update_time_1 or update_time_2

    Device class: timestamp
    Entity category: diagnostic

    Last updated: 2025-11-27
    """

    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
        station_code: str | None = None,
    ) -> None:
        """Initialize the next update sensor."""
        super().__init__(coordinator)

        self._entity_name = entity_name
        self._device_name = device_name
        self._mode = mode
        self._station_code = station_code

        self._attr_unique_id = f"{entry.entry_id}_next_update"
        self._attr_has_entity_name = True
        self._attr_translation_key = (
            "next_update" if mode == MODE_EXTERNAL else "next_forecast_update"
        )

        # Set explicit entity_id based on mode
        if mode == MODE_EXTERNAL and station_code:
            base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
            code_lower = station_code.lower()
            self.entity_id = f"sensor.{base_name}_{code_lower}_next_measurements_update"
        else:
            base_name = entity_name.lower().replace(" ", "_")
            self.entity_id = f"sensor.{base_name}_next_measurements_update"

        # Each entry is a separate device under a shared hub
        hub_id = f"{DOMAIN}_hub_external" if mode == MODE_EXTERNAL else f"{DOMAIN}_hub_local"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 Meteocat" if mode == MODE_EXTERNAL else "Predicci\u00f3 Municipi",

        }

        self._attr_entity_category = EntityCategory.DIAGNOSTIC

    @property
    def native_value(self):
        """Return the next update time."""
        return self.coordinator.next_scheduled_update

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:clock-outline"


class MeteocatUpdateTimeSensor(SensorEntity):
    """Sensor showing configured update time."""

    _attr_attribution = ATTRIBUTION
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
        time_number: int,  # 1 or 2
        station_code: str | None = None,
    ) -> None:
        """Initialize the update time sensor."""
        self._attr_available = True
        # Do not inherit from CoordinatorEntity to keep it always available

        self._coordinator = coordinator  # Keep reference for helper property
        self._entity_name = entity_name
        self._device_name = device_name
        self._mode = mode
        self._station_code = station_code
        self._time_number = time_number

        self._attr_unique_id = f"{entry.entry_id}_update_time_{time_number}"
        self._attr_has_entity_name = True
        self._attr_translation_key = "update_time"
        self._attr_translation_placeholders = {"number": str(time_number)}

        # Set explicit entity_id based on mode
        if mode == MODE_EXTERNAL and station_code:
            base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
            code_lower = station_code.lower()
            self.entity_id = f"sensor.{base_name}_{code_lower}_update_time_{time_number}"
        else:
            base_name = entity_name.lower().replace(" ", "_")
            self.entity_id = f"sensor.{base_name}_update_time_{time_number}"

        # Each entry is a separate device under a shared hub
        hub_id = f"{DOMAIN}_hub_external" if mode == MODE_EXTERNAL else f"{DOMAIN}_hub_local"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 Meteocat" if mode == MODE_EXTERNAL else "Predicci\u00f3 Municipi",
        }

        self._attr_entity_registry_enabled_default = True
        self._attr_available = True
        self._attr_should_poll = False

    @property
    def native_value(self):
        """Return the configured update time."""
        if self._time_number == 1:
            return self._coordinator.update_time_1
        elif self._time_number == 2:
            return self._coordinator.update_time_2
        return self._coordinator.update_time_3

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:clock-time-four-outline"
