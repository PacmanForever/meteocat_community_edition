"""Hub and station-service configuration helpers."""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState, ConfigSubentry
from homeassistant.core import HomeAssistant

from .const import CONF_HUB_MODE, CONF_STATION_RULES

_STATION_RULES_MARKER = " ⚙️"


def station_title_with_rule_marker(
    title: str, data: dict[str, Any]
) -> str:
    """Append the rules marker to a station title only while it has rules."""
    base_title = title.removesuffix(_STATION_RULES_MARKER)
    rules = data.get(CONF_STATION_RULES)
    if isinstance(rules, list) and rules:
        return f"{base_title}{_STATION_RULES_MARKER}"
    return base_title


class MeteocatStationConfigEntry:
    """Expose one station subentry through the config-entry interface."""

    is_station_subentry = True

    def __init__(self, hub_entry: ConfigEntry, subentry: ConfigSubentry) -> None:
        self.parent_entry = hub_entry
        self.subentry = subentry
        self.entry_id = subentry.subentry_id
        self.title = subentry.title
        self.unique_id = subentry.unique_id
        self.data = MappingProxyType({**hub_entry.data, **subentry.data})
        self.options = subentry.data
        self.runtime_data: Any = None

    @property
    def state(self) -> ConfigEntryState:
        """Expose the parent hub state required by Home Assistant coordinators."""
        return self.parent_entry.state

    def async_create_background_task(
        self,
        hass: HomeAssistant,
        target: Any,
        name: str,
        *,
        eager_start: bool = False,
    ) -> Any:
        """Create a task owned by the parent config entry."""
        return self.parent_entry.async_create_background_task(
            hass, target, name, eager_start=eager_start
        )

    def async_update_data(self, hass: HomeAssistant, updates: dict[str, Any]) -> None:
        """Persist station metadata in its own subentry."""
        hass.config_entries.async_update_subentry(
            self.parent_entry,
            self.subentry,
            data={**self.subentry.data, **updates},
        )

    def async_start_reauth(self, hass: HomeAssistant) -> None:
        """Start reauthentication for this station service."""
        self.parent_entry.async_start_reauth(
            hass,
            context={"subentry_id": self.subentry.subentry_id},
            data=dict(self.subentry.data),
        )


@dataclass(slots=True)
class MeteocatStationRuntime:
    """Runtime state for one configured station service."""

    config_entry: MeteocatStationConfigEntry
    coordinator: Any


@dataclass(slots=True)
class MeteocatHubRuntime:
    """Runtime state for a hub and its station services."""

    stations: dict[str, MeteocatStationRuntime]


def is_hub_entry(entry: ConfigEntry) -> bool:
    """Return whether an entry represents a station hub."""
    return CONF_HUB_MODE in entry.data


def station_entries_for_platform(
    entry: ConfigEntry,
) -> list[tuple[ConfigEntry | MeteocatStationConfigEntry, str | None]]:
    """Return station entries and their subentry IDs for platform setup."""
    if not is_hub_entry(entry):
        return [(entry, None)]

    runtime = entry.runtime_data
    if not isinstance(runtime, MeteocatHubRuntime):
        return []

    return [
        (station.config_entry, subentry_id)
        for subentry_id, station in runtime.stations.items()
    ]
