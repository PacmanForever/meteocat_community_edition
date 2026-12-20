"""Quota sensors for Meteocat."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorEntity,
    SensorStateClass,
)
from homeassistant.helpers.entity import EntityCategory
from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    ATTRIBUTION,
    DOMAIN,
    MANUFACTURER,
    MODE_EXTERNAL,
)
from .coordinator import MeteocatCoordinator

_LOGGER = logging.getLogger(__name__)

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
            "model": "Estaci\u00f3 Meteocat" if mode == MODE_EXTERNAL else "Predicci\u00f3 Municipi",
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
            "model": "Estació Meteocat" if mode == MODE_EXTERNAL else "Predicció Municipi",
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
