"""Sensor entities for Meteocat (Community Edition).

This module provides all sensor entities for both MODE_EXTERNAL and MODE_LOCAL.

Geographic sensors (Comarca, Municipi, Prov\u00edncia):
- Data source: entry.data (static metadata saved during config_flow)
- NO API calls during runtime (quota optimization)
- Conditionally created based on data availability

Timestamp sensors:
- \u00daltima actualitzaci\u00f3: Last successful update time (from coordinator)
- Pr\u00f2xima actualitzaci\u00f3: Next scheduled update time (from coordinator.next_scheduled_update)
- Category: diagnostic

Last updated: 2025-11-27
"""
from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    UnitOfPrecipitationDepth,
    UnitOfPressure,
    UnitOfSpeed,
    UnitOfTemperature,
    PERCENTAGE,
    DEGREE,
)
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers import entity_registry as er
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback, State, Event
from homeassistant.util import dt as dt_util
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.event import async_track_state_change_event

from .utils import (
    calculate_utci,
    convert_state_value,
    get_utci_category_key,
    get_utci_icon,
    get_beaufort_value,
    get_beaufort_description_key,
)
from .const import (
    ATTRIBUTION,
    METEOCAT_CONDITION_MAP,
    CONF_COMARCA_NAME,
    CONF_MODE,
    CONF_MUNICIPALITY_CODE,
    CONF_MUNICIPALITY_NAME,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    CONF_SENSOR_TEMPERATURE,
    CONF_SENSOR_HUMIDITY,
    CONF_SENSOR_WIND_SPEED,
    DOMAIN,
    MANUFACTURER,
    MODE_LOCAL,
    MODE_EXTERNAL,
    XEMA_VARIABLES,
)
from .coordinator import MeteocatConfigEntry, MeteocatCoordinator

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0


