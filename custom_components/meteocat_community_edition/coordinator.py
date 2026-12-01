"""Data coordinator for Meteocat (Community Edition).

⚠️ CRITICAL: API Quota Management System ⚠️

This coordinator implements a CRITICAL scheduled update system to prevent API quota exhaustion.
DO NOT modify the update mechanism without understanding the quota implications.

Key Implementation Points:
1. update_interval=None - MUST remain None (no automatic polling)
2. _schedule_next_update() - MUST be called after first refresh
3. async_shutdown() - MUST be called on unload to prevent orphaned schedulers
4. Quotes API - MUST be called AFTER all other APIs for accurate consumption tracking
5. Scheduler cancellation - MUST cancel previous scheduler when rescheduling to avoid duplicates
6. SMP alerts use one separate daily request at 07:00 local time; pre-alerts are not queried

Quota Usage (with default 06:00 and 14:00 updates):
- 2 scheduled updates per day per configured instance
- 1 SMP alert request per day per configured instance
- MODE_EXTERNAL: Queries XEMA and Forecast plans per update
- MODE_LOCAL: Queries Forecast plan per update
- Station data cached in entry.data to save 1 API call per HA restart
- Recent forecasts persisted for startup reuse; scheduled forecast updates are unchanged
- Municipality/comarca/province names from config (no API calls needed)

Test Coverage: 17 comprehensive tests in tests/test_scheduled_updates.py
Last Reviewed: 2025-11-27
"""
from __future__ import annotations

import asyncio
from datetime import datetime, time, timedelta
import inspect
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

try:
    from aiohttp import ClientError, ServerTimeoutError
except ImportError:
    # Fallback for potential future aiohttp changes
    from aiohttp.client_exceptions import ClientError, ServerTimeoutError

from .api import MeteocatAPI, MeteocatAPIError, MeteocatAuthError
from .const import (
    CONF_API_BASE_URL,
    CONF_API_KEY,
    CONF_COMARCA_CODE,
    CONF_MODE,
    CONF_MUNICIPALITY_CODE,
    CONF_STATION_CODE,
    CONF_UPDATE_TIME_1,
    CONF_UPDATE_TIME_2,
    CONF_UPDATE_TIME_3,
    CONF_ENABLE_FORECAST_DAILY,
    CONF_ENABLE_FORECAST_HOURLY,
    CONF_ENABLE_SMP_ALERTS,
    DEFAULT_API_BASE_URL,
    DEFAULT_UPDATE_TIME_1,
    DEFAULT_UPDATE_TIME_2,
    DOMAIN,
    EVENT_ATTR_MODE,
    EVENT_ATTR_MUNICIPALITY_CODE,
    EVENT_ATTR_NEXT_UPDATE,
    EVENT_ATTR_PREVIOUS_UPDATE,
    EVENT_ATTR_STATION_CODE,
    EVENT_ATTR_TIMESTAMP,
    EVENT_DATA_UPDATED,
    EVENT_NEXT_UPDATE_CHANGED,
    MODE_EXTERNAL,
    MODE_LOCAL,
)
from .station_rules import StationRuleManager

_LOGGER = logging.getLogger(__name__)
FORECAST_CACHE_VERSION = 1
FORECAST_CACHE_MAX_AGE = timedelta(hours=8)
SMP_STATE_VERSION = 1
SMP_ALERT_UPDATE_TIME = time(7, 0)


def _contains_comarca(value: Any, comarca_code: str) -> bool:
    """Return whether an SMP payload contains an affected comarca."""
    if isinstance(value, dict):
        if "idComarca" in value and str(value["idComarca"]) == comarca_code:
            return True
        return any(_contains_comarca(item, comarca_code) for item in value.values())
    if isinstance(value, list):
        return any(_contains_comarca(item, comarca_code) for item in value)
    return False


def _filter_to_comarca(value: Any, comarca_code: str) -> Any:
    """Remove SMP affectations belonging to other comarques."""
    if isinstance(value, dict):
        if "idComarca" in value and str(value["idComarca"]) != comarca_code:
            return None
        filtered = {
            key: _filter_to_comarca(item, comarca_code)
            for key, item in value.items()
        }
        return {
            key: item
            for key, item in filtered.items()
            if item is not None
        }
    if isinstance(value, list):
        return [
            item
            for item in (
                _filter_to_comarca(item, comarca_code) for item in value
            )
            if item is not None
        ]
    return value


def _is_current_smp_warning(warning: dict[str, Any], now: datetime) -> bool:
    """Check that an SMP warning is valid now, excluding pre-alerts."""
    if str(warning.get("tipus", "")).casefold() == "preavís":
        return False
    if str(warning.get("estat", "")).casefold() != "vigent":
        return False

    start = dt_util.parse_datetime(warning.get("dataInici", ""))
    end = dt_util.parse_datetime(warning.get("dataFi", ""))
    if start and dt_util.as_utc(start) > dt_util.as_utc(now):
        return False
    if end and dt_util.as_utc(end) < dt_util.as_utc(now):
        return False
    return True


