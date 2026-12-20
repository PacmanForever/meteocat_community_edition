"""Binary sensors for update health and calculated weather conditions.

Calculated conditions are created only when the configured station or local
sensors provide the required inputs. Local-source changes update their states
immediately; XEMA-based conditions update with coordinator measurements.
"""
from __future__ import annotations

import logging
import math
import unicodedata
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import slugify

from .const import (
    ATTRIBUTION,
    CONF_MODE,
    CONF_MUNICIPALITY_CODE,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    CONF_MUNICIPALITY_NAME,
    CONF_SENSOR_HUMIDITY,
    CONF_SENSOR_RAIN_INTENSITY,
    CONF_SENSOR_TEMPERATURE,
    CONF_SENSOR_DEW_POINT,
    CONF_SENSOR_WIND_SPEED,
    DEFAULT_MUGGY_DEW_POINT_THRESHOLD,
    DOMAIN,
    MANUFACTURER,
    MODE_EXTERNAL,
    MODE_LOCAL,
)
from .coordinator import MeteocatConfigEntry, MeteocatCoordinator
from .hub import station_entries_for_platform
from .utils import calculate_dew_point

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0

_LOCAL_CONDITION_SOURCES = {
    "freezing": ("temperature",),
    "raining": ("rain",),
    "windy": ("wind",),
    "muggy": ("temperature", "humidity"),
}
_LOCAL_SOURCE_CONFIG_KEYS = {
    "temperature": CONF_SENSOR_TEMPERATURE,
    "humidity": CONF_SENSOR_HUMIDITY,
    "dew_point": CONF_SENSOR_DEW_POINT,
    "rain": CONF_SENSOR_RAIN_INTENSITY,
    "wind": CONF_SENSOR_WIND_SPEED,
}
_EXTERNAL_CONDITION_CODES = {
    "freezing": {"temperature": 32},
    "windy": {"wind": 30},
    "muggy": {"temperature": 32, "humidity": 33},
}
_CONDITION_ICONS = {
    "freezing": "mdi:snowflake-thermometer",
    "raining": "mdi:weather-rainy",
    "windy": "mdi:weather-windy",
    "muggy": "mdi:water-percent",
}
_SMP_METEORS = {
    "rain_accumulation": "acumulacio de pluja",
    "rain_intensity": "intensitat de pluja",
    "wind": "vent",
    "heat": "calor",
    "cold": "fred",
    "sea_state": "estat de la mar",
    "snow": "neu",
    "night_heat": "calor nocturna",
    "violent_weather": "temps violent",
}
_SMP_METEOR_ENTITY_ID_SLUGS = {
    "rain_accumulation": "rain_accumulation",
    "rain_intensity": "rain_intensity",
    "wind": "wind",
    "heat": "heat",
    "cold": "cold",
    "sea_state": "sea_state",
    "snow": "snow",
    "night_heat": "night_heat",
    "violent_weather": "violent_weather",
}


