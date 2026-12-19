"""Hub and station-service configuration helpers."""
from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState, ConfigSubentry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr

from .const import CONF_HUB_MODE, CONF_STATION_RULES, DOMAIN

STATION_RULES_MARKER = "\u2002\u2002⚡"
_LEGACY_STATION_RULES_MARKERS = ("  ⚡", " ⚡", " 📜", " ⚙️")
_STATION_CONFIG_TITLE_PREFIX = "Configuració de: "


def _remove_station_rules_marker(title: str) -> str:
    """Remove a current or legacy station rules marker from a title."""
    for marker in (STATION_RULES_MARKER, *_LEGACY_STATION_RULES_MARKERS):
        title = title.removesuffix(marker)
    return title


def station_title_with_rule_marker(
    title: str, data: dict[str, Any]
) -> str:
    """Append the rules marker to a station title only while it has rules."""
    base_title = _remove_station_rules_marker(title)
    rules = data.get(CONF_STATION_RULES)
    if isinstance(rules, list) and rules:
        return f"{base_title}{STATION_RULES_MARKER}"
    return base_title


def station_subentry_title(device_name: str, data: dict[str, Any]) -> str:
    """Build the station configuration title from its current device name."""
    title = f"{_STATION_CONFIG_TITLE_PREFIX}{device_name}"
    rules = data.get(CONF_STATION_RULES)
    if isinstance(rules, list) and rules:
        return f"{title}{STATION_RULES_MARKER}"
    return title


def station_device_name(
    hass: HomeAssistant, subentry_id: str, fallback_title: str
) -> str:
    """Return the registered station device name or its current subentry title."""
    device = dr.async_get(hass).async_get_device(
        identifiers={(DOMAIN, subentry_id)}
    )
    if device is not None:
        device_name = device.name_by_user or device.name
        if device_name:
            return device_name

    return _remove_station_rules_marker(
        fallback_title.removeprefix(_STATION_CONFIG_TITLE_PREFIX)
    )


def async_listen_for_station_device_name_changes(
    hass: HomeAssistant, entry: ConfigEntry
) -> CALLBACK_TYPE:
    """Keep station subentry titles synchronized with registered device names."""
    device_registry = dr.async_get(hass)

    @callback
    def _async_handle_device_registry_update(event: Event) -> None:
        action = event.data.get("action")
        if action not in ("create", "update"):
            return
        if action == "update" and not {
            "name",
            "name_by_user",
        }.intersection(event.data.get("changes", {})):
            return

        device_id = event.data.get("device_id")
        if not isinstance(device_id, str):
            return
        device = device_registry.devices.get(device_id)
        if device is None:
            return

        subentry_ids = device.config_entries_subentries.get(entry.entry_id, ())
        for subentry_id in subentry_ids:
            subentry = entry.subentries.get(subentry_id)
            device_name = device.name_by_user or device.name
            if subentry is None or not device_name:
                continue
            title = station_subentry_title(device_name, dict(subentry.data))
            if title != subentry.title:
                hass.config_entries.async_update_subentry(
                    entry, subentry, title=title
                )

    return hass.bus.async_listen(
        dr.EVENT_DEVICE_REGISTRY_UPDATED,
        _async_handle_device_registry_update,
    )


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
