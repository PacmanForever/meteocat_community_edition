"""The Meteocat (Community Edition) integration.

This integration provides weather data from the Meteocat API for Catalonia.

Platforms:
- Weather: Weather entity for both Meteocat station and local modes
- Image: Animated SVG image for active SMP warnings
- Sensor: All data sensors (forecasts, measurements, timestamps, quotas, geographic)
- Binary Sensor: Health monitoring, calculated conditions, and SMP alerts
- Button: Manual data refresh

Last updated: 2025-11-27
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from .config_flow import async_migrate_entry
from .const import CONF_MIGRATED_TO_HUB, DOMAIN
from .coordinator import (
    FORECAST_CACHE_VERSION,
    SMP_STATE_VERSION,
    MeteocatConfigEntry,
    MeteocatCoordinator,
    forecast_cache_store_key,
    smp_state_store_key,
)
from .hub import (
    MeteocatHubRuntime,
    MeteocatStationConfigEntry,
    MeteocatStationRuntime,
    async_listen_for_station_device_name_changes,
    is_hub_entry,
    station_device_name,
    station_subentry_title,
    station_title_with_rule_marker,
)

if TYPE_CHECKING:
    from .api import MeteocatAPI

_LOGGER = logging.getLogger(__name__)
_RELOAD_STATE_KEY = f"{DOMAIN}_reload_state"

PLATFORMS: list[Platform] = [
    Platform.WEATHER,
    Platform.SENSOR,
    Platform.BUTTON,
    Platform.BINARY_SENSOR,
    Platform.IMAGE,
]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup_entry(hass: HomeAssistant, entry: MeteocatConfigEntry) -> bool:
    """Set up a station hub or a legacy station entry."""
    if CONF_MIGRATED_TO_HUB in entry.data:
        hass.async_create_task(hass.config_entries.async_remove(entry.entry_id))
        return True
    if is_hub_entry(entry):
        return await _async_setup_hub_entry(hass, entry)
    return await _async_setup_legacy_entry(hass, entry)


async def _async_setup_hub_entry(
    hass: HomeAssistant, entry: MeteocatConfigEntry
) -> bool:
    """Set up every station service in a hub."""
    reload_states = hass.data.get(_RELOAD_STATE_KEY, {}).pop(entry.entry_id, {})
    station_reload_states = reload_states.get("stations", {})
    if not hass.data.get(_RELOAD_STATE_KEY):
        hass.data.pop(_RELOAD_STATE_KEY, None)

    stations: dict[str, MeteocatStationRuntime] = {}
    for subentry in entry.subentries.values():
        station_title = station_subentry_title(
            station_device_name(
                hass, subentry.subentry_id, subentry.title
            ),
            dict(subentry.data),
        )
        if station_title != subentry.title:
            hass.config_entries.async_update_subentry(
                entry, subentry, title=station_title
            )
        station_entry = MeteocatStationConfigEntry(entry, subentry)
        coordinator = MeteocatCoordinator(hass, station_entry)
        station_entry.runtime_data = coordinator
        reload_state = station_reload_states.get(subentry.subentry_id)

        if reload_state is None:
            await coordinator.async_load_forecast_cache()
            await coordinator.async_load_smp_state()
            try:
                await coordinator.async_config_entry_first_refresh()
                if coordinator.data is not None:
                    await coordinator.async_ensure_smp_alerts_initialized()
                    await coordinator.async_ensure_quotes_initialized()
            except ConfigEntryNotReady as err:
                _LOGGER.warning(
                    "Station service %s is not ready yet: %s", subentry.title, err
                )
        else:
            coordinator.data = reload_state["data"]
            coordinator.last_successful_update_time = reload_state[
                "last_successful_update_time"
            ]
            coordinator.last_forecast_update = reload_state[
                "last_forecast_update"
            ]
            coordinator.last_measurements_update = reload_state[
                "last_measurements_update"
            ]
            coordinator.last_alert_update = reload_state["last_alert_update"]
            coordinator.last_update_errors = set(
                reload_state.get("last_update_errors", ())
            )
            coordinator._skip_initial_api_update = True
            await coordinator.async_config_entry_first_refresh()

        coordinator._schedule_next_update()
        coordinator._schedule_next_alert_update()
        coordinator.station_rule_manager.async_setup()
        stations[subentry.subentry_id] = MeteocatStationRuntime(
            station_entry, coordinator
        )

    entry.runtime_data = MeteocatHubRuntime(stations)
    entry.async_on_unload(
        async_listen_for_station_device_name_changes(hass, entry)
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_update_options))
    return True


async def _async_setup_legacy_entry(
    hass: HomeAssistant, entry: MeteocatConfigEntry
) -> bool:
    """Set up Meteocat (Community Edition) from a config entry.
    
    ⚠️ CRITICAL: Update Sequence for API Quota Management
    
    The order of operations is CRITICAL to prevent API quota exhaustion:
    
    1. async_config_entry_first_refresh() - Performs the initial data update
    2. async_ensure_smp_alerts_initialized() - Fetches enabled SMP alerts only
       if their persisted state could not be restored
    3. async_ensure_quotes_initialized() - Fetches quotas only if no quote query
       was attempted and no successful quote timestamp is available
    4. _schedule_next_update() - Schedules future updates at configured times
    
    Do not add extra measurement or forecast refreshes here. The quota-only
    fallback is skipped if the initial update already queried quotes.
    Measurements and forecasts update at configured times (default 06:00 and 14:00).
    SMP alerts update separately once daily at 07:00 local time, or at setup if
    enabled and no persisted alert state is available.
    
    Test Coverage: test_no_duplicate_updates_on_ha_restart in test_scheduled_updates.py
    """
    
    # Migrate API key from options to data if necessary
    from .const import CONF_API_KEY
    if CONF_API_KEY in (entry.options or {}) and CONF_API_KEY not in entry.data:
        new_data = dict(entry.data)
        new_data[CONF_API_KEY] = entry.options[CONF_API_KEY]
        hass.config_entries.async_update_entry(entry, data=new_data)
        # Remove from options
        new_options = dict(entry.options)
        new_options.pop(CONF_API_KEY, None)
        hass.config_entries.async_update_entry(entry, options=new_options)
        _LOGGER.info("Migrated API key from options to data for entry %s", entry.title)

    coordinator = MeteocatCoordinator(hass, entry)
    
    reload_states = hass.data.get(_RELOAD_STATE_KEY, {})
    reload_state = reload_states.pop(entry.entry_id, None)
    if not reload_states:
        hass.data.pop(_RELOAD_STATE_KEY, None)

    if reload_state is None:
        await coordinator.async_load_forecast_cache()
        await coordinator.async_load_smp_state()
        await coordinator.async_config_entry_first_refresh()
    else:
        coordinator.data = reload_state["data"]
        coordinator.last_successful_update_time = reload_state[
            "last_successful_update_time"
        ]
        coordinator.last_forecast_update = reload_state["last_forecast_update"]
        coordinator.last_measurements_update = reload_state[
            "last_measurements_update"
        ]
        coordinator.last_alert_update = reload_state["last_alert_update"]
        coordinator.last_update_errors = set(
            reload_state.get("last_update_errors", ())
        )
        coordinator._skip_initial_api_update = True
        await coordinator.async_config_entry_first_refresh()

    await coordinator.async_ensure_smp_alerts_initialized()
    await coordinator.async_ensure_quotes_initialized()
    
    entry.runtime_data = coordinator
    
    # Load all platforms for both Meteocat station and local modes
    # Weather entity is now supported in both modes
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    coordinator._schedule_next_update()
    coordinator._schedule_next_alert_update()
    coordinator.station_rule_manager.async_setup()
    
    # Register update listener for options flow
    entry.async_on_unload(entry.add_update_listener(async_update_options))
    
    return True


async def async_update_options(hass: HomeAssistant, entry: MeteocatConfigEntry) -> None:
    """Update options."""
    if is_hub_entry(entry):
        runtime = entry.runtime_data
        reload_states = hass.data.setdefault(_RELOAD_STATE_KEY, {})
        station_states: dict[str, dict[str, Any]] = {}

        if isinstance(runtime, MeteocatHubRuntime):
            current_subentry_ids = set(entry.subentries)
            for subentry_id, station_runtime in runtime.stations.items():
                if subentry_id not in current_subentry_ids:
                    await _async_remove_station_stores(hass, subentry_id)
                    continue
                station_entry = MeteocatStationConfigEntry(
                    entry, entry.subentries[subentry_id]
                )
                coordinator = station_runtime.coordinator
                if not coordinator.requires_api_refresh_for_entry(station_entry):
                    station_states[subentry_id] = {
                        "data": coordinator.data,
                        "last_successful_update_time": (
                            coordinator.last_successful_update_time
                        ),
                        "last_forecast_update": coordinator.last_forecast_update,
                        "last_measurements_update": (
                            coordinator.last_measurements_update
                        ),
                        "last_alert_update": coordinator.last_alert_update,
                        "last_update_errors": coordinator.last_update_errors.copy(),
                    }

        if station_states:
            reload_states[entry.entry_id] = {"stations": station_states}
        else:
            reload_states.pop(entry.entry_id, None)
        if not reload_states:
            hass.data.pop(_RELOAD_STATE_KEY, None)
        await hass.config_entries.async_reload(entry.entry_id)
        return

    coordinator = entry.runtime_data
    reload_states = hass.data.setdefault(_RELOAD_STATE_KEY, {})
    reload_states.pop(entry.entry_id, None)

    if coordinator and not coordinator.requires_api_refresh_for_entry(entry):
        reload_states[entry.entry_id] = {
            "data": coordinator.data,
            "last_successful_update_time": coordinator.last_successful_update_time,
            "last_forecast_update": coordinator.last_forecast_update,
            "last_measurements_update": coordinator.last_measurements_update,
            "last_alert_update": coordinator.last_alert_update,
            "last_update_errors": coordinator.last_update_errors.copy(),
        }

    if not reload_states:
        hass.data.pop(_RELOAD_STATE_KEY, None)

    await hass.config_entries.async_reload(entry.entry_id)


async def _async_remove_station_stores(
    hass: HomeAssistant, station_id: str
) -> None:
    """Remove persisted data associated with a deleted station service."""
    await Store(
        hass,
        FORECAST_CACHE_VERSION,
        forecast_cache_store_key(station_id),
    ).async_remove()
    await Store(
        hass,
        SMP_STATE_VERSION,
        smp_state_store_key(station_id),
    ).async_remove()


async def async_unload_entry(hass: HomeAssistant, entry: MeteocatConfigEntry) -> bool:
    """Unload a config entry.
    
    ⚠️ CRITICAL: Cleanup for API Quota Management
    
    async_shutdown() MUST be called to cancel pending scheduled updates.
    Without this, orphaned schedulers would continue making API calls even after
    the integration is unloaded, wasting quota.
    
    Test Coverage: test_cleanup_cancels_scheduled_update in test_scheduled_updates.py
    """
    # ⚠️ CRITICAL: Clean up scheduled updates to prevent orphaned schedulers
    if unload_ok := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        if runtime := entry.runtime_data:
            if isinstance(runtime, MeteocatHubRuntime):
                for station_runtime in runtime.stations.values():
                    await station_runtime.coordinator.async_shutdown()
            else:
                await runtime.async_shutdown()
        return True
    
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: MeteocatConfigEntry) -> None:
    """Remove persistent forecast data when a config entry is deleted."""
    if CONF_MIGRATED_TO_HUB in entry.data:
        return

    station_ids = (
        {entry.entry_id, *entry.subentries}
        if is_hub_entry(entry)
        else {entry.entry_id}
    )
    for station_id in station_ids:
        await _async_remove_station_stores(hass, station_id)