def _smp_alert_entity_id(entity_name: str, meteor_key: str | None) -> str:
    """Return a stable entity ID based on the configured station and meteor."""
    meteor_slug = (
        "all" if meteor_key is None else _SMP_METEOR_ENTITY_ID_SLUGS[meteor_key]
    )
    return f"binary_sensor.{slugify(entity_name)}_alert_{meteor_slug}"


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MeteocatConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up binary sensors for each station service."""
    for station_entry, subentry_id in station_entries_for_platform(entry):
        def add_station_entities(
            station_entities: list[BinarySensorEntity],
            update_before_add: bool = False,
        ) -> None:
            if subentry_id is None:
                if update_before_add:
                    async_add_entities(station_entities, True)
                else:
                    async_add_entities(station_entities)
            else:
                if update_before_add:
                    async_add_entities(
                        station_entities,
                        True,
                        config_subentry_id=subentry_id,
                    )
                else:
                    async_add_entities(
                        station_entities, config_subentry_id=subentry_id
                    )

        await _async_setup_station(hass, station_entry, add_station_entities)


async def _async_setup_station(
    hass: HomeAssistant,
    entry: MeteocatConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Meteocat binary sensor entities."""
    coordinator: MeteocatCoordinator = entry.runtime_data
    
    # Get entity name based on mode
    mode = entry.data.get(CONF_MODE, MODE_EXTERNAL)
    station_code = entry.data.get(CONF_STATION_CODE, "")
    
    if mode == MODE_EXTERNAL:
        station_name = entry.data.get(CONF_STATION_NAME, f"Station {station_code}")
        entity_name = station_name
        entity_name_with_code = f"{station_name} {station_code}"
    else:
        municipality_code = entry.data.get(CONF_MUNICIPALITY_CODE, "")
        entity_name = entry.data.get(
            CONF_MUNICIPALITY_NAME, f"Municipality {municipality_code}"
        )
        entity_name_with_code = entity_name

    update_status_sensor = MeteocatUpdateStatusBinarySensor(
        coordinator,
        entry,
        entity_name,
        entity_name_with_code,
        mode,
        station_code if mode == MODE_EXTERNAL else None,
    )
    registry = er.async_get(hass)
    current_entity_id = registry.async_get_entity_id(
        "binary_sensor", DOMAIN, update_status_sensor.unique_id
    )
    if current_entity_id and current_entity_id != update_status_sensor.entity_id:
        if registry.async_get(update_status_sensor.entity_id) is None:
            registry.async_update_entity(
                current_entity_id,
                new_entity_id=update_status_sensor.entity_id,
            )
        else:
            _LOGGER.warning(
                "Could not rename update status entity %s to %s because the "
                "target entity ID is already registered",
                current_entity_id,
                update_status_sensor.entity_id,
            )

    entities: list[BinarySensorEntity] = [
        update_status_sensor,
        MeteocatSmpAlertsEnabledBinarySensor(coordinator, entry, entity_name),
        MeteocatForecastConfigurationBinarySensor(
            coordinator, entry, entity_name_with_code, "daily"
        ),
        MeteocatForecastConfigurationBinarySensor(
            coordinator, entry, entity_name_with_code, "hourly"
        ),
        MeteocatSmpAlertBinarySensor(coordinator, entry, entity_name, None),
    ]
    entities.extend(
        MeteocatSmpAlertBinarySensor(coordinator, entry, entity_name, meteor_key)
        for meteor_key in _SMP_METEORS
    )

    if mode == MODE_EXTERNAL:
        for condition in _EXTERNAL_CONDITION_CODES:
            entities.append(
                MeteocatCalculatedConditionBinarySensor(
                    coordinator,
                    entry,
                    entity_name,
                    entity_name_with_code,
                    mode,
                    condition,
                )
            )
    else:
        configured_sources = {
            source: _get_configured_entity_id(entry, config_key)
            for source, config_key in _LOCAL_SOURCE_CONFIG_KEYS.items()
        }
        for condition, required_sources in _LOCAL_CONDITION_SOURCES.items():
            has_required_sources = all(
                configured_sources[source] for source in required_sources
            )
            has_configured_dew_point = bool(configured_sources["dew_point"])
            if condition == "muggy":
                has_required_sources = (
                    has_configured_dew_point or has_required_sources
                )
            if has_required_sources:
                entities.append(
                    MeteocatCalculatedConditionBinarySensor(
                        coordinator,
                        entry,
                        entity_name,
                        entity_name_with_code,
                        mode,
                        condition,
                        configured_sources,
                    )
                )

    async_add_entities(entities)