# Sensor types configuration
# Maps variable code to sensor configuration
SENSOR_TYPES: dict[int, dict[str, Any]] = {
    32: {  # Temperature
        "key": "temperature",
        "device_class": SensorDeviceClass.TEMPERATURE,
        "unit": UnitOfTemperature.CELSIUS,
        "state_class": SensorStateClass.MEASUREMENT,
        "icon": "mdi:thermometer",
    },
    33: {  # Humidity
        "key": "humidity",
        "device_class": SensorDeviceClass.HUMIDITY,
        "unit": PERCENTAGE,
        "state_class": SensorStateClass.MEASUREMENT,
        "icon": "mdi:water-percent",
    },
    34: {  # Pressure
        "key": "pressure",
        "device_class": SensorDeviceClass.PRESSURE,
        "unit": UnitOfPressure.HPA,
        "state_class": SensorStateClass.MEASUREMENT,
        "icon": "mdi:gauge",
    },
    30: {  # Wind Speed
        "key": "wind_speed",
        "device_class": SensorDeviceClass.WIND_SPEED,
        "unit": UnitOfSpeed.METERS_PER_SECOND,
        "state_class": SensorStateClass.MEASUREMENT,
        "icon": "mdi:weather-windy",
    },
    31: {  # Wind Direction
        "key": "wind_direction",
        "device_class": None,
        "unit": DEGREE,
        "state_class": SensorStateClass.MEASUREMENT,
        "icon": "mdi:compass",
    },
    35: {  # Precipitation
        "key": "precipitation",
        "device_class": SensorDeviceClass.PRECIPITATION,
        "unit": UnitOfPrecipitationDepth.MILLIMETERS,
        "state_class": SensorStateClass.MEASUREMENT,
        "icon": "mdi:weather-rainy",
    },
    36: {  # Solar Radiation
        "key": "solar_radiation",
        "device_class": SensorDeviceClass.IRRADIANCE,
        "unit": "W/m\u00b2",
        "state_class": SensorStateClass.MEASUREMENT,
        "icon": "mdi:solar-power",
    },
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MeteocatConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Meteocat sensor entities."""
    coordinator: MeteocatCoordinator = entry.runtime_data
    
    # Create sensor list
    entities: list[SensorEntity] = []
    
    # Get entity name based on mode
    mode = entry.data.get(CONF_MODE, MODE_EXTERNAL)
    station_code = entry.data.get(CONF_STATION_CODE, "")
    municipality_code = entry.data.get(CONF_MUNICIPALITY_CODE, "")
    
    if mode == MODE_EXTERNAL:
        station_name = entry.data.get(CONF_STATION_NAME, f"Station {station_code}")
        entity_name = station_name  # Visual name without code (for forecast sensors)
        entity_name_with_code = f"{station_name} {station_code}"  # For device grouping
        
        # Determine available variables from coordinator data
        available_variables = set()
        if (coordinator.data and 
            "measurements" in coordinator.data and 
            isinstance(coordinator.data.get("measurements"), list) and 
            len(coordinator.data["measurements"]) > 0):
             vars_list = coordinator.data["measurements"][0].get("variables", [])
             for v in vars_list:
                 if "codi" in v:
                     available_variables.add(v["codi"])
                     available_variables.add(str(v["codi"]))

        # Add XEMA sensors
        for variable_code in SENSOR_TYPES:
            entities.append(
                MeteocatXemaSensor(coordinator, entry, entity_name, variable_code)
            )
        
        # Add UTCI Sensor (External)
        entities.append(MeteocatUTCISensor(coordinator, entry, entity_name_with_code))
        # Add UTCI Literal Sensor (External)
        entities.append(MeteocatUTCILiteralSensor(coordinator, entry, entity_name_with_code))

        # Add Beaufort Sensors (External) - Only if Wind Speed (30) is monitored
        # Check against int 30 (usual) or string "30" (just in case)
        if 30 in available_variables or "30" in available_variables:
            entities.append(MeteocatBeaufortSensor(coordinator, entry, entity_name_with_code))
            entities.append(MeteocatBeaufortDescriptionSensor(coordinator, entry, entity_name_with_code))
    else:
        entity_name = entry.data.get(
            CONF_MUNICIPALITY_NAME, f"Municipality {municipality_code}"
        )
        entity_name_with_code = entity_name  # For device grouping

        # Add UTCI Sensor (Local)
        if (entry.data.get(CONF_SENSOR_TEMPERATURE) and 
            entry.data.get(CONF_SENSOR_HUMIDITY) and 
            entry.data.get(CONF_SENSOR_WIND_SPEED)):
            entities.append(MeteocatUTCISensor(coordinator, entry, entity_name_with_code))
            entities.append(MeteocatUTCILiteralSensor(coordinator, entry, entity_name_with_code))
        
        # Add Beaufort Sensors (Local)
        if entry.data.get(CONF_SENSOR_WIND_SPEED):
            entities.append(MeteocatBeaufortSensor(coordinator, entry, entity_name_with_code))
            entities.append(MeteocatBeaufortDescriptionSensor(coordinator, entry, entity_name_with_code))
    
    # Clean up forecast sensors if disabled or not supported in current mode
    try:
        registry = er.async_get(hass)
        for forecast_type in ["hourly", "daily"]:
            # Check if enabled config
            is_enabled = getattr(coordinator, f"enable_forecast_{forecast_type}", False)
            
            # Sensors are only supported in LOCAL mode currently
            should_exist = (mode == MODE_LOCAL) and is_enabled
            
            if not should_exist:
                unique_id = f"{entry.entry_id}_forecast_{forecast_type}"
                if entity_id := registry.async_get_entity_id("sensor", DOMAIN, unique_id):
                    _LOGGER.debug("Removing disabled/unsupported forecast sensor: %s", entity_id)
                    registry.async_remove(entity_id)
    except Exception as err:
        _LOGGER.warning("Error cleaning up disabled sensors: %s", err)

    # Add forecast sensors for local mode
    if mode == MODE_LOCAL:
        if coordinator.enable_forecast_hourly:
            entities.append(MeteocatForecastSensor(coordinator, entry, entity_name_with_code, entity_name, "hourly"))
        if coordinator.enable_forecast_daily:
            entities.append(MeteocatForecastSensor(coordinator, entry, entity_name_with_code, entity_name, "daily"))
            
        # Add municipality info sensors
        entities.extend([
            MeteocatMunicipalityNameSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code),
            MeteocatComarcaNameSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code),
        ])
        
        # Add province name sensor if available
        if entry.data.get("provincia_name"):
            entities.append(
                MeteocatProvinciaNameSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code)
            )
        
        # Add coordinate sensors if data available
        if entry.data.get("municipality_lat") is not None:
            entities.append(
                MeteocatMunicipalityLatitudeSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code)
            )
        if entry.data.get("municipality_lon") is not None:
            entities.append(
                MeteocatMunicipalityLongitudeSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code)
            )
    
    # Create quota sensors (for both modes)
    if coordinator.data and coordinator.data.get("quotes"):
        quotes = coordinator.data["quotes"]
        
        # API returns: {"client": {"nom": "..."}, "plans": [{...}, {...}]}
        if isinstance(quotes, dict) and "plans" in quotes:
            for plan in quotes.get("plans", []):
                if isinstance(plan, dict) and "nom" in plan:
                    plan_name = plan.get("nom", "").lower()
                    
                    # Filter out Referència and XDDE plans (never used)
                    if "refer" in plan_name or "xdde" in plan_name:
                        continue
                        
                    # Filter out XEMA plan in LOCAL mode (never used)
                    if mode == MODE_LOCAL and "xema" in plan_name:
                        continue
                        
                    entities.append(
                        MeteocatQuotaSensor(
                            coordinator,
                            entry,
                            plan,
                            entity_name,
                            entity_name_with_code,
                            mode,
                            station_code if mode == MODE_EXTERNAL else None,
                        )
                    )
                    # Add estimation sensors
                    entities.append(
                        MeteocatEstimatedDaysRemainingSensor(
                            coordinator,
                            entry,
                            plan,
                            entity_name,
                            entity_name_with_code,
                            mode,
                            station_code if mode == MODE_EXTERNAL else None,
                        )
                    )
    
    entities.append(
        MeteocatQuotaSummarySensor(
            coordinator,
            entry,
            entity_name,
            entity_name_with_code,
            mode,
            station_code if mode == MODE_EXTERNAL else None,
        )
    )

    # Add update timestamp sensors (for both modes)
    entities.extend([
        MeteocatLastUpdateSensor(coordinator, entry, entity_name, entity_name_with_code, mode, station_code if mode == MODE_EXTERNAL else None),
        MeteocatNextUpdateSensor(coordinator, entry, entity_name, entity_name_with_code, mode, station_code if mode == MODE_EXTERNAL else None),
        MeteocatLastAlertsUpdateSensor(
            coordinator,
            entry,
            entity_name,
            entity_name_with_code,
            mode,
            station_code if mode == MODE_EXTERNAL else None,
        ),
        MeteocatLastQuotesUpdateSensor(
            coordinator,
            entry,
            entity_name,
            entity_name_with_code,
            mode,
            station_code if mode == MODE_EXTERNAL else None,
        ),
        MeteocatUpdateTimeSensor(coordinator, entry, entity_name, entity_name_with_code, mode, 1, station_code if mode == MODE_EXTERNAL else None),
        MeteocatUpdateTimeSensor(coordinator, entry, entity_name, entity_name_with_code, mode, 2, station_code if mode == MODE_EXTERNAL else None),
    ])
    
    # Add forecast update sensors (only for external mode)
    if mode == MODE_EXTERNAL:
        entities.extend([
            MeteocatNextForecastUpdateSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
            MeteocatLastForecastUpdateSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
        ])
    
    # Add 3rd update time sensor if configured
    if coordinator.update_time_3:
        entities.append(
            MeteocatUpdateTimeSensor(coordinator, entry, entity_name, entity_name_with_code, mode, 3, station_code if mode == MODE_EXTERNAL else None)
        )
    
    # Add station location sensors (only for external mode)
    if mode == MODE_EXTERNAL:
        entities.extend([
            MeteocatAltitudeSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
            MeteocatLatitudeSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
            MeteocatLongitudeSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
        ])
        
        # Add comarca name sensor (always available for stations)
        entities.append(
            MeteocatStationComarcaNameSensor(coordinator, entry, entity_name, entity_name_with_code, station_code)
        )
        
        # Add municipality name sensor if available
        if entry.data.get("station_municipality_name"):
            entities.append(
                MeteocatStationMunicipalityNameSensor(coordinator, entry, entity_name, entity_name_with_code, station_code)
            )
        
        # Add province name sensor if available
        if entry.data.get("station_provincia_name"):
            entities.append(
                MeteocatStationProvinciaNameSensor(coordinator, entry, entity_name, entity_name_with_code, station_code)
            )
    
    
    async_add_entities(entities)


class MeteocatQuotaSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Representation of a Meteocat API quota sensor."""

    _attr_attribution = ATTRIBUTION
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        plan_data: dict[str, Any],
        entity_name: str,
        device_name: str,
        mode: str,
        station_code: str | None = None,
    ) -> None:
        """Initialize the quota sensor."""
        super().__init__(coordinator)
        
        self._plan_name = plan_data.get("nom", "Unknown")
        self._entity_name = entity_name
        self._device_name = device_name
        self._mode = mode
        self._station_code = station_code
        
        # Normalize plan name for display and ID
        display_name, plan_id = self._normalize_plan_name(self._plan_name)
        
        self._attr_unique_id = f"{entry.entry_id}_quota_{plan_id}"
        self._attr_name = f"Peticions disponibles {display_name}"
        
        # Set explicit entity_id based on mode
        if mode == MODE_EXTERNAL and station_code:
            # XEMA: include station code in entity_id
            base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
            code_lower = station_code.lower()
            entity_plan_id = plan_id.replace("prediccio", "forecast")
            self.entity_id = (
                f"sensor.{base_name}_{code_lower}_available_quota_{entity_plan_id}"
            )
        else:
            # Municipal: no code in entity_id
            base_name = entity_name.lower().replace(" ", "_")
            entity_plan_id = plan_id.replace("prediccio", "forecast")
            self.entity_id = f"sensor.{base_name}_available_quota_{entity_plan_id}"
        
        # Set device info to group with weather entity
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 XEMA" if mode == MODE_EXTERNAL else "Predicci\u00f3 Municipi",
        }
        
        # Quota sensors are diagnostic information
        self._attr_entity_category = EntityCategory.DIAGNOSTIC
    
    def _normalize_plan_name(self, plan_name: str) -> tuple[str, str]:
        """Normalize plan name for display and entity ID.
        
        Returns:
            tuple: (display_name, entity_id_suffix)
        """
        import re
        import unicodedata

        # Strip accents and normalize to a slug-friendly form
        def _slug(text: str) -> str:
            # Manual replacements for Catalan/Spanish chars to ensure they are handled
            # Using unicode escapes to avoid file encoding issues
            replacements = {
                "\u00e0": "a", "\u00e1": "a", "\u00e8": "e", "\u00e9": "e", "\u00ed": "i", "\u00ef": "i",
                "\u00f2": "o", "\u00f3": "o", "\u00fa": "u", "\u00fc": "u", "\u00e7": "c", "\u00f1": "n",
                "\u00c0": "a", "\u00c1": "a", "\u00c8": "e", "\u00c9": "e", "\u00cd": "i", "\u00cf": "i",
                "\u00d2": "o", "\u00d3": "o", "\u00da": "u", "\u00dc": "u", "\u00c7": "c", "\u00d1": "n"
            }
            for char, repl in replacements.items():
                text = text.replace(char, repl)

            text_norm = unicodedata.normalize("NFD", text)
            text_no_accents = "".join(ch for ch in text_norm if unicodedata.category(ch) != "Mn")
            text_lower = text_no_accents.lower()
            text_spaces = re.sub(r"\s+", "_", text_lower)
            text_clean = re.sub(r"[^a-z0-9_]+", "_", text_spaces)
            slug = re.sub(r"_+", "_", text_clean).strip("_")
            
            # Fix common corruptions caused by encoding issues on some systems
            # e.g. "Predicci_100" -> "prediccio_100"
            # e.g. "refer_ncia_b_sic" -> "referencia_basic"
            slug = slug.replace("predicci_", "prediccio_")
            slug = slug.replace("refer_ncia", "referencia")
            slug = slug.replace("b_sic", "basic")
            
            return slug

        slug = _slug(plan_name)

        def _with_suffix(base: str) -> str:
            if slug.startswith(base):
                tail = slug[len(base):].lstrip("_")
                return f"{base}_{tail}" if tail else base
            return base

        if "prediccio" in slug:
            return ("predicci\u00f3", _with_suffix("prediccio"))
        if "quota" in slug:
            return ("quota", _with_suffix("quota"))
        if "xema" in slug:
            return ("XEMA", _with_suffix("xema"))

        # Fallback: use sanitized slug
        return (plan_name, slug)

    @property
    def native_value(self) -> int | None:
        """Return the number of remaining requests."""
        quotes = self.coordinator.data.get("quotes")
        if not quotes or not isinstance(quotes, dict):
            return None
        
        # Find the plan in the plans array
        for plan in quotes.get("plans", []):
            if plan.get("nom") == self._plan_name:
                return plan.get("consultesRestants", 0)
        
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        quotes = self.coordinator.data.get("quotes")
        if not quotes or not isinstance(quotes, dict):
            return {}
        
        # Find the plan in the plans array
        for plan in quotes.get("plans", []):
            if plan.get("nom") == self._plan_name:
                return {
                    "max_consultes": plan.get("maxConsultes", 0),
                    "consultes_realitzades": plan.get("consultesRealitzades", 0),
                    "consultes_restants": plan.get("consultesRestants", 0),
                    "periode": plan.get("periode", ""),
                    "plan": self._plan_name,
                    "ultima_actualitzacio_quotes": self.coordinator.data.get(
                        "quotes_updated_at"
                    ),
                    "error_consulta_quotes": self.coordinator.data.get(
                        "quotes_error"
                    ),
                }
        
        return {}

    @property
    def icon(self) -> str:
        """Return the icon."""
        # Show warning icon if quota is low
        if self.native_value is not None:
            if self.native_value == 0:
                return "mdi:alert-circle"
            elif self.native_value < 100:
                return "mdi:alert"
        
        return "mdi:counter"


class MeteocatQuotaSummarySensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Summarize every API quota plan and expose its values as attributes."""

    _attr_attribution = ATTRIBUTION
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_has_entity_name = True
    _attr_icon = "mdi:chart-donut"
    _attr_translation_key = "quota_summary"

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
        station_code: str | None = None,
    ) -> None:
        """Initialize the quota summary sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_quota_summary"

        if mode == MODE_EXTERNAL and station_code:
            base_name = entity_name.lower().replace(" ", "_")
            self.entity_id = (
                f"sensor.{base_name}_{station_code.lower()}_quota_summary"
            )
        else:
            base_name = entity_name.lower().replace(" ", "_")
            self.entity_id = f"sensor.{base_name}_quota_summary"

        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "model": "Estació XEMA" if mode == MODE_EXTERNAL else "Predicció Municipi",
        }

    def _quota_plans(self) -> list[Any] | None:
        """Return the raw quota plans when the API response is available."""
        data = self.coordinator.data
        quotes = data.get("quotes") if isinstance(data, dict) else None
        plans = quotes.get("plans") if isinstance(quotes, dict) else None
        return plans if isinstance(plans, list) else None

    @property
    def native_value(self) -> str | None:
        """Summarize whether quota remains across the returned plans."""
        plans = self._quota_plans()
        if not plans:
            return None

        remaining_values: list[int] = []
        for plan in plans:
            if not isinstance(plan, dict):
                return None
            remaining = plan.get("consultesRestants")
            if isinstance(remaining, bool) or not isinstance(remaining, int):
                return None
            remaining_values.append(remaining)

        if all(remaining > 0 for remaining in remaining_values):
            return "available"
        if any(remaining > 0 for remaining in remaining_values):
            return "partially_exhausted"
        return "exhausted"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose every plan's quota values without combining independent limits."""
        plans = self._quota_plans()
        if plans is None:
            return {}

        return {
            "plans": [
                {
                    "plan": plan.get("nom"),
                    "max_consultes": plan.get("maxConsultes"),
                    "consultes_realitzades": plan.get("consultesRealitzades"),
                    "consultes_restants": plan.get("consultesRestants"),
                    "periode": plan.get("periode"),
                }
                for plan in plans
                if isinstance(plan, dict)
            ]
        }


class MeteocatXemaSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Representation of a Meteocat XEMA sensor."""

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        variable_code: int,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._variable_code = variable_code
        self._sensor_config = SENSOR_TYPES[variable_code]
        
        station_code = entry.data.get(CONF_STATION_CODE, "")
        key = self._sensor_config["key"]
        
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_has_entity_name = True
        self._attr_translation_key = key
        base_name = entity_name.lower().replace(" ", "_")
        code_lower = station_code.lower().replace(" ", "_")
        self.entity_id = f"sensor.{base_name}_{code_lower}_{key}"
        
        self._attr_device_class = self._sensor_config["device_class"]
        self._attr_native_unit_of_measurement = self._sensor_config["unit"]
        self._attr_state_class = self._sensor_config["state_class"]
        self._attr_icon = self._sensor_config["icon"]
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": f"{entity_name} {station_code}",
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 XEMA",
        }

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor."""
        measurements = self.coordinator.data.get("measurements")
        if not measurements or not isinstance(measurements, list):
            return None
        
        # API returns list of stations, get first one
        station_data = measurements[0]
        variables = station_data.get("variables", [])
        
        # Find measurement for this variable code
        for variable in variables:
            if variable.get("codi") == self._variable_code:
                lectures = variable.get("lectures", [])
                if lectures:
                     # Special handling for Precipitation (35): Daily accumulation
                    if self._variable_code == 35:
                        total_precip = 0.0
                        for reading in lectures:
                            valor = reading.get("valor")
                            if valor is not None:
                                try:
                                    total_precip += float(valor)
                                except (ValueError, TypeError):
                                    continue
                        # Round to 1 decimal place as per convention
                        return round(total_precip, 1)
                    
                    # Default behavior for other sensors: return last value
                    return lectures[-1].get("valor")
        
        return None


class MeteocatForecastSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Representation of a Meteocat forecast sensor (hourly or daily)."""

    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        device_name: str,
        entity_name: str,
        forecast_type: str,  # "hourly" or "daily"
    ) -> None:
        """Initialize the forecast sensor."""
        super().__init__(coordinator)
        
        self._forecast_type = forecast_type
        self._device_name = device_name
        self._entity_name = entity_name
        
        # Create unique ID and name
        self._attr_unique_id = f"{entry.entry_id}_forecast_{forecast_type}"
        self._attr_has_entity_name = True
        if forecast_type == "hourly":
            self._attr_translation_key = "forecast_hourly"
        else:
            self._attr_translation_key = "forecast_daily"
        base_name = entity_name.lower().replace(" ", "_")
        self.entity_id = f"sensor.{base_name}_forecast_{forecast_type}"
        
        # Set device info
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Predicci\u00f3 Municipi",
        }

    @property
    def native_value(self) -> int | None:
        """Return the state (number of forecast periods)."""
        if self._forecast_type == "hourly":
            # Use hourly forecast data
            forecast_hourly = self.coordinator.data.get("forecast_hourly")
            if not forecast_hourly:
                return "0 hores"
            
            # Count total hours
            total = 0
            dies = forecast_hourly.get("dies", [])
            for dia in dies:
                variables = dia.get("variables", {})
                temp_data = variables.get("temp", {})
                valors = temp_data.get("valors", [])
                total += len(valors)
            return f"{total} hores" if total > 0 else "0 hores"
        else:
            # Use daily forecast data
            forecast = self.coordinator.data.get("forecast")
            if not forecast:
                return "0 dies"
            
            dies = forecast.get("dies", [])
            return f"{len(dies)} dies" if dies else "0 dies"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return forecast data as attributes."""
        if self._forecast_type == "hourly":
            if not self.coordinator.data.get("forecast_hourly"):
                return {}
            # Only return filtered HA format to avoid exceeding DB size limit (16KB)
            return {
                "forecast_ha": self._get_forecast_hourly(),
            }
        else:
            if not self.coordinator.data.get("forecast"):
                return {}
            # Only return filtered HA format for consistency and DB optimization
            return {
                "forecast_ha": self._get_forecast_daily(),
            }

    def _get_forecast_hourly(self) -> list[dict[str, Any]]:
        """Return the hourly forecast in HA format."""
        forecast_hourly = self.coordinator.data.get("forecast_hourly")
        if not forecast_hourly:
            return []
        
        forecasts = []
        
        dies = forecast_hourly.get("dies", [])
        for dia in dies:
            variables = dia.get("variables", {})
            
            # Get hourly variables with their values arrays
            temp_data = variables.get("temp", {})
            estat_cel_data = variables.get("estatCel", {})
            precip_data = variables.get("precipitacio", {})
            
            temp_valors = temp_data.get("valors", [])
            estat_valors = estat_cel_data.get("valors", [])
            precip_valors = precip_data.get("valors", [])
            
            # Build dictionaries by timestamp
            temp_dict = {h.get("data"): h.get("valor") for h in temp_valors}
            estat_dict = {h.get("data"): h.get("valor") for h in estat_valors}
            precip_dict = {h.get("data"): h.get("valor") for h in precip_valors}
            
            # Get all unique timestamps
            all_times = set(temp_dict.keys()) | set(estat_dict.keys()) | set(precip_dict.keys())
            
            for time_str in sorted(all_times):
                if time_str:
                    forecast_item = {
                        "datetime": time_str,
                    }
                    
                    if time_str in temp_dict:
                        try:
                            forecast_item["temperature"] = float(temp_dict[time_str])
                        except (ValueError, TypeError):
                            pass
                    
                    if time_str in estat_dict:
                        condition = METEOCAT_CONDITION_MAP.get(estat_dict[time_str])
                        if condition:
                            forecast_item["condition"] = condition
                    
                    if time_str in precip_dict:
                        try:
                            forecast_item["precipitation"] = float(precip_dict[time_str])
                        except (ValueError, TypeError):
                            pass
                    
                    forecasts.append(forecast_item)
        
        return forecasts[:72]  # Limit to 72 hours

    def _get_forecast_daily(self) -> list[dict[str, Any]]:
        """Return the daily forecast in HA format."""
        forecast = self.coordinator.data.get("forecast")
        if not forecast:
            return []
        
        forecasts = []
        
        dies = forecast.get("dies", [])[:8]  # Limit to 8 days
        for dia in dies:
            data = dia.get("data")
            if not data:
                continue
            
            variables = dia.get("variables", {})
            
            forecast_item = {
                "datetime": data,
            }
            
            # Temperature min/max (simple objects with valor)
            tmin = variables.get("tmin", {})
            if isinstance(tmin, dict):
                valor = tmin.get("valor")
                if valor is not None:
                    try:
                        forecast_item["templow"] = float(valor)
                    except (ValueError, TypeError):
                        pass
            
            tmax = variables.get("tmax", {})
            if isinstance(tmax, dict):
                valor = tmax.get("valor")
                if valor is not None:
                    try:
                        forecast_item["temperature"] = float(valor)
                    except (ValueError, TypeError):
                        pass
            
            # Condition (simple object with valor)
            estat_cel = variables.get("estatCel", {})
            if isinstance(estat_cel, dict):
                estat_code = estat_cel.get("valor")
                if estat_code is not None:
                    condition = METEOCAT_CONDITION_MAP.get(estat_code)
                    if condition:
                        forecast_item["condition"] = condition
            
            # Precipitation (simple object with valor, percentage)
            precip = variables.get("precipitacio", {})
            if isinstance(precip, dict):
                valor = precip.get("valor")
                if valor is not None:
                    try:
                        forecast_item["precipitation"] = float(valor)
                    except (ValueError, TypeError):
                        pass
            
            forecasts.append(forecast_item)
            
        return forecasts

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:weather-partly-cloudy" if self._forecast_type == "hourly" else "mdi:calendar-week"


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
            "model": "Estaci\u00f3 XEMA" if mode == MODE_EXTERNAL else "Predicci\u00f3 Municipi",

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
    """Sensor showing next scheduled forecast update timestamp (External Mode)."""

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
            "model": "Estaci\u00f3 XEMA",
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
    """Sensor showing last forecast update timestamp (External Mode)."""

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
            "model": "Estaci\u00f3 XEMA",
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
            "model": "Estació XEMA" if mode == MODE_EXTERNAL else "Predicció Municipi",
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
            "model": "Estació XEMA" if mode == MODE_EXTERNAL else "Predicció Municipi",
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
            "model": "Estaci\u00f3 XEMA" if mode == MODE_EXTERNAL else "Predicci\u00f3 Municipi",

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
            "model": "Estaci\u00f3 XEMA" if mode == MODE_EXTERNAL else "Predicci\u00f3 Municipi",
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


class MeteocatAltitudeSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Sensor showing station altitude.
    
    Data obtained from coordinator.data['station'] which is cached in entry.data.
    Cached data prevents unnecessary API calls on Home Assistant restart.
    """

    _attr_attribution = ATTRIBUTION
    _attr_device_class = SensorDeviceClass.DISTANCE
    _attr_native_unit_of_measurement = "m"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        station_code: str,
    ) -> None:
        """Initialize the altitude sensor."""
        self._attr_available = True
        super().__init__(coordinator)
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._station_code = station_code
        self._entry = entry
        
        self._attr_unique_id = f"{entry.entry_id}_altitude"
        self._attr_name = "Altitud"
        
        # Set explicit entity_id
        base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
        code_lower = station_code.lower()
        self.entity_id = f"sensor.{base_name}_{code_lower}_altitude"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 XEMA",
        }
        
        self._attr_entity_registry_enabled_default = True

    @property
    def native_value(self) -> float | None:
        # Prefer fresh data from coordinator.data
        station_data = self.coordinator.data.get("station")
        if station_data and isinstance(station_data, dict):
            alt = station_data.get("altitud")
            if alt is not None:
                return alt
        
        # Fallback to cached entry.data if coordinator.data empty (quota exhausted)
        station_data = self._entry.data.get("_station_data")
        if station_data and isinstance(station_data, dict):
            return station_data.get("altitud")
        
        return None

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Configuration sensors are always available
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:elevation-rise"


class MeteocatLatitudeSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Sensor showing station latitude.
    
    Data obtained from coordinator.data['station'] which is cached in entry.data.
    Cached data prevents unnecessary API calls on Home Assistant restart.
    """

    _attr_attribution = ATTRIBUTION
    _attr_native_unit_of_measurement = "\u00b0"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        station_code: str,
    ) -> None:
        """Initialize the latitude sensor."""
        self._attr_available = True
        super().__init__(coordinator)
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._station_code = station_code
        self._entry = entry
        
        self._attr_unique_id = f"{entry.entry_id}_latitude"
        self._attr_has_entity_name = True
        self._attr_translation_key = "latitude"
        
        # Set explicit entity_id
        base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
        code_lower = station_code.lower()
        self.entity_id = f"sensor.{base_name}_{code_lower}_latitude"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 XEMA",
        }
        
        self._attr_entity_registry_enabled_default = True
        self._attr_available = True

    @property
    def native_value(self) -> float | None:
        """Return the station latitude in degrees."""
        # Prefer fresh data from coordinator.data
        station_data = self.coordinator.data.get("station")
        if station_data and isinstance(station_data, dict):
            coordenades = station_data.get("coordenades", {})
            lat = coordenades.get("latitud")
            if lat is not None:
                return lat
        
        # Fallback to cached entry.data if coordinator.data empty (quota exhausted)
        station_data = self._entry.data.get("_station_data")
        if station_data and isinstance(station_data, dict):
            coordenades = station_data.get("coordenades", {})
            return coordenades.get("latitud")
        
        return None

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:latitude"


class MeteocatLongitudeSensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """Sensor showing station longitude.
    
    Data obtained from coordinator.data['station'] which is cached in entry.data.
    Cached data prevents unnecessary API calls on Home Assistant restart.
    """

    _attr_attribution = ATTRIBUTION
    _attr_native_unit_of_measurement = "\u00b0"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        station_code: str,
    ) -> None:
        """Initialize the longitude sensor."""
        self._attr_available = True
        super().__init__(coordinator)
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._station_code = station_code
        self._entry = entry
        
        self._attr_unique_id = f"{entry.entry_id}_longitude"
        self._attr_has_entity_name = True
        self._attr_translation_key = "longitude"
        
        # Set explicit entity_id
        base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
        code_lower = station_code.lower()
        self.entity_id = f"sensor.{base_name}_{code_lower}_longitude"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 XEMA",
        }
        
        self._attr_entity_registry_enabled_default = True
        self._attr_available = True

    @property
    def native_value(self) -> float | None:
        """Return the station longitude in degrees."""
        # Prefer fresh data from coordinator.data
        station_data = self.coordinator.data.get("station")
        if station_data and isinstance(station_data, dict):
            coordenades = station_data.get("coordenades", {})
            lon = coordenades.get("longitud")
            if lon is not None:
                return lon
        
        # Fallback to cached entry.data if coordinator.data empty (quota exhausted)
        station_data = self._entry.data.get("_station_data")
        if station_data and isinstance(station_data, dict):
            coordenades = station_data.get("coordenades", {})
            return coordenades.get("longitud")
        
        return None

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Configuration sensors are always available
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:longitude"


class MeteocatMunicipalityNameSensor(SensorEntity):
    """Sensor showing municipality name.
    
    Data obtained from configuration (entry.data) - no API calls needed.
    """

    _attr_attribution = ATTRIBUTION
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        municipality_code: str,
    ) -> None:
        """Initialize the municipality name sensor."""
        self._attr_available = True
        # Do NOT call super().__init__(coordinator) to avoid linkage to API status
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._municipality_code = municipality_code
        self._municipality_name = entry.data.get(CONF_MUNICIPALITY_NAME, "")
        
        self._attr_unique_id = f"{entry.entry_id}_municipality_name"
        self._attr_name = "Municipi"
        
        # Set explicit entity_id
        base_name = entity_name.lower().replace(" ", "_")
        self.entity_id = f"sensor.{base_name}_municipality_name"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Predicci\u00f3 Municipi",
        }
        
        self._attr_entity_registry_enabled_default = True
        self._attr_available = True
        self._attr_should_poll = False

    @property
    def native_value(self) -> str | None:
        """Return the municipality name."""
        return self._municipality_name

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Configuration sensors are always available
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:city"


class MeteocatComarcaNameSensor(SensorEntity):
    """Sensor showing comarca name.
    
    Data obtained from configuration (entry.data) - no API calls needed.
    """

    _attr_attribution = ATTRIBUTION
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        municipality_code: str,
    ) -> None:
        """Initialize the comarca name sensor."""
        self._attr_available = True
        # Do NOT call super().__init__(coordinator) to avoid linkage to API status
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._municipality_code = municipality_code
        self._comarca_name = entry.data.get(CONF_COMARCA_NAME, "")
        
        self._attr_unique_id = f"{entry.entry_id}_comarca_name"
        self._attr_name = "Comarca"
        
        # Set explicit entity_id
        base_name = entity_name.lower().replace(" ", "_")
        self.entity_id = f"sensor.{base_name}_county_name"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Predicci\u00f3 Municipi",
        }
        
        self._attr_entity_registry_enabled_default = True
        self._attr_available = True
        self._attr_should_poll = False

    @property
    def native_value(self) -> str | None:
        """Return the comarca name."""
        return self._comarca_name

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Configuration sensors are always available
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:map"