def filter_smp_warnings(
    episodes: list[dict[str, Any]], comarca_code: str, now: datetime
) -> list[dict[str, Any]]:
    """Return current SMP warnings affecting one comarca."""
    filtered_warnings: list[dict[str, Any]] = []
    for episode in episodes:
        episode_status = episode.get("estat", {})
        if not isinstance(episode_status, dict) or str(
            episode_status.get("nom", "")
        ).casefold() != "obert":
            continue

        meteor = episode.get("meteor", {})
        meteor_name = meteor.get("nom", "") if isinstance(meteor, dict) else ""
        warnings = episode.get("avisos", [])
        if not isinstance(warnings, list):
            continue

        for warning in warnings:
            if not isinstance(warning, dict) or not _is_current_smp_warning(
                warning, now
            ):
                continue
            if not _contains_comarca(warning, comarca_code):
                continue
            filtered_warning = _filter_to_comarca(warning, comarca_code)
            if isinstance(filtered_warning, dict):
                filtered_warnings.append(
                    {"meteor": meteor_name, **filtered_warning}
                )
    return filtered_warnings


def forecast_cache_store_key(entry_id: str) -> str:
    """Return the Home Assistant storage key for an entry's forecast cache."""
    return f"{DOMAIN}_{entry_id}_forecast_cache"


def smp_state_store_key(entry_id: str) -> str:
    """Return the Home Assistant storage key for an entry's SMP state."""
    return f"{DOMAIN}_{entry_id}_smp_state"


def _get_device_for_entry(
    device_registry: dr.DeviceRegistry, entry_id: str
) -> dr.DeviceEntry | None:
    """Return this entry's device using the lookup API supported by Home Assistant."""
    identifier = (DOMAIN, entry_id)
    lookup_by_identifier = getattr(
        type(device_registry), "async_get_device_by_identifier", None
    )
    if lookup_by_identifier is not None:
        return lookup_by_identifier(device_registry, identifier, entry_id)
    return device_registry.async_get_device(identifiers={identifier})


class MeteocatCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator for Meteocat data (handles both External and Local modes)."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        self.entry = entry
        self.mode = entry.data.get(CONF_MODE, MODE_EXTERNAL)
        self.station_code = entry.data.get(CONF_STATION_CODE)
        self.municipality_code = entry.data.get(CONF_MUNICIPALITY_CODE)
        
        # If municipality code is not set (external mode), try to get it from station_municipality_code
        if not self.municipality_code and self.mode == MODE_EXTERNAL:
            self.municipality_code = entry.data.get("station_municipality_code")
        
        entry_options = entry.options or {}
        
        # Get update times from config or use defaults
        self.update_time_1 = entry_options.get(CONF_UPDATE_TIME_1, entry.data.get(CONF_UPDATE_TIME_1, DEFAULT_UPDATE_TIME_1)) or DEFAULT_UPDATE_TIME_1
        self.update_time_2 = entry_options.get(CONF_UPDATE_TIME_2, entry.data.get(CONF_UPDATE_TIME_2, DEFAULT_UPDATE_TIME_2)) or DEFAULT_UPDATE_TIME_2
        self.update_time_3 = entry_options.get(CONF_UPDATE_TIME_3, entry.data.get(CONF_UPDATE_TIME_3, "")) or ""
        
        # Get forecast settings
        self.enable_forecast_daily = entry_options.get(CONF_ENABLE_FORECAST_DAILY, entry.data.get(CONF_ENABLE_FORECAST_DAILY, True))
        if self.enable_forecast_daily is None:
            self.enable_forecast_daily = True
        self.enable_forecast_hourly = entry_options.get(CONF_ENABLE_FORECAST_HOURLY, entry.data.get(CONF_ENABLE_FORECAST_HOURLY, False))
        if self.enable_forecast_hourly is None:
            self.enable_forecast_hourly = False
        self.enable_smp_alerts = entry_options.get(
            CONF_ENABLE_SMP_ALERTS,
            entry.data.get(CONF_ENABLE_SMP_ALERTS, False),
        )
        if not isinstance(self.enable_smp_alerts, bool):
            self.enable_smp_alerts = False

        self._api_configuration_snapshot = self._get_api_configuration_snapshot(entry)
        
        # Get API base URL from options or use default
        api_base_url = entry_options.get(CONF_API_BASE_URL, DEFAULT_API_BASE_URL)
        
        # Get API key - now only from data
        api_key = entry.data.get(CONF_API_KEY)
        if not api_key:
            _LOGGER.error(
                "Entry '%s' is missing API key in data. Entry data keys: %s",
                entry.title,
                list(entry.data.keys()),
            )
            raise ValueError(f"Entry '{entry.title}' is missing API key. Please reconfigure this integration.")
        
        session = async_get_clientsession(hass)
        self.api = MeteocatAPI(
            api_key,
            session,
            api_base_url,
        )
        
        self.last_successful_update_time: datetime | None = None
        self.last_update_errors: set[str] = set()
        self.next_scheduled_update: datetime | None = None
        self._previous_next_update: datetime | None = None
        self._scheduled_update_remover = None
        self._retry_remover = None
        self._is_retry_update = False
        self._is_first_refresh = True
        self._skip_initial_api_update = False
        self._quotes_query_attempted = False
        
        # Station specific attributes
        self.station_data: dict[str, Any] = entry.data.get("_station_data", {})
        configured_comarca = entry.data.get(CONF_COMARCA_CODE)
        station_comarca_data = self.station_data.get("comarca", {})
        station_comarca = (
            station_comarca_data.get("codi")
            if isinstance(station_comarca_data, dict)
            else None
        )
        self.comarca_code = (
            str(configured_comarca or station_comarca)
            if configured_comarca or station_comarca is not None
            else None
        )
        self.last_forecast_update: datetime | None = None
        self.last_alert_update: datetime | None = None
        self.last_measurements_update: datetime | None = None
        self.next_forecast_update: datetime | None = None
        self.next_alert_update: datetime | None = None
        self._scheduled_alert_update_remover = None
        self._last_successful_forecast_data_update: datetime | None = None
        self._forecast_store: Store[dict[str, Any]] | None = None
        self._smp_state_store: Store[dict[str, Any]] | None = None
        
        name = f"{DOMAIN}_{entry.entry_id}"
        if self.mode == MODE_EXTERNAL and self.station_code:
            name = f"{DOMAIN}_{self.station_code}"
        elif self.mode == MODE_LOCAL:
            name = f"{DOMAIN}_forecast_{entry.entry_id}"

        coordinator_kwargs: dict[str, Any] = {
            "name": name,
            "update_interval": None,  # ⚠️ CRITICAL: Must be None to prevent quota exhaustion
        }
        supports_config_entry = (
            "config_entry" in inspect.signature(DataUpdateCoordinator.__init__).parameters
        )
        if supports_config_entry:
            coordinator_kwargs["config_entry"] = entry
        super().__init__(hass, _LOGGER, **coordinator_kwargs)
        self.config_entry = entry
        self.station_rule_manager = StationRuleManager(hass, entry)

    def _get_forecast_store(self) -> Store[dict[str, Any]]:
        """Create the forecast store only when persistence is needed."""
        if self._forecast_store is None:
            self._forecast_store = Store(
                self.hass,
                FORECAST_CACHE_VERSION,
                forecast_cache_store_key(self.entry.entry_id),
            )
        return self._forecast_store

    def _get_smp_state_store(self) -> Store[dict[str, Any]]:
        """Create the SMP state store only when persistence is needed."""
        if self._smp_state_store is None:
            self._smp_state_store = Store(
                self.hass,
                SMP_STATE_VERSION,
                smp_state_store_key(self.entry.entry_id),
            )
        return self._smp_state_store

    async def async_load_smp_state(self) -> None:
        """Restore the last successful SMP alert query and its current results."""
        state = await self._get_smp_state_store().async_load()
        if state is None:
            _LOGGER.info(
                "No persisted SMP alert state found for entry %s; "
                "startup will query alerts if they are enabled",
                self.entry.entry_id,
            )
            return
        if not isinstance(state, dict):
            _LOGGER.warning(
                "Ignoring invalid persisted SMP alert state for entry %s",
                self.entry.entry_id,
            )
            return

        updated_at_value = state.get("last_alert_update")
        if isinstance(updated_at_value, str):
            self.last_alert_update = dt_util.parse_datetime(updated_at_value)

        episodes = state.get("episodes")
        if not self.comarca_code:
            _LOGGER.warning(
                "Ignoring persisted SMP alert state for entry %s: no comarca is configured",
                self.entry.entry_id,
            )
            return
        if state.get("comarca_code") != self.comarca_code:
            _LOGGER.warning(
                "Ignoring persisted SMP alert state for entry %s: comarca does not match",
                self.entry.entry_id,
            )
            return
        if not isinstance(episodes, list) or not all(
            isinstance(episode, dict) for episode in episodes
        ):
            _LOGGER.warning(
                "Ignoring invalid persisted SMP episode data for entry %s",
                self.entry.entry_id,
            )
            return

        updated_at = self.last_alert_update
        if updated_at is None:
            _LOGGER.warning(
                "Ignoring persisted SMP alert state for entry %s: invalid timestamp",
                self.entry.entry_id,
            )
            return

        data = self.data.copy() if isinstance(self.data, dict) else {}
        data["smp_alerts"] = filter_smp_warnings(
            episodes,
            self.comarca_code,
            dt_util.utcnow(),
        )
        data["smp_alerts_updated_at"] = updated_at.isoformat()
        data["smp_alerts_error"] = None
        self.data = data
        _LOGGER.info(
            "Restored persisted SMP alert state for entry %s (%d episodes)",
            self.entry.entry_id,
            len(episodes),
        )

    async def async_save_smp_state(
        self, episodes: list[dict[str, Any]]
    ) -> None:
        """Persist the last successful SMP query and its source episodes."""
        await self._get_smp_state_store().async_save(
            {
                "last_alert_update": (
                    self.last_alert_update.isoformat()
                    if self.last_alert_update
                    else None
                ),
                "comarca_code": self.comarca_code,
                "episodes": episodes,
            }
        )
        _LOGGER.info(
            "Persisted SMP alert state for entry %s",
            self.entry.entry_id,
        )

    async def async_ensure_smp_alerts_initialized(self) -> None:
        """Fetch SMP alerts on startup only when no restored result is available."""
        if not self.enable_smp_alerts:
            return
        if (
            isinstance(self.data, dict)
            and isinstance(self.data.get("smp_alerts"), list)
        ):
            return

        await self.async_refresh_alerts()

    @staticmethod
    def _get_api_configuration_snapshot(entry: ConfigEntry) -> dict[str, Any]:
        """Return configuration values that affect API requests."""
        options = entry.options or {}
        data = entry.data
        return {
            CONF_MODE: data.get(CONF_MODE, MODE_EXTERNAL),
            CONF_API_KEY: data.get(CONF_API_KEY) or options.get(CONF_API_KEY),
            CONF_API_BASE_URL: options.get(CONF_API_BASE_URL, DEFAULT_API_BASE_URL),
            CONF_STATION_CODE: data.get(CONF_STATION_CODE),
            CONF_MUNICIPALITY_CODE: data.get(CONF_MUNICIPALITY_CODE),
            CONF_ENABLE_FORECAST_DAILY: options.get(
                CONF_ENABLE_FORECAST_DAILY,
                data.get(CONF_ENABLE_FORECAST_DAILY, True),
            ),
            CONF_ENABLE_FORECAST_HOURLY: options.get(
                CONF_ENABLE_FORECAST_HOURLY,
                data.get(CONF_ENABLE_FORECAST_HOURLY, False),
            ),
        }

    def requires_api_refresh_for_entry(self, entry: ConfigEntry) -> bool:
        """Check whether entry changes require fetching API data immediately."""
        current = self._get_api_configuration_snapshot(entry)
        if self.mode == MODE_LOCAL and current[CONF_MODE] == MODE_LOCAL:
            return any(
                current[key] != self._api_configuration_snapshot[key]
                for key in (
                    CONF_API_KEY,
                    CONF_API_BASE_URL,
                    CONF_MUNICIPALITY_CODE,
                )
            )
        return current != self._api_configuration_snapshot

    async def async_load_forecast_cache(self) -> bool:
        """Load a recent forecast cache for the configured municipality."""
        cached = await self._get_forecast_store().async_load()
        if not isinstance(cached, dict):
            _LOGGER.info(
                "No persisted forecast cache found for entry %s",
                self.entry.entry_id,
            )
            return False

        if cached.get("municipality_code") != self.municipality_code:
            _LOGGER.info(
                "Ignoring forecast cache for entry %s: municipality does not match",
                self.entry.entry_id,
            )
            return False

        updated_at_value = cached.get("updated_at")
        updated_at = (
            dt_util.parse_datetime(updated_at_value)
            if isinstance(updated_at_value, str)
            else None
        )
        if updated_at is None:
            _LOGGER.warning("Ignoring forecast cache with an invalid timestamp")
            return False

        updated_at = dt_util.as_utc(updated_at)
        age = dt_util.utcnow() - updated_at
        if age < timedelta(0) or age > FORECAST_CACHE_MAX_AGE:
            _LOGGER.info(
                "Ignoring forecast cache for entry %s: cache is outside its valid age",
                self.entry.entry_id,
            )
            return False

        forecast = cached.get("forecast")
        forecast_hourly = cached.get("forecast_hourly")
        if self.enable_forecast_daily and (
            not isinstance(forecast, dict) or not forecast
        ):
            _LOGGER.info(
                "Ignoring forecast cache for entry %s: daily forecast is missing",
                self.entry.entry_id,
            )
            return False
        if self.enable_forecast_hourly and (
            not isinstance(forecast_hourly, dict) or not forecast_hourly
        ):
            _LOGGER.info(
                "Ignoring forecast cache for entry %s: hourly forecast is missing",
                self.entry.entry_id,
            )
            return False

        self.data = {
            "station": self.station_data if self.mode == MODE_EXTERNAL else None,
            "municipality_code": self.municipality_code,
        }
        if isinstance(forecast, dict):
            self.data["forecast"] = forecast
        if isinstance(forecast_hourly, dict):
            self.data["forecast_hourly"] = forecast_hourly

        self.last_forecast_update = updated_at
        self._last_successful_forecast_data_update = updated_at
        _LOGGER.info(
            "Restored persisted forecast cache for entry %s",
            self.entry.entry_id,
        )
        return True

    def _has_fresh_forecast_cache(self) -> bool:
        """Check that all enabled forecasts have recent cached data."""
        if self.data is None or self._last_successful_forecast_data_update is None:
            return False

        age = dt_util.utcnow() - self._last_successful_forecast_data_update
        if age < timedelta(0) or age > FORECAST_CACHE_MAX_AGE:
            return False

        if self.enable_forecast_daily and (
            not isinstance(self.data.get("forecast"), dict)
            or not self.data.get("forecast")
        ):
            return False
        if self.enable_forecast_hourly and (
            not isinstance(self.data.get("forecast_hourly"), dict)
            or not self.data.get("forecast_hourly")
        ):
            return False
        return self.enable_forecast_daily or self.enable_forecast_hourly

    async def _async_save_forecast_cache(self, data: dict[str, Any]) -> None:
        """Persist the latest successful forecast response."""
        if self.municipality_code is None:
            return

        updated_at = dt_util.utcnow()
        self._last_successful_forecast_data_update = updated_at
        await self._get_forecast_store().async_save(
            {
            "municipality_code": self.municipality_code,
            "updated_at": updated_at.isoformat(),
            "forecast": (
                data.get("forecast") if self.enable_forecast_daily else None
            ),
            "forecast_hourly": (
                data.get("forecast_hourly")
                if self.enable_forecast_hourly
                else None
            ),
            }
        )

    @callback
    def _schedule_next_update(self) -> None:
        """Schedule the next automatic update."""
        if self._scheduled_update_remover:
            self._scheduled_update_remover()
            self._scheduled_update_remover = None
        
        now = dt_util.now()
        
        if self.mode == MODE_EXTERNAL:
            next_measurement_update = (
                now.replace(minute=0, second=0, microsecond=0)
                + timedelta(hours=1)
            )
            self.next_forecast_update = self._get_next_scheduled_time(now)
            scheduled_updates = [next_measurement_update]
            if (
                self.municipality_code
                and (self.enable_forecast_daily or self.enable_forecast_hourly)
                and self.next_forecast_update is not None
            ):
                scheduled_updates.append(self.next_forecast_update)
            next_update = min(scheduled_updates)
        else:
            # Local Mode: Scheduled times only
            next_update = self._get_next_scheduled_time(now)
        
        if not next_update:
            _LOGGER.warning("Could not calculate next update time. Automatic updates disabled.")
            self.next_scheduled_update = None
            return

        self.next_scheduled_update = next_update
        
        self._scheduled_update_remover = async_track_point_in_utc_time(
            self.hass,
            self._async_scheduled_update,
            dt_util.as_utc(next_update),
        )
        
        _LOGGER.info(
            "Scheduled next automatic update at %s (in %s)",
            next_update,
            next_update - now,
        )

    @callback
    def _schedule_next_alert_update(self) -> None:
        """Schedule the daily SMP alert update at 07:00 local time."""
        if self._scheduled_alert_update_remover:
            self._scheduled_alert_update_remover()
            self._scheduled_alert_update_remover = None

        if not self.enable_smp_alerts:
            self.next_alert_update = None
            return

        now = dt_util.now()
        next_update = now.replace(
            hour=SMP_ALERT_UPDATE_TIME.hour,
            minute=SMP_ALERT_UPDATE_TIME.minute,
            second=0,
            microsecond=0,
        )
        if next_update <= now:
            next_update += timedelta(days=1)

        self.next_alert_update = next_update
        self._scheduled_alert_update_remover = async_track_point_in_utc_time(
            self.hass,
            self._async_scheduled_alert_update,
            dt_util.as_utc(next_update),
        )
        _LOGGER.info("Scheduled next SMP alert update at %s", next_update)

    async def _async_scheduled_alert_update(self, now: datetime) -> None:
        """Run the daily alert-only update and schedule the next one."""
        _LOGGER.info("Running scheduled SMP alert update at %s", now)
        self._schedule_next_alert_update()
        await self.async_refresh_alerts()

    async def async_refresh_alerts(self, *, force: bool = False) -> None:
        """Fetch SMP warnings and refresh quotas without refreshing forecasts."""
        if not self.enable_smp_alerts and not force:
            return

        if not self.comarca_code:
            data = self.data.copy() if isinstance(self.data, dict) else {}
            data["smp_alerts_error"] = "No comarca is configured"
            self.async_set_updated_data(data)
            return

        alert_query_succeeded = False
        try:
            episodes = await self.api.get_smp_open_episodes()
        except MeteocatAuthError as err:
            _LOGGER.error("Authentication failed while fetching SMP alerts: %s", err)
            data = self.data.copy() if isinstance(self.data, dict) else {}
            data["smp_alerts_error"] = str(err)
        except (MeteocatAPIError, ClientError, ServerTimeoutError, asyncio.TimeoutError) as err:
            _LOGGER.warning("Error fetching SMP alerts: %s", err)
            data = self.data.copy() if isinstance(self.data, dict) else {}
            data["smp_alerts_error"] = str(err)
        else:
            data = self.data.copy() if isinstance(self.data, dict) else {}
            updated_at = dt_util.utcnow()
            self.last_alert_update = updated_at
            alert_query_succeeded = True
            data["smp_alerts"] = filter_smp_warnings(
                episodes,
                self.comarca_code,
                updated_at,
            )
            data["smp_alerts_updated_at"] = updated_at.isoformat()
            data["smp_alerts_error"] = None

        try:
            data["quotes"] = await self._async_fetch_quotes()
            data["quotes_updated_at"] = dt_util.utcnow().isoformat()
            data["quotes_error"] = None
        except Exception as err:
            _LOGGER.warning(
                "Error fetching quotes after SMP alert refresh: %s",
                err,
            )
            data["quotes_error"] = str(err)
        if alert_query_succeeded:
            await self.async_save_smp_state(episodes)
        self.async_set_updated_data(data)

    async def async_refresh_quotes(self) -> None:
        """Fetch API quotas and publish them without refreshing other data."""
        try:
            quotes = await self._async_fetch_quotes()
        except MeteocatAuthError as err:
            _LOGGER.error("Authentication failed while fetching quotes: %s", err)
            data = self.data.copy() if isinstance(self.data, dict) else {}
            data["quotes_error"] = str(err)
        except (
            MeteocatAPIError,
            ClientError,
            ServerTimeoutError,
            asyncio.TimeoutError,
        ) as err:
            _LOGGER.warning("Error fetching quotes: %s", err)
            data = self.data.copy() if isinstance(self.data, dict) else {}
            data["quotes_error"] = str(err)
        else:
            data = self.data.copy() if isinstance(self.data, dict) else {}
            data["quotes"] = quotes
            data["quotes_updated_at"] = dt_util.utcnow().isoformat()
            data["quotes_error"] = None

        self.async_set_updated_data(data)

    async def _async_fetch_quotes(self) -> dict[str, Any]:
        """Record a quota request attempt before calling the API."""
        self._quotes_query_attempted = True
        return await self.api.get_quotes()

    async def async_ensure_quotes_initialized(self) -> None:
        """Fetch quotes once if initial setup has not queried them yet."""
        if self._quotes_query_attempted:
            return

        if isinstance(self.data, dict) and self.data.get("quotes_updated_at"):
            return

        await self.async_refresh_quotes()

    def _get_next_scheduled_time(self, now: datetime) -> datetime | None:
        """Calculate the next scheduled time based on config."""
        today = now.date()
        
        update_times_list = [self.update_time_1, self.update_time_2]
        if self.update_time_3 and self.update_time_3.strip():
            update_times_list.append(self.update_time_3)
            
        update_datetimes = [
            dt_util.as_local(
                datetime.combine(today, time.fromisoformat(update_time))
            )
            for update_time in update_times_list
            if update_time and update_time.strip()
        ]
        
        next_time = None
        for update_dt in sorted(update_datetimes):
            if update_dt > now:
                next_time = update_dt
                break
        
        if next_time is None:
            tomorrow = today + timedelta(days=1)
            sorted_times = sorted([t for t in update_times_list if t and t.strip()])
            if sorted_times:
                next_time = dt_util.as_local(
                    datetime.combine(tomorrow, time.fromisoformat(sorted_times[0]))
                )
        
        return next_time

    async def _async_scheduled_update(self, now: datetime) -> None:
        """Handle scheduled update."""
        _LOGGER.info("Running scheduled update at %s", now)
        self._schedule_next_update()
        await self.async_request_refresh()

    async def async_shutdown(self) -> None:
        """Clean up when shutting down."""
        self.station_rule_manager.async_unload()
        if self._scheduled_update_remover:
            self._scheduled_update_remover()
            self._scheduled_update_remover = None
        if self._scheduled_alert_update_remover:
            self._scheduled_alert_update_remover()
            self._scheduled_alert_update_remover = None
        if self._retry_remover:
            self._retry_remover()
            self._retry_remover = None

    @callback
    def _is_retryable_error(self, error: Exception) -> bool:
        """Determine if an error is temporary and should trigger a retry."""
        if isinstance(error, MeteocatAuthError):
            return False
        if isinstance(error, MeteocatAPIError):
            return error.retryable
        if isinstance(error, (ServerTimeoutError, ClientError)):
            return True
        return False

    async def _schedule_retry_update(self, delay_seconds: int = 60) -> None:
        """Schedule a retry update after a delay."""
        if self._retry_remover:
            self._retry_remover()
            self._retry_remover = None
        
        retry_time = dt_util.utcnow() + timedelta(seconds=delay_seconds)
        _LOGGER.info("Scheduling retry update in %d seconds at %s", delay_seconds, retry_time)
        
        self._retry_remover = async_track_point_in_utc_time(
            self.hass,
            self._async_retry_update,
            retry_time,
        )

    async def _async_retry_update(self, now: datetime) -> None:
        """Handle retry update after a temporary failure."""
        _LOGGER.info("Running retry update at %s", now)
        self._is_retry_update = True
        try:
            await self.async_request_refresh()
        finally:
            self._is_retry_update = False
            self._retry_remover = None

    def _fire_events(self, current_next_update: datetime | None) -> None:
        """Fire events after update."""
        # Fire event if next update time changed
        if current_next_update != self._previous_next_update:
            next_update_event_data = {
                EVENT_ATTR_MODE: self.mode,
                EVENT_ATTR_TIMESTAMP: dt_util.now().isoformat(),
                EVENT_ATTR_NEXT_UPDATE: current_next_update.isoformat() if current_next_update else None,
                EVENT_ATTR_PREVIOUS_UPDATE: self._previous_next_update.isoformat() if self._previous_next_update else None,
            }
            
            if self.mode == MODE_EXTERNAL and self.station_code:
                next_update_event_data[EVENT_ATTR_STATION_CODE] = self.station_code
            
            if self.municipality_code:
                next_update_event_data[EVENT_ATTR_MUNICIPALITY_CODE] = self.municipality_code
            
            try:
                device_registry = dr.async_get(self.hass)
                device = _get_device_for_entry(device_registry, self.entry.entry_id)
                if device and device.id:
                    next_update_event_data["device_id"] = device.id
            except (AttributeError, ValueError) as err:
                _LOGGER.debug("Could not get device_id: %s", err)
            
            self.hass.bus.fire(EVENT_NEXT_UPDATE_CHANGED, next_update_event_data)
            self._previous_next_update = current_next_update
        
        # Fire event to notify about data update
        event_data = {
            EVENT_ATTR_MODE: self.mode,
            EVENT_ATTR_TIMESTAMP: dt_util.now().isoformat(),
        }
        
        if self.mode == MODE_EXTERNAL and self.station_code:
            event_data[EVENT_ATTR_STATION_CODE] = self.station_code
        
        if self.municipality_code:
            event_data[EVENT_ATTR_MUNICIPALITY_CODE] = self.municipality_code
        
        try:
            device_registry = dr.async_get(self.hass)
            device = _get_device_for_entry(device_registry, self.entry.entry_id)
            if device and device.id:
                event_data["device_id"] = device.id
        except (AttributeError, ValueError) as err:
            _LOGGER.debug("Could not get device_id: %s", err)
        
        self.hass.bus.fire(EVENT_DATA_UPDATED, event_data)

    async def async_refresh_measurements(self) -> None:
        """Force refresh of measurements only."""
        self._force_measurements = True
        await self.async_request_refresh()

    async def async_refresh_forecast(self) -> None:
        """Force refresh of forecast only."""
        self._force_forecast = True
        await self.async_request_refresh()

    def _should_fetch_forecast(self) -> bool:
        """Check if forecast should be fetched based on current time."""
        if self._is_first_refresh and self._has_fresh_forecast_cache():
            _LOGGER.debug("Skipping startup forecast fetch because cached data is recent")
            return False

        missing_daily = self.enable_forecast_daily and not (
            self.data and isinstance(self.data.get("forecast"), dict)
            and self.data.get("forecast")
        )
        missing_hourly = self.enable_forecast_hourly and not (
            self.data and isinstance(self.data.get("forecast_hourly"), dict)
            and self.data.get("forecast_hourly")
        )
        if self._is_first_refresh or missing_daily or missing_hourly:
            _LOGGER.debug("Fetching forecast because data is missing or first refresh")
            return True
            
        now = dt_util.now()
        
        update_times = [self.update_time_1, self.update_time_2]
        if self.update_time_3:
            update_times.append(self.update_time_3)
            
        for time_str in update_times:
            if not time_str:
                continue
            try:
                update_time = time.fromisoformat(time_str)
                if (now.hour, now.minute) == (update_time.hour, update_time.minute):
                    _LOGGER.debug(
                        "Fetching forecast because time %s matches update time %s",
                        now.strftime("%H:%M"),
                        time_str,
                    )
                    return True
            except ValueError:
                continue
        
        _LOGGER.debug("Not fetching forecast. Hour %s does not match any update time %s", now.hour, update_times)
        return False

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch all data (External + Local)."""

        if self._skip_initial_api_update:
            self._skip_initial_api_update = False
            self._is_first_refresh = False
            self.last_update_errors = set()
            if self.data is not None:
                return self.data.copy()
            return {
                "station": self.station_data if self.mode == MODE_EXTERNAL else None,
                "municipality_code": self.municipality_code,
            }
        
        # Check forced update flags
        force_measurements = getattr(self, "_force_measurements", False)
        force_forecast = getattr(self, "_force_forecast", False)
        
        # Reset flags
        self._force_measurements = False
        self._force_forecast = False
        self.last_update_errors = set()
        
        try:
            tasks = {}
            
            # Determine what to fetch
            fetch_measurements = False
            fetch_forecast = False
            
            if self.mode == MODE_EXTERNAL:
                if force_measurements or force_forecast:
                    # Manual update via specific button
                    fetch_measurements = force_measurements
                    fetch_forecast = force_forecast
                else:
                    # Scheduled or generic update
                    fetch_measurements = True
                    fetch_forecast = self._should_fetch_forecast()
            else:
                missing_daily = self.enable_forecast_daily and not (
                    self.data and isinstance(self.data.get("forecast"), dict)
                    and self.data.get("forecast")
                )
                missing_hourly = self.enable_forecast_hourly and not (
                    self.data and isinstance(self.data.get("forecast_hourly"), dict)
                    and self.data.get("forecast_hourly")
                )
                fetch_forecast = (
                    force_forecast
                    or not self._is_first_refresh
                    or missing_daily
                    or missing_hourly
                )
                fetch_measurements = False
            
            if self.mode == MODE_EXTERNAL and self.station_code and fetch_measurements:
                tasks["measurements"] = self.api.get_station_measurements(self.station_code)
                
                entry_updates = {}
                if not self.station_data:
                    stations = await self.api.get_stations()
                    for station in stations:
                        if station.get("codi") == self.station_code:
                            self.station_data = station
                            break
                    if self.station_data:
                        entry_updates["_station_data"] = self.station_data
                
                if not self.municipality_code and self.station_data:
                    self.municipality_code = await self.api.find_municipality_for_station(
                        self.station_data
                    )
                    if self.municipality_code:
                        entry_updates["station_municipality_code"] = self.municipality_code
                
                if entry_updates:
                    new_data = {**self.entry.data, **entry_updates}
                    if new_data != self.entry.data:
                        self.hass.config_entries.async_update_entry(
                            self.entry,
                            data=new_data
                        )
            
            if self.municipality_code and fetch_forecast:
                if self.enable_forecast_daily:
                    tasks["forecast"] = self.api.get_municipal_forecast(
                        self.municipality_code
                    )
                if self.enable_forecast_hourly:
                    tasks["forecast_hourly"] = self.api.get_hourly_forecast(
                        self.municipality_code
                    )
                
                # Update last forecast update time if we are attempting to fetch
                self.last_forecast_update = dt_util.utcnow()
            
            results = await asyncio.gather(*tasks.values(), return_exceptions=True)
            
            # Initialize data with previous values if available to preserve forecast
            data: dict[str, Any] = self.data.copy() if self.data else {
                "station": self.station_data if self.mode == MODE_EXTERNAL else None,
                "municipality_code": self.municipality_code,
            }
            
            has_retryable_error = False
            measurements_updated = False
            for key, result in zip(tasks.keys(), results):
                if isinstance(result, Exception):
                    _LOGGER.warning("Error fetching %s: %s", key, result)
                    self.last_update_errors.add(key)
                    if isinstance(result, MeteocatAuthError):
                        raise result
                    # If fetch failed, keep old data if available, or set to None
                    if key not in data:
                        data[key] = None
                    
                    if not self._is_retry_update and self._is_retryable_error(result):
                        has_retryable_error = True
                else:
                    if result is None or (
                        isinstance(result, (dict, list)) and not result
                    ):
                        self.last_update_errors.add(key)
                        if key not in data:
                            data[key] = None
                        continue
                    data[key] = result
                    if key == "measurements":
                        self.last_measurements_update = dt_util.utcnow()
                        measurements_updated = True
            
            forecast_was_queried = any(
                key in tasks for key in ("forecast", "forecast_hourly")
            )
            should_fetch_quotes = forecast_was_queried or (
                not self._is_retry_update
                and (fetch_measurements or not data.get("quotes"))
            )

            if should_fetch_quotes:
                try:
                    data["quotes"] = await self._async_fetch_quotes()
                    data["quotes_updated_at"] = dt_util.utcnow().isoformat()
                    data["quotes_error"] = None
                except MeteocatAPIError as err:
                    self.last_update_errors.add("quotes")
                    data["quotes_error"] = str(err)
                    if "429" in str(err) or "Rate limit exceeded" in str(err):
                        _LOGGER.warning("Quota exceeded (429). Setting remaining requests to 0.")
                        # If we have previous quotes, use them as a template but set remaining to 0
                        old_quotes = data.get("quotes")
                        if old_quotes and isinstance(old_quotes, dict) and "plans" in old_quotes:
                            new_plans = []
                            for plan in old_quotes.get("plans", []):
                                new_plan = plan.copy()
                                new_plan["consultesRestants"] = 0
                                new_plans.append(new_plan)
                            data["quotes"] = {
                                "client": old_quotes.get("client", {}),
                                "plans": new_plans
                            }
                        else:
                            _LOGGER.warning("Quota exceeded and no previous data available to construct zero-quota state.")
                            if "quotes" not in data:
                                data["quotes"] = None
                    else:
                        _LOGGER.warning("Error fetching quotes: %s", err)
                        # Keep old quotes if available
                        if "quotes" not in data:
                            data["quotes"] = None
                except Exception as err:
                    self.last_update_errors.add("quotes")
                    data["quotes_error"] = str(err)
                    _LOGGER.warning("Error fetching quotes: %s", err)
                    # Keep old quotes if available
                    if "quotes" not in data:
                        data["quotes"] = None
            elif "quotes" not in data:
                data["quotes"] = None

            forecast_results = {
                key: result
                for key, result in zip(tasks.keys(), results)
                if key in ("forecast", "forecast_hourly")
            }
            if forecast_results and all(
                isinstance(result, dict) and result
                for result in forecast_results.values()
            ):
                await self._async_save_forecast_cache(data)
            
            if has_retryable_error:
                _LOGGER.warning("Retryable error detected, scheduling retry in 60 seconds")
                await self._schedule_retry_update(delay_seconds=60)
                raise UpdateFailed("Temporary error - retry scheduled")
            
            critical_fields = []
            if self.mode == MODE_EXTERNAL and fetch_measurements:
                critical_fields.append("measurements")
            if fetch_forecast and self.municipality_code and self.mode != MODE_LOCAL:
                if self.enable_forecast_daily:
                    critical_fields.append("forecast")
                if self.enable_forecast_hourly:
                    critical_fields.append("forecast_hourly")
            
            missing_data = [field for field in critical_fields if data.get(field) is None]
            if missing_data:
                error_msg = f"Missing critical data: {', '.join(missing_data)}"
                if self._is_first_refresh:
                    _LOGGER.warning(
                        "%s - Setup will complete, data will be fetched on next scheduled update",
                        error_msg
                    )
                else:
                    _LOGGER.error(error_msg)
                    raise UpdateFailed(error_msg)
            
            if measurements_updated:
                self.station_rule_manager.process_external_measurements(
                    data.get("measurements")
                )

            self._is_first_refresh = False
            if not self.last_update_errors:
                self._fire_events(self.next_scheduled_update)
                self.last_successful_update_time = dt_util.utcnow()
            return data
        
        except MeteocatAuthError as err:
            _LOGGER.error("Authentication failed: %s", err)
            raise ConfigEntryAuthFailed(f"Authentication failed: {err}") from err
        
        except (MeteocatAPIError, ClientError, ServerTimeoutError, asyncio.TimeoutError) as err:
            if not self._is_retry_update and self._is_retryable_error(err):
                _LOGGER.warning("Retryable error: %s. Scheduling retry in 60 seconds", err)
                await self._schedule_retry_update(delay_seconds=60)
                raise UpdateFailed(f"Temporary error - retry scheduled: {err}") from err
            raise UpdateFailed(f"Error communicating with Meteocat API: {err}") from err

# Alias for backward compatibility (if needed by tests, but we should update tests)
MeteocatBaseCoordinator = MeteocatCoordinator
MeteocatForecastCoordinator = MeteocatCoordinator
MeteocatLegacyCoordinator = MeteocatCoordinator

if TYPE_CHECKING:
    MeteocatConfigEntry = ConfigEntry[MeteocatCoordinator]
else:
    MeteocatConfigEntry = ConfigEntry