class MeteocatSmpAlertBinarySensor(
    CoordinatorEntity[MeteocatCoordinator], BinarySensorEntity
):
    """Binary sensor for active SMP warnings affecting the configured comarca."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        meteor_key: str | None,
    ) -> None:
        """Initialize the SMP alert sensor."""
        super().__init__(coordinator)
        self._meteor_key = meteor_key
        self._attr_unique_id = (
            f"{entry.entry_id}_smp_alert_{meteor_key or 'any'}"
        )
        self._attr_translation_key = (
            f"smp_alert_{meteor_key}" if meteor_key else "smp_alert"
        )
        self.entity_id = _smp_alert_entity_id(entity_name, meteor_key)
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": entity_name,
            "manufacturer": MANUFACTURER,
            "model": (
                "Estació Meteocat"
                if entry.data.get(CONF_MODE, MODE_EXTERNAL) == MODE_EXTERNAL
                else "Predicció Municipi"
            ),
        }

    @property
    def available(self) -> bool:
        """Return whether an alert query has produced usable data."""
        data = self.coordinator.data
        return (
            isinstance(data, dict) and isinstance(data.get("smp_alerts"), list)
        )

    def _get_alerts(self) -> list[dict[str, Any]]:
        """Return all warnings or those matching this sensor's meteor."""
        data = self.coordinator.data
        alerts = data.get("smp_alerts", []) if isinstance(data, dict) else []
        if not isinstance(alerts, list):
            return []
        if self._meteor_key is None:
            return alerts

        expected_meteor = _SMP_METEORS[self._meteor_key]
        matching_alerts = []
        for alert in alerts:
            meteor = alert.get("meteor", "")
            normalized = "".join(
                character
                for character in unicodedata.normalize("NFD", str(meteor).casefold())
                if unicodedata.category(character) != "Mn"
            )
            if normalized == expected_meteor:
                matching_alerts.append(alert)
        return matching_alerts

    @property
    def is_on(self) -> bool:
        """Return whether there are active warnings for this sensor."""
        return bool(self._get_alerts())

    @property
    def icon(self) -> str:
        """Return an alert icon when active and a check icon otherwise."""
        return "mdi:alert" if self.is_on else "mdi:check-circle"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose current warning details and the last query status."""
        data = self.coordinator.data
        if not isinstance(data, dict):
            return {}
        alerts = self._get_alerts()
        return {
            "avisos": alerts,
            "total_avisos": len(alerts),
            "ultima_actualitzacio": data.get("smp_alerts_updated_at"),
            "error_actualitzacio": data.get("smp_alerts_error"),
            "comarca": self.coordinator.comarca_code,
            "avisos_habilitats": self.coordinator.enable_smp_alerts,
        }


class MeteocatSmpAlertsEnabledBinarySensor(BinarySensorEntity):
    """Binary sensor showing whether SMP hazard alerts are enabled."""

    _attr_attribution = ATTRIBUTION
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_translation_key = "smp_alerts_config"

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
    ) -> None:
        """Initialize the SMP alerts configuration binary sensor."""
        self._coordinator = coordinator
        self._attr_unique_id = f"{entry.entry_id}_smp_alerts_enabled"
        self.entity_id = (
            f"binary_sensor.{slugify(entity_name)}_hazard_alerts_enabled"
        )
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": entity_name,
            "manufacturer": MANUFACTURER,
            "model": (
                "Estació Meteocat"
                if entry.data.get(CONF_MODE, MODE_EXTERNAL) == MODE_EXTERNAL
                else "Predicció Municipi"
            ),
        }

    @property
    def is_on(self) -> bool:
        """Return whether SMP hazard alerts are enabled."""
        return bool(self._coordinator.enable_smp_alerts)

    @property
    def icon(self) -> str:
        """Return an icon reflecting the alert configuration."""
        return "mdi:alert-circle" if self.is_on else "mdi:check-circle"


class MeteocatForecastConfigurationBinarySensor(BinarySensorEntity):
    """Binary sensor showing whether a forecast type is enabled."""

    _attr_attribution = ATTRIBUTION
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        device_name: str,
        forecast_type: str,
    ) -> None:
        """Initialize the forecast configuration binary sensor."""
        self._coordinator = coordinator
        self._forecast_type = forecast_type
        self._attr_unique_id = f"{entry.entry_id}_forecast_{forecast_type}_enabled"
        self._attr_translation_key = f"forecast_{forecast_type}_config"
        self.entity_id = (
            f"binary_sensor.{slugify(device_name)}_forecast_{forecast_type}_enabled"
        )
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "model": (
                "Estació Meteocat"
                if entry.data.get(CONF_MODE, MODE_EXTERNAL) == MODE_EXTERNAL
                else "Predicció Municipi"
            ),
        }

    @property
    def is_on(self) -> bool:
        """Return whether this forecast type is enabled."""
        return bool(
            getattr(self._coordinator, f"enable_forecast_{self._forecast_type}")
        )

    @property
    def icon(self) -> str:
        """Return an icon reflecting the forecast configuration."""
        return "mdi:calendar-check" if self.is_on else "mdi:calendar-remove"


def _get_configured_entity_id(entry: ConfigEntry, key: str) -> str | None:
    """Return the first configured source entity ID."""
    entity_id = entry.data.get(key)
    if isinstance(entity_id, list):
        entity_id = entity_id[0] if entity_id else None
    return entity_id if isinstance(entity_id, str) and entity_id else None


class MeteocatCalculatedConditionBinarySensor(
    CoordinatorEntity[MeteocatCoordinator], BinarySensorEntity
):
    """Binary sensor for a calculated local or XEMA weather condition."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
        condition: str,
        configured_sources: dict[str, str | None] | None = None,
    ) -> None:
        """Initialize a calculated condition sensor."""
        super().__init__(coordinator)

        self._mode = mode
        self._condition = condition
        self._configured_sources = configured_sources or {}
        self._attr_unique_id = f"{entry.entry_id}_{condition}"
        self._attr_translation_key = condition
        self._attr_icon = _CONDITION_ICONS[condition]

        if mode == MODE_EXTERNAL:
            base_name = entity_name.replace(
                f" {entry.data.get(CONF_STATION_CODE, '')}", ""
            ).lower().replace(" ", "_")
            code = entry.data.get(CONF_STATION_CODE, "").lower().replace(" ", "_")
            self.entity_id = f"binary_sensor.{base_name}_{code}_{condition}"
            model = "Estació Meteocat"
        else:
            self.entity_id = (
                f"binary_sensor.{entity_name.lower().replace(' ', '_')}_{condition}"
            )
            model = "Estació Local"

        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": model,
        }

    async def async_added_to_hass(self) -> None:
        """Subscribe to configured local sensor changes."""
        await super().async_added_to_hass()
        if self._mode == MODE_LOCAL:
            source_entity_ids = [
                entity_id
                for entity_id in self._configured_sources.values()
                if entity_id is not None
            ]
            if source_entity_ids:
                self.async_on_remove(
                    async_track_state_change_event(
                        self.hass, source_entity_ids, self._handle_local_update
                    )
                )

    @callback
    def _handle_local_update(self, event: Event) -> None:
        """Refresh the calculated state after a local source changes."""
        self.async_write_ha_state()

    def _get_value(self, source: str) -> float | None:
        """Read a numeric value from the configured source."""
        if self._mode == MODE_LOCAL:
            entity_id = self._configured_sources.get(source)
            if entity_id is None:
                return None
            state = self.hass.states.get(entity_id)
            if state is None or state.state in ("unknown", "unavailable"):
                return None
            raw_value = state.state
        else:
            code = _EXTERNAL_CONDITION_CODES.get(self._condition, {}).get(source)
            if code is None:
                return None
            data = self.coordinator.data
            measurements = data.get("measurements", []) if isinstance(data, dict) else []
            if not isinstance(measurements, list) or not measurements:
                return None
            station = measurements[0]
            if not isinstance(station, dict):
                return None
            variables = station.get("variables", [])
            if not isinstance(variables, list):
                return None
            raw_value = None
            for variable in variables:
                if (
                    isinstance(variable, dict)
                    and str(variable.get("codi")) == str(code)
                ):
                    lectures = variable.get("lectures", [])
                    if isinstance(lectures, list) and lectures:
                        reading = lectures[-1]
                        if isinstance(reading, dict):
                            raw_value = reading.get("valor")
                    break

        try:
            value = float(raw_value)
        except (TypeError, ValueError):
            return None
        return value if math.isfinite(value) else None

    def _get_condition_values(self) -> dict[str, float | None]:
        """Read all values required to calculate this condition."""
        if self._condition == "muggy":
            if (
                self._mode == MODE_LOCAL
                and self._configured_sources.get("dew_point") is not None
            ):
                return {"dew_point": self._get_value("dew_point")}

            temperature = self._get_value("temperature")
            humidity = self._get_value("humidity")
            dew_point = (
                calculate_dew_point(temperature, humidity)
                if temperature is not None and humidity is not None
                else None
            )
            return {"dew_point": dew_point}

        if self._mode == MODE_LOCAL:
            sources = _LOCAL_CONDITION_SOURCES[self._condition]
        else:
            sources = tuple(_EXTERNAL_CONDITION_CODES[self._condition])
        return {source: self._get_value(source) for source in sources}

    @property
    def is_on(self) -> bool:
        """Return whether the configured weather condition is active."""
        values = self._get_condition_values()
        if any(value is None for value in values.values()):
            return False

        if self._condition == "freezing":
            return values["temperature"] <= 0
        if self._condition == "raining":
            return values["rain"] > 0
        if self._condition == "windy":
            return values["wind"] > 0
        if self._condition == "muggy":
            return values["dew_point"] >= DEFAULT_MUGGY_DEW_POINT_THRESHOLD
        return False

    @property
    def available(self) -> bool:
        """Return whether all required source values are available."""
        return all(
            value is not None for value in self._get_condition_values().values()
        )