class MeteocatMunicipalityLatitudeSensor(SensorEntity):
    """Sensor showing municipality latitude.
    
    Data obtained from configuration (entry.data) - no API calls needed.
    Only created if latitude data is available from API during setup.
    """

    _attr_attribution = ATTRIBUTION
    _attr_native_unit_of_measurement = "\u00b0"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        municipality_code: str,
    ) -> None:
        """Initialize the municipality latitude sensor."""
        self._attr_available = True
        # Do NOT call super().__init__(coordinator) to avoid linkage to API status
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._municipality_code = municipality_code
        self._latitude = entry.data.get("municipality_lat")
        
        self._attr_unique_id = f"{entry.entry_id}_municipality_latitude"
        self._attr_has_entity_name = True
        self._attr_translation_key = "latitude"
        
        # Set explicit entity_id
        base_name = entity_name.lower().replace(" ", "_")
        self.entity_id = f"sensor.{base_name}_municipality_latitude"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Predicci\u00f3 Municipi",
        }
        
        self._attr_entity_registry_enabled_default = True
        self._attr_available = True

    @property
    def native_value(self) -> float | None:
        """Return the municipality latitude."""
        return self._latitude

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Configuration sensors are always available
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:latitude"


class MeteocatMunicipalityLongitudeSensor(SensorEntity):
    """Sensor showing municipality longitude.
    
    Data obtained from configuration (entry.data) - no API calls needed.
    Only created if longitude data is available from API during setup.
    """

    _attr_attribution = ATTRIBUTION
    _attr_native_unit_of_measurement = "\u00b0"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        municipality_code: str,
    ) -> None:
        """Initialize the municipality longitude sensor."""
        self._attr_available = True
        # Do NOT call super().__init__(coordinator) to avoid linkage to API status
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._municipality_code = municipality_code
        self._longitude = entry.data.get("municipality_lon")
        
        self._attr_unique_id = f"{entry.entry_id}_municipality_longitude"
        self._attr_has_entity_name = True
        self._attr_translation_key = "longitude"
        
        # Set explicit entity_id
        base_name = entity_name.lower().replace(" ", "_")
        self.entity_id = f"sensor.{base_name}_municipality_longitude"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Predicci\u00f3 Municipi",
        }
        
        self._attr_entity_registry_enabled_default = True
        self._attr_available = True

    @property
    def native_value(self) -> float | None:
        """Return the municipality longitude."""
        return self._longitude

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Configuration sensors are always available
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:longitude"


class MeteocatProvinciaNameSensor(SensorEntity):
    """Sensor showing province name.
    
    Data obtained from configuration (entry.data) - no API calls needed.
    Only created if province data is available from API during setup.
    """

    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        municipality_code: str,
    ) -> None:
        """Initialize the provincia name sensor."""
        self._attr_available = True
        # Do NOT call super().__init__(coordinator) to avoid linkage to API status
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._municipality_code = municipality_code
        self._provincia_name = entry.data.get("provincia_name", "")
        
        self._attr_unique_id = f"{entry.entry_id}_provincia_name"
        self._attr_name = "Prov\u00edncia"
        
        # Set explicit entity_id
        base_name = entity_name.lower().replace(" ", "_")
        self.entity_id = f"sensor.{base_name}_province_name"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Predicci\u00f3 Municipi",
        }
        
        self._attr_entity_registry_enabled_default = True
        self._attr_available = True
        self._attr_should_poll = False

    @property
    def native_value(self) -> str | None:
        """Return the provincia name."""
        return self._provincia_name

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:map-marker-radius"


class MeteocatStationComarcaNameSensor(SensorEntity):
    """Sensor showing comarca name for a station.
    
    Data obtained from configuration (entry.data) - no API calls needed.
    Always available for stations.
    """

    _attr_attribution = ATTRIBUTION
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        station_code: str,
    ) -> None:
        """Initialize the station comarca name sensor."""
        self._attr_available = True
        # Do NOT call super().__init__(coordinator) to avoid linkage to API status
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._station_code = station_code
        self._comarca_name = entry.data.get(CONF_COMARCA_NAME, "")
        
        self._attr_unique_id = f"{entry.entry_id}_station_comarca_name"
        self._attr_name = "Comarca"
        
        # Set explicit entity_id
        base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
        code_lower = station_code.lower()
        self.entity_id = f"sensor.{base_name}_{code_lower}_county_name"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 XEMA",
        }
        
        self._attr_entity_registry_enabled_default = True
        self._attr_available = True
        self._attr_should_poll = False

    @property
    def native_value(self) -> str | None:
        """Return the comarca name."""
        return self._comarca_name

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Configuration sensors are always available
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:map"


class MeteocatStationMunicipalityNameSensor(SensorEntity):
    """Sensor showing municipality name for a station.
    
    Data obtained from configuration (entry.data) - no API calls needed.
    Only created if municipality data is available from API during setup.
    """

    _attr_attribution = ATTRIBUTION
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        station_code: str,
    ) -> None:
        """Initialize the station municipality name sensor."""
         # Do NOT call super().__init__(coordinator) to avoid linkage to API status
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._station_code = station_code
        self._municipality_name = entry.data.get("station_municipality_name", "")
        
        self._attr_unique_id = f"{entry.entry_id}_station_municipality_name"
        self._attr_name = "Municipi"
        
        # Set explicit entity_id
        base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
        code_lower = station_code.lower()
        self.entity_id = f"sensor.{base_name}_{code_lower}_municipality_name"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 XEMA",
        }
        
        self._attr_entity_registry_enabled_default = True
        self._attr_available = True
        self._attr_should_poll = False

    @property
    def native_value(self) -> str | None:
        """Return the municipality name."""
        return self._municipality_name

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Configuration sensors are always available
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:city"


class MeteocatStationProvinciaNameSensor(SensorEntity):
    """Sensor showing province name for a station.
    
    Data obtained from configuration (entry.data) - no API calls needed.
    Only created if province data is available from API during setup.
    """

    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        station_code: str,
    ) -> None:
        """Initialize the station provincia name sensor."""
         # Do NOT call super().__init__(coordinator) to avoid linkage to API status
        
        self._entity_name = entity_name
        self._device_name = device_name
        self._station_code = station_code
        self._provincia_name = entry.data.get("station_provincia_name", "")
        
        self._attr_unique_id = f"{entry.entry_id}_station_provincia_name"
        self._attr_name = "Prov\u00edncia"
        
        # Set explicit entity_id
        base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
        code_lower = station_code.lower()
        self.entity_id = f"sensor.{base_name}_{code_lower}_province_name"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": self._device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estaci\u00f3 XEMA",
        }
        
        self._attr_available = True
        self._attr_entity_registry_enabled_default = True
        self._attr_should_poll = False

    @property
    def native_value(self) -> str | None:
        """Return the provincia name."""
        return self._provincia_name

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Configuration sensors are always available
        return True

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:map-marker-radius"




