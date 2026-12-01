"""The Meteocat (Community Edition) integration.

This integration provides weather data from the Meteocat API for Catalonia.

Platforms:
- Weather: Weather entity (MODE_EXTERNAL only)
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
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .coordinator import (
    FORECAST_CACHE_VERSION,
    SMP_STATE_VERSION,
    MeteocatConfigEntry,
    MeteocatCoordinator,
    forecast_cache_store_key,
    smp_state_store_key,
)

if TYPE_CHECKING:
    from .api import MeteocatAPI

_LOGGER = logging.getLogger(__name__)
_RELOAD_STATE_KEY = f"{DOMAIN}_reload_state"

PLATFORMS: list[Platform] = [Platform.WEATHER, Platform.SENSOR, Platform.BUTTON, Platform.BINARY_SENSOR]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup_entry(hass: HomeAssistant, entry: MeteocatConfigEntry) -> bool:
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
    
    # Load all platforms for both modes (External and Local)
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
        if coordinator := entry.runtime_data:
            await coordinator.async_shutdown()
        return True
    
    return unload_ok


async def async_remove_entry(hass: HomeAssistant, entry: MeteocatConfigEntry) -> None:
    """Remove persistent forecast data when a config entry is deleted."""
    store = Store(
        hass,
        FORECAST_CACHE_VERSION,
        forecast_cache_store_key(entry.entry_id),
    )
    await store.async_remove()

    smp_store = Store(
        hass,
        SMP_STATE_VERSION,
        smp_state_store_key(entry.entry_id),
    )
    await smp_store.async_remove()