class MeteocatUpdateStatusBinarySensor(CoordinatorEntity[MeteocatCoordinator], BinarySensorEntity):
    """Binary sensor for monitoring update status.
    
    Reports whether there are problems with data updates by checking ALL
    API calls based on the configured mode:
    - MODE_EXTERNAL: Checks measurements data
    - MODE_LOCAL: Checks forecast and forecast_hourly data
    
    The sensor:
    - Uses translation_key "update_status" for entity name ("Problema actualitzant dades")
    - Sets name=None to use only translation without device prefix in events
    - Device class: PROBLEM (ON = problem detected, OFF = ok)
    - Always available to report errors even when coordinator fails
    - Provides detailed error information in attributes (failed_calls, error details)
    
    Useful for:
    - Automations triggered on data update failures
    - Monitoring integration health in diagnostics
    - Dashboard status indicators
    
    Last updated: 2025-11-27
    """

    _attr_attribution = ATTRIBUTION
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
        station_code: str | None = None,
    ) -> None:
        """Initialize the update status binary sensor."""
        super().__init__(coordinator)
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._mode = mode
        self._station_code = station_code
        self._entry = entry
        
        self._attr_unique_id = f"{entry.entry_id}_update_state"
        self._attr_translation_key = "update_state"
        self._attr_entity_category = EntityCategory.DIAGNOSTIC
        self._attr_has_entity_name = True
        
        # Set explicit entity_id based on mode
        if mode == MODE_EXTERNAL and station_code:
            base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
            code_lower = station_code.lower()
            self.entity_id = f"binary_sensor.{base_name}_{code_lower}_update"
        else:
            base_name = entity_name.lower().replace(" ", "_")
            self.entity_id = f"binary_sensor.{base_name}_update"
        
        # Set device info to group with other entities
        if mode == MODE_EXTERNAL:
            model = "Estació Meteocat"
        else:
            model = "Estació Local"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": model,
        }

    @property
    def is_on(self) -> bool:
        """Return True if there is a problem (any API call failed).
        
        Problem detection logic:
        - Check if coordinator.data exists
        - Check ALL expected API calls for the mode
        - If ANY call returned None (failed) or empty data -> Problem
        - All calls must succeed with data -> OK
        """
        # Verify we have coordinator data
        if not self.coordinator.data:
            return True  # Problem: no data at all
        
        # Track failed API calls
        update_errors = getattr(self.coordinator, "last_update_errors", set())
        failed_calls = list(update_errors) if isinstance(update_errors, set) else []
        
        # For MODE_EXTERNAL: check measurements (always required)
        if self._mode == MODE_EXTERNAL:
            measurements = self.coordinator.data.get("measurements")
            if measurements is None or (isinstance(measurements, (list, dict)) and len(measurements) == 0):
                failed_calls.append("measurements")
        
        # For both modes: check forecasts if municipality_code exists
        # In MODE_EXTERNAL: forecasts are optional (only if station has municipality)
        # In MODE_LOCAL: forecasts are always expected
        municipality_code = self.coordinator.data.get("municipality_code")
        
        if municipality_code or self._mode == MODE_LOCAL:
            # Check daily forecast (only if enabled)
            if self.coordinator.enable_forecast_daily:
                forecast = self.coordinator.data.get("forecast")
                if forecast is None or (isinstance(forecast, (list, dict)) and len(forecast) == 0):
                    failed_calls.append("forecast")
            
            # Check hourly forecast (only if enabled)
            if self.coordinator.enable_forecast_hourly:
                forecast_hourly = self.coordinator.data.get("forecast_hourly")
                if forecast_hourly is None or (isinstance(forecast_hourly, (list, dict)) and len(forecast_hourly) == 0):
                    failed_calls.append("forecast_hourly")
        
        # If any call failed, there's a problem
        if failed_calls:
            return True
        
        # Check if the last update had errors
        if not self.coordinator.last_update_success:
            return True  # Problem: last update failed
        
        # All checks passed: no problem
        return False

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        attrs = {}
        
        # Add last successful update time if available
        if self.coordinator.last_successful_update_time:
            attrs["last_success"] = self.coordinator.last_successful_update_time.isoformat()
        
        # Add status based on is_on (inverted logic: ON = problem)
        if self.is_on:
            attrs["status"] = "error"
            
            # Build list of failed API calls
            if not self.coordinator.data:
                attrs["error"] = "No data available - coordinator not initialized"
            else:
                failed_calls = []
                update_errors = getattr(
                    self.coordinator, "last_update_errors", set()
                )
                if isinstance(update_errors, set):
                    failed_calls.extend(update_errors)
                
                # Check measurements (MODE_EXTERNAL only)
                if self._mode == MODE_EXTERNAL:
                    measurements = self.coordinator.data.get("measurements")
                    if measurements is None:
                        failed_calls.append("measurements (API call failed)")
                    elif isinstance(measurements, (list, dict)) and len(measurements) == 0:
                        failed_calls.append("measurements (empty/quota exhausted)")
                
                # Check forecasts (both modes if municipality_code exists)
                municipality_code = self.coordinator.data.get("municipality_code")
                if municipality_code or self._mode == MODE_LOCAL:
                    if self.coordinator.enable_forecast_daily:
                        forecast = self.coordinator.data.get("forecast")
                        if forecast is None:
                            failed_calls.append("forecast (API call failed)")
                        elif isinstance(forecast, (list, dict)) and len(forecast) == 0:
                            failed_calls.append("forecast (empty/quota exhausted)")
                    
                    if self.coordinator.enable_forecast_hourly:
                        forecast_hourly = self.coordinator.data.get("forecast_hourly")
                        if forecast_hourly is None:
                            failed_calls.append("forecast_hourly (API call failed)")
                        elif isinstance(forecast_hourly, (list, dict)) and len(forecast_hourly) == 0:
                            failed_calls.append("forecast_hourly (empty/quota exhausted)")
                
                if failed_calls:
                    attrs["error"] = f"Failed: {', '.join(failed_calls)}"
                    attrs["failed_count"] = len(failed_calls)
                else:
                    attrs["error"] = "Update failed - check logs for details"
        else:
            attrs["status"] = "ok"
        
        return attrs

    @property
    def icon(self) -> str:
        """Return icon based on status."""
        if self.is_on:
            return "mdi:alert-circle"
        return "mdi:check-circle"

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # This sensor is always available, even if coordinator fails
        # This way it can report the failure status
        return True
