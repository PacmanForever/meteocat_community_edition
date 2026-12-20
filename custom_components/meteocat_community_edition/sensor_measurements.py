"""XEMA measurement sensors for Meteocat."""

from __future__ import annotations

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
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_STATION_CODE,
    DOMAIN,
    MANUFACTURER,
)
from .coordinator import MeteocatCoordinator

_LOGGER = logging.getLogger(__name__)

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
            "model": "Estaci\u00f3 Meteocat",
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
