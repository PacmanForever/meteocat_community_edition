"""Derived UTCI and Beaufort sensors for Meteocat."""

from __future__ import annotations

import logging

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.const import (
    UnitOfSpeed,
    UnitOfTemperature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import callback, Event
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.helpers.event import async_track_state_change_event

from .utils import (
    calculate_utci,
    calculate_dew_point,
    convert_state_value,
    get_utci_category_key,
    get_utci_icon,
    get_beaufort_value,
    get_beaufort_description_key,
)
from .const import (
    CONF_MODE,
    CONF_STATION_CODE,
    CONF_SENSOR_TEMPERATURE,
    CONF_SENSOR_HUMIDITY,
    CONF_SENSOR_DEW_POINT,
    CONF_SENSOR_WIND_SPEED,
    DOMAIN,
    MANUFACTURER,
    MODE_LOCAL,
    MODE_EXTERNAL,
)
from .coordinator import MeteocatCoordinator

_LOGGER = logging.getLogger(__name__)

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

        # Update from coordinator data if already available for Meteocat stations.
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

            utci_value = calculate_utci(temp, hum, wind_kmh)
            self._attr_native_value = utci_value
            self._attr_available = utci_value is not None

        except (ValueError, TypeError):
            self._attr_native_value = None
            self._attr_available = False

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        # Only relevant for Meteocat stations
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
            utci_value = calculate_utci(temp, hum, wind_kmh)
            self._attr_native_value = utci_value
            self._attr_available = utci_value is not None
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


class MeteocatESISensor(CoordinatorEntity[MeteocatCoordinator], SensorEntity):
    """European Snow Index sensor."""

    _attr_has_entity_name = True
    _attr_translation_key = "esi_index"
    _attr_entity_id_suffix = "esi_index"
    _attr_device_class = None
    _attr_native_unit_of_measurement = None
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:snowflake-thermometer"

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        device_name: str,
    ) -> None:
        """Initialize the ESI sensor."""
        super().__init__(coordinator)

        self._entry = entry
        self._mode = entry.data.get(CONF_MODE)
        self._device_name = device_name
        self._attr_unique_id = f"{entry.entry_id}_{self._attr_entity_id_suffix}"
        station_code = entry.data.get(CONF_STATION_CODE, "")
        base_name = device_name.replace(f" {station_code}", "").lower().replace(
            " ", "_"
        )
        if self._mode == MODE_EXTERNAL and station_code:
            code_lower = station_code.lower().replace(" ", "_")
            self.entity_id = (
                f"sensor.{base_name}_{code_lower}_{self._attr_entity_id_suffix}"
            )
        else:
            self.entity_id = f"sensor.{base_name}_{self._attr_entity_id_suffix}"

        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
        }
        self._source_temp = entry.data.get(CONF_SENSOR_TEMPERATURE)
        self._source_hum = entry.data.get(CONF_SENSOR_HUMIDITY)
        self._source_dew_point = entry.data.get(CONF_SENSOR_DEW_POINT)

    async def async_added_to_hass(self) -> None:
        """Register update callbacks and calculate the initial value."""
        await super().async_added_to_hass()

        if self._mode == MODE_EXTERNAL:
            self._update_external_value()
            return

        source_entities = self._local_source_entities()
        if source_entities:
            self.async_on_remove(
                async_track_state_change_event(
                    self.hass, source_entities, self._handle_local_update
                )
            )
        self._update_local_value()

    def _local_source_entities(self) -> list[str]:
        """Return the configured source entities needed for the calculation."""
        dew_source = self._source_dew_point or self._source_hum
        return [
            source
            for source in (self._source_temp, dew_source)
            if source is not None
        ]

    @callback
    def _handle_local_update(self, event: Event) -> None:
        """Handle changes to local source sensors."""
        self._update_local_value()
        self.async_write_ha_state()

    def _set_esi_value(self, esi: float | None) -> None:
        """Set the numeric value and availability."""
        self._attr_native_value = esi
        self._attr_available = esi is not None

    def _update_from_values(
        self, temperature: float | None, humidity: float | None, dew_point: float | None
    ) -> None:
        """Calculate ESI from temperature and dew point or humidity."""
        if temperature is None:
            self._set_esi_value(None)
            return

        if dew_point is None and humidity is not None:
            dew_point = calculate_dew_point(temperature, humidity)
        if dew_point is None:
            self._set_esi_value(None)
            return

        self._set_esi_value(temperature + dew_point)

    def _update_local_value(self) -> None:
        """Calculate ESI from configured local sensors."""
        try:
            temperature_state = self.hass.states.get(self._source_temp)
            if not temperature_state or temperature_state.state in (
                "unknown",
                "unavailable",
            ):
                self._set_esi_value(None)
                return

            temperature = convert_state_value(
                temperature_state, UnitOfTemperature.CELSIUS
            )
            if self._source_dew_point:
                dew_point_state = self.hass.states.get(self._source_dew_point)
                if (
                    not dew_point_state
                    or dew_point_state.state in ("unknown", "unavailable")
                ):
                    self._set_esi_value(None)
                    return
                dew_point = convert_state_value(
                    dew_point_state, UnitOfTemperature.CELSIUS
                )
                self._update_from_values(temperature, None, dew_point)
                return

            humidity_state = self.hass.states.get(self._source_hum)
            if (
                not humidity_state
                or humidity_state.state in ("unknown", "unavailable")
            ):
                self._set_esi_value(None)
                return
            humidity = float(humidity_state.state)
            self._update_from_values(temperature, humidity, None)
        except (ValueError, TypeError):
            self._set_esi_value(None)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated Meteocat measurements."""
        if self._mode == MODE_EXTERNAL:
            self._update_external_value()
            self.async_write_ha_state()

    def _update_external_value(self) -> None:
        """Calculate ESI from external temperature and humidity measurements."""
        measurements = (
            self.coordinator.data.get("measurements")
            if self.coordinator.data
            else None
        )
        if not isinstance(measurements, list) or not measurements:
            self._set_esi_value(None)
            return

        variables = measurements[0].get("variables", [])
        values: dict[int, float] = {}
        for variable in variables:
            code = variable.get("codi")
            if code not in (32, 33):
                continue
            lectures = variable.get("lectures", [])
            if not lectures:
                continue
            try:
                values[code] = float(lectures[-1].get("valor"))
            except (TypeError, ValueError):
                continue

        self._update_from_values(values.get(32), values.get(33), None)

    @property
    def available(self) -> bool:
        """Return if the ESI value is available."""
        if self._mode == MODE_LOCAL:
            return self._attr_available
        return super().available and self._attr_available


class MeteocatESILiteralSensor(MeteocatESISensor):
    """Text classification of the European Snow Index."""

    _attr_translation_key = "esi_description"
    _attr_entity_id_suffix = "esi_literal"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_state_class = None
    _attr_options = ["snow", "mixed", "rain"]
    _attr_icon = "mdi:weather-snowy-rainy"

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        device_name: str,
    ) -> None:
        """Initialize the literal ESI sensor."""
        super().__init__(coordinator, entry, device_name)

    def _set_esi_value(self, esi: float | None) -> None:
        """Set the translated precipitation type from ESI."""
        if esi is None:
            self._attr_native_value = None
            self._attr_available = False
            return

        if esi <= 0:
            self._attr_native_value = "snow"
        elif esi < 6:
            self._attr_native_value = "mixed"
        else:
            self._attr_native_value = "rain"
        self._attr_available = True
