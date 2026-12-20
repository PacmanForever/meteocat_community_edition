"""Station and municipality metadata sensors for Meteocat."""

from __future__ import annotations

import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.helpers.entity import EntityCategory
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTRIBUTION,
    CONF_COMARCA_NAME,
    CONF_MUNICIPALITY_NAME,
    DOMAIN,
    MANUFACTURER,
)
from .coordinator import MeteocatCoordinator

_LOGGER = logging.getLogger(__name__)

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
            "model": "Estaci\u00f3 Meteocat",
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
            "model": "Estaci\u00f3 Meteocat",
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
            "model": "Estaci\u00f3 Meteocat",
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
            "model": "Estaci\u00f3 Meteocat",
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
            "model": "Estaci\u00f3 Meteocat",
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
            "model": "Estaci\u00f3 Meteocat",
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
