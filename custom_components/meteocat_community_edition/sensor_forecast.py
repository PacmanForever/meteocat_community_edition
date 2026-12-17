"""Forecast sensors for Meteocat."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTRIBUTION,
    METEOCAT_CONDITION_MAP,
    DOMAIN,
    MANUFACTURER,
)
from .coordinator import MeteocatCoordinator

_LOGGER = logging.getLogger(__name__)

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