class MeteocatEstimatedDaysRemainingSensor(MeteocatQuotaSensor):
    """Sensor showing estimated days remaining for a plan."""

    _attr_icon = "mdi:calendar-clock"
    _attr_native_unit_of_measurement = "dies"
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        plan_data: dict[str, Any],
        entity_name: str,
        device_name: str,
        mode: str,
        station_code: str | None = None,
    ) -> None:
        """Initialize the estimated days remaining sensor."""
        super().__init__(coordinator, entry, plan_data, entity_name, device_name, mode, station_code)
        
        display_name, plan_id = self._normalize_plan_name(self._plan_name)
        self._attr_unique_id = f"{entry.entry_id}_quota_dies_estimats_{plan_id}"
        if "predicci" in self._plan_name.lower():
            self._attr_name = "Dies disponibles predicció/avisos"
        else:
            self._attr_name = f"Dies disponibles {display_name}"
        
        if mode == MODE_EXTERNAL and station_code:
            base_name = entity_name.replace(f" {station_code}", "").lower().replace(" ", "_")
            code_lower = station_code.lower()
            entity_plan_id = plan_id.replace("prediccio", "forecast")
            self.entity_id = (
                f"sensor.{base_name}_{code_lower}_estimated_days_remaining_{entity_plan_id}"
            )
        else:
            base_name = entity_name.lower().replace(" ", "_")
            entity_plan_id = plan_id.replace("prediccio", "forecast")
            self.entity_id = (
                f"sensor.{base_name}_estimated_days_remaining_{entity_plan_id}"
            )

    def _get_daily_consumption(self) -> int:
        """Calculate estimated daily consumption."""
        # Calculate updates per day based on configuration
        updates_per_day = 0
        if self.coordinator.update_time_1:
            updates_per_day += 1
        if self.coordinator.update_time_2:
            updates_per_day += 1
        if self.coordinator.update_time_3:
            updates_per_day += 1
            
        calls_per_update = 0
        plan_name_lower = self._plan_name.lower()
        
        if "xema" in plan_name_lower:
            if self._mode == MODE_EXTERNAL:
                calls_per_update = 1
        elif "predicci" in plan_name_lower:
            if self.coordinator.enable_forecast_daily:
                calls_per_update += 1
            if self.coordinator.enable_forecast_hourly:
                calls_per_update += 1
            daily_consumption = updates_per_day * calls_per_update
            if self.coordinator.enable_smp_alerts:
                daily_consumption += 1
            return daily_consumption
        elif "quota" in plan_name_lower:
            calls_per_update = 1

        return updates_per_day * calls_per_update

    @property
    def native_value(self) -> float | None:
        """Return the estimated days remaining."""
        available = None
        if self.coordinator.data and self.coordinator.data.get("quotes"):
            quotes = self.coordinator.data["quotes"]
            if isinstance(quotes, dict) and "plans" in quotes:
                for plan in quotes.get("plans", []):
                    if plan.get("nom") == self._plan_name:
                        available = plan.get("consultesRestants")
                        break
        
        if available is None:
            return None
            
        daily_consumption = self._get_daily_consumption()
        
        if daily_consumption == 0:
            return 9999 # Infinite
            
        return round(available / daily_consumption, 1)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return additional state attributes."""
        attrs = super().extra_state_attributes
        attrs["consum_diari_estimat"] = self._get_daily_consumption()
        if "predicci" in self._plan_name.lower():
            attrs["avisos_smp_activats"] = self.coordinator.enable_smp_alerts
        return attrs

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:calendar-clock"


class MeteocatUTCISensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """UTCI Sensor (Universal Thermal Climate Index)."""
    
    _attr_has_entity_name = True
    _attr_translation_key = "utci_index"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_state_class = SensorStateClass.MEASUREMENT
    # Icon for UTCI / Thermal sensation
    _attr_icon = "mdi:thermometer-alert"

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        device_name: str,
    ) -> None:
        """Initialize the UTCI sensor."""
        super().__init__(coordinator)
        
        self._entry = entry
        self._mode = entry.data.get(CONF_MODE)
        self._device_name = device_name
        self._attr_unique_id = f"{entry.entry_id}_utci"
        station_code = entry.data.get(CONF_STATION_CODE, "")
        base_name = device_name.replace(f" {station_code}", "").lower().replace(
            " ", "_"
        )
        if self._mode == MODE_EXTERNAL and station_code:
            code_lower = station_code.lower().replace(" ", "_")
            self.entity_id = (
                f"sensor.{base_name}_{code_lower}_{self._attr_translation_key}"
            )
        else:
            self.entity_id = f"sensor.{base_name}_{self._attr_translation_key}"
        
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
        }

        # Local mode input entities
        self._source_temp = entry.data.get(CONF_SENSOR_TEMPERATURE)
        self._source_hum = entry.data.get(CONF_SENSOR_HUMIDITY)
        self._source_wind = entry.data.get(CONF_SENSOR_WIND_SPEED)

    async def async_added_to_hass(self) -> None:
        """Register callbacks."""
        await super().async_added_to_hass()

        # Update from coordinator data if already available (External Mode)
        if self._mode == MODE_EXTERNAL and self.coordinator.data:
            self._update_external_value()
        
        # In local mode, we want to update instantly when source sensors change
        if self._mode == MODE_LOCAL and self._source_temp and self._source_hum and self._source_wind:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass,
                    [self._source_temp, self._source_hum, self._source_wind],
                    self._handle_local_update
                )
            )
            # Initial calculation
            self._update_local_value()

    @callback
    def _handle_local_update(self, event: Event) -> None:
        """Handle updates from local sensors."""
        self._update_local_value()
        self.async_write_ha_state()

    def _update_local_value(self) -> None:
        """Calculate UTCI from local sensors."""
        try:
            temp_state = self.hass.states.get(self._source_temp)
            hum_state = self.hass.states.get(self._source_hum)
            wind_state = self.hass.states.get(self._source_wind)

            if not temp_state or not hum_state or not wind_state:
                self._attr_native_value = None
                self._attr_available = False
                return

            # Check for unavailable states
            if (temp_state.state in ["unknown", "unavailable"] or 
                hum_state.state in ["unknown", "unavailable"] or 
                wind_state.state in ["unknown", "unavailable"]):
                self._attr_native_value = None
                self._attr_available = False
                return

            temp = convert_state_value(temp_state, UnitOfTemperature.CELSIUS)
            hum = float(hum_state.state)
            wind_kmh = convert_state_value(
                wind_state, UnitOfSpeed.KILOMETERS_PER_HOUR
            )
            if temp is None or wind_kmh is None:
                self._attr_native_value = None
                self._attr_available = False
                return

            self._attr_native_value = calculate_utci(temp, hum, wind_kmh)
            self._attr_available = True
            
        except (ValueError, TypeError):
            self._attr_native_value = None
            self._attr_available = False

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        # Only relevant for XEMA stations
        if self._mode == MODE_EXTERNAL:
            self._update_external_value()
            self.async_write_ha_state()

    def _update_external_value(self) -> None:
        """Calculate UTCI from Meteocat data."""
        measurements = self.coordinator.data.get("measurements") if self.coordinator.data else None
        
        if not measurements or not isinstance(measurements, list) or not measurements:
            self._attr_native_value = None
            self._attr_available = False
            return

        # Parse variables from the first station
        variables_list = measurements[0].get("variables", [])
        
        temp = None
        hum = None
        wind_ms = None
        
        for variable in variables_list:
            code = variable.get("codi")
            lectures = variable.get("lectures", [])
            if not lectures:
                continue
                
            value_obj = lectures[-1] # Get latest value
            try:
                val = float(value_obj.get("valor", 0))
            except (ValueError, TypeError):
                continue
                
            if code == 32: # Temperature
                temp = val
            elif code == 33: # Relative Humidity
                hum = val
            elif code == 30: # Wind Speed (10m)
                wind_ms = val

        if temp is not None and hum is not None and wind_ms is not None:
            # Convert m/s to km/h as expected by calculate_utci (which now converts back, but let's keep interface)
            wind_kmh = wind_ms * 3.6
            self._attr_native_value = calculate_utci(temp, hum, wind_kmh)
            self._attr_available = True
        else:
            self._attr_native_value = None
            self._attr_available = False

    @property
    def available(self) -> bool:
        """Return if entity is available."""
        # Custom logic for availability
        if self._mode == MODE_LOCAL:
            # Managed by _update_local_value setting _attr_available
            return self._attr_available
        else:
            # Managed by coordinator + data check
            return super().available and self._attr_available


class MeteocatUTCILiteralSensor(MeteocatUTCISensor):
    """UTCI Literal Sensor (Thermal Comfort Status)."""

    _attr_translation_key = "utci_category"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_native_unit_of_measurement = None
    _attr_state_class = None
    _attr_options = [
        "stress_extreme_heat",
        "stress_very_strong_heat",
        "stress_strong_heat",
        "stress_moderate_heat",
        "comfort_no_stress",
        "stress_moderate_cold",
        "stress_strong_cold",
        "stress_very_strong_cold",
        "stress_extreme_cold",
    ]

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        device_name: str,
    ) -> None:
        """Initialize the UTCI literal sensor."""
        super().__init__(coordinator, entry, device_name)
        
        self._attr_unique_id = f"{entry.entry_id}_utci_literal"
        # We need to ensure we don't have unit
        self._attr_native_unit_of_measurement = None
        self._attr_state_class = None
        
        # Default icon
        self._attr_icon = "mdi:check-circle-outline"

    def _update_status_from_utci(self, utci: float | None) -> None:
        """Update status and icon based on UTCI value."""
        if utci is None:
            self._attr_native_value = None
            self._attr_available = False
            self._attr_icon = "mdi:help-circle-outline"
            return
            
        self._attr_native_value = get_utci_category_key(utci)
        self._attr_available = True
        self._attr_icon = get_utci_icon(utci)

    def _update_local_value(self) -> None:
        """Calculate UTCI from local sensors and set status."""
        super()._update_local_value() # This sets self._attr_native_value to float (or None)
        utci = self._attr_native_value
        self._update_status_from_utci(utci)

    def _update_external_value(self) -> None:
        """Calculate UTCI from Meteocat data and set status."""
        super()._update_external_value() # This sets self._attr_native_value to float (or None)
        utci = self._attr_native_value
        self._update_status_from_utci(utci)
        
    @property
    def icon(self) -> str:
        """Return the icon."""
        return self._attr_icon


class MeteocatBeaufortSensor(MeteocatUTCISensor):
    """Beaufort Scale Sensor (Numeric 0-17)."""

    _attr_translation_key = "beaufort_index"
    _attr_device_class = None # Integer
    _attr_native_unit_of_measurement = None
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:weather-windy"

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        device_name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, device_name)
        self._attr_unique_id = f"{entry.entry_id}_beaufort_index"

    async def async_added_to_hass(self) -> None:
        """Register callbacks."""
        await super().async_added_to_hass()

        # In local mode, ensure we track wind even if temp/hum are missing
        # (Parent class only registers if ALL 3 are present)
        if self._mode == MODE_LOCAL and self._source_wind:
            # If parent didn't register (missing temp or hum), we do it here
            if not (self._source_temp and self._source_hum):
                self.async_on_remove(
                    async_track_state_change_event(
                        self.hass,
                        [self._source_wind],
                        self._handle_local_update
                    )
                )
                self._update_local_value()

    def _update_from_wind(self, wind_kmh: float | None) -> None:
        if wind_kmh is None:
            self._attr_native_value = None
            self._attr_available = False
            return
        
        self._attr_native_value = get_beaufort_value(wind_kmh)
        self._attr_available = True

    def _update_local_value(self) -> None:
        # Re-use logic to get wind, ignore temp/hum
        try:
            wind_state = self.hass.states.get(self._source_wind)
            if not wind_state or wind_state.state in ["unknown", "unavailable"]:
                self._update_from_wind(None)
                return
            wind_kmh = convert_state_value(
                wind_state, UnitOfSpeed.KILOMETERS_PER_HOUR
            )
            if wind_kmh is None:
                self._update_from_wind(None)
                return
            self._update_from_wind(wind_kmh)
        except (ValueError, TypeError):
            self._update_from_wind(None)

    def _update_external_value(self) -> None:
        # Extract wind from coordinator
        measurements = self.coordinator.data.get("measurements") if self.coordinator.data else None
        if not measurements or not measurements[0].get("variables"):
            self._update_from_wind(None)
            return

        wind_ms = None
        for variable in measurements[0].get("variables", []):
            if variable.get("codi") == 30: # Wind Speed
                lectures = variable.get("lectures", [])
                if lectures:
                     try:
                        wind_ms = float(lectures[-1].get("valor", 0))
                     except (ValueError, TypeError):
                        pass
                break
        
        if wind_ms is not None:
            self._update_from_wind(wind_ms * 3.6)
        else:
            self._update_from_wind(None)


class MeteocatBeaufortDescriptionSensor(MeteocatBeaufortSensor):
    """Beaufort Description Sensor (Text)."""

    _attr_translation_key = "beaufort_description"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_native_unit_of_measurement = None
    _attr_state_class = None
    _attr_icon = "mdi:windsock"
    _attr_options = [
        "beaufort_0", "beaufort_1", "beaufort_2", "beaufort_3",
        "beaufort_4", "beaufort_5", "beaufort_6", "beaufort_7",
        "beaufort_8", "beaufort_9", "beaufort_10", "beaufort_11",
        "beaufort_hurricane"
    ]

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        device_name: str,
    ) -> None:
        """Initialize."""
        super().__init__(coordinator, entry, device_name)
        self._attr_unique_id = f"{entry.entry_id}_beaufort_description"
    
    def _update_from_wind(self, wind_kmh: float | None) -> None:
        if wind_kmh is None:
            self._attr_native_value = None
            self._attr_available = False
            return
        
        val = get_beaufort_value(wind_kmh)
        self._attr_native_value = get_beaufort_description_key(val)
        self._attr_available = True
