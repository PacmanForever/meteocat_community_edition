"""Tests for persistent forecast caching across Home Assistant restarts."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.util import dt as dt_util

from custom_components.meteocat_community_edition import (
    async_remove_entry,
    async_unload_entry,
)
from custom_components.meteocat_community_edition.const import (
    CONF_API_KEY,
    CONF_ENABLE_FORECAST_DAILY,
    CONF_ENABLE_FORECAST_HOURLY,
    CONF_MODE,
    CONF_MUNICIPALITY_CODE,
    CONF_STATION_CODE,
    DOMAIN,
    MODE_EXTERNAL,
    MODE_LOCAL,
)
from custom_components.meteocat_community_edition.coordinator import (
    FORECAST_CACHE_MAX_AGE,
    FORECAST_CACHE_VERSION,
    MeteocatCoordinator,
    forecast_cache_store_key,
)
from custom_components.meteocat_community_edition.sensor import MeteocatLastUpdateSensor
from homeassistant.helpers.storage import Store

_UNSET = object()


def make_entry(mode: str = MODE_LOCAL) -> MagicMock:
    """Create a config entry for forecast cache tests."""
    entry = MagicMock()
    entry.entry_id = "forecast_cache_test"
    entry.data = {
        CONF_API_KEY: "test_key",
        CONF_MODE: mode,
        CONF_MUNICIPALITY_CODE: "080193",
        CONF_ENABLE_FORECAST_DAILY: True,
        CONF_ENABLE_FORECAST_HOURLY: False,
    }
    if mode == MODE_EXTERNAL:
        entry.data[CONF_STATION_CODE] = "YM"
        entry.data["_station_data"] = {"codi": "YM"}
    entry.options = {}
    return entry


def make_api() -> MagicMock:
    """Create an API mock with successful responses."""
    api = MagicMock()
    api.get_municipal_forecast = AsyncMock(return_value={"dies": [{"data": "today"}]})
    api.get_hourly_forecast = AsyncMock(return_value={"dies": [{"data": "today"}]})
    api.get_station_measurements = AsyncMock(
        return_value=[{"codi": "YM", "variables": []}]
    )
    api.get_stations = AsyncMock(return_value=[])
    api.get_quotes = AsyncMock(return_value={"plans": []})
    api.get_smp_open_episodes = AsyncMock(return_value=[])
    api.find_municipality_for_station = AsyncMock(return_value=None)
    return api


async def store_forecast_cache(
    hass,
    entry: MagicMock,
    *,
    updated_at=None,
    municipality_code: str = "080193",
    forecast=_UNSET,
    forecast_hourly=None,
) -> Store:
    """Write a cache fixture to Home Assistant storage."""
    store = Store(
        hass,
        FORECAST_CACHE_VERSION,
        forecast_cache_store_key(entry.entry_id),
    )
    await store.async_save(
        {
            "municipality_code": municipality_code,
            "updated_at": (updated_at or dt_util.utcnow()).isoformat(),
            "forecast": (
                {"dies": [{"data": "today"}]}
                if forecast is _UNSET
                else forecast
            ),
            "forecast_hourly": forecast_hourly,
        }
    )
    return store


@pytest.mark.asyncio
async def test_successful_forecast_is_persisted_and_restored(hass):
    """A successful API response is available after creating a new coordinator."""
    entry = make_entry()
    coordinator = MeteocatCoordinator(hass, entry)
    coordinator.api = make_api()
    coordinator._is_first_refresh = False

    await coordinator._async_update_data()

    stored = await coordinator._forecast_store.async_load()
    assert stored["municipality_code"] == "080193"
    assert stored["forecast"] == {"dies": [{"data": "today"}]}
    assert stored["forecast_hourly"] is None
    assert dt_util.parse_datetime(stored["updated_at"]) is not None

    restarted_coordinator = MeteocatCoordinator(hass, entry)
    assert await restarted_coordinator.async_load_forecast_cache() is True
    assert restarted_coordinator.data["forecast"] == stored["forecast"]
    assert restarted_coordinator.last_forecast_update is not None


@pytest.mark.asyncio
async def test_fresh_local_cache_skips_forecast_api_on_startup(hass):
    """A fresh local forecast cache avoids a duplicate startup forecast call."""
    entry = make_entry()
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    coordinator.api = api
    await store_forecast_cache(
        hass,
        entry,
        updated_at=dt_util.utcnow() - FORECAST_CACHE_MAX_AGE + timedelta(minutes=1),
    )

    assert await coordinator.async_load_forecast_cache() is True
    data = await coordinator._async_update_data()

    assert data["forecast"] is not None
    api.get_municipal_forecast.assert_not_called()
    api.get_hourly_forecast.assert_not_called()
    api.get_quotes.assert_awaited_once()


@pytest.mark.asyncio
async def test_local_forecast_timestamp_survives_restart_without_forecast_query(hass):
    """The local forecast sensor retains the cached time after startup."""
    entry = make_entry()
    cached_at = dt_util.utcnow() - timedelta(minutes=20)
    await store_forecast_cache(hass, entry, updated_at=cached_at)
    coordinator = MeteocatCoordinator(hass, entry)
    coordinator.api = make_api()
    assert await coordinator.async_load_forecast_cache()
    sensor = MeteocatLastUpdateSensor(
        coordinator, entry, "Barcelona", "Barcelona", MODE_LOCAL
    )

    await coordinator._async_update_data()

    coordinator.api.get_municipal_forecast.assert_not_awaited()
    coordinator.api.get_hourly_forecast.assert_not_awaited()
    coordinator.api.get_quotes.assert_awaited_once()
    assert coordinator.last_successful_update_time != cached_at
    assert sensor.native_value == cached_at


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", [MODE_LOCAL, MODE_EXTERNAL])
async def test_first_refresh_fetches_missing_forecast_but_not_smp_alerts(hass, mode):
    """Startup fetches missing forecasts, while SMP alerts are initialized separately."""
    entry = make_entry(mode)
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    coordinator.api = api

    await coordinator._async_update_data()

    api.get_municipal_forecast.assert_awaited_once_with("080193")
    api.get_hourly_forecast.assert_not_awaited()
    api.get_smp_open_episodes.assert_not_awaited()
    assert coordinator.last_forecast_update is not None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("cache_age", "cache_municipality"),
    [
        (None, "080193"),
        (FORECAST_CACHE_MAX_AGE + timedelta(seconds=1), "080193"),
        (timedelta(hours=1), "080194"),
    ],
    ids=("missing-cache", "expired-cache", "different-municipality"),
)
async def test_missing_stale_or_mismatched_cache_fetches_forecast(
    hass, cache_age, cache_municipality
):
    """A scheduled update refreshes missing, expired, or mismatched cache data."""
    entry = make_entry()
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    coordinator.api = api
    if cache_age is not None:
        await store_forecast_cache(
            hass,
            entry,
            updated_at=dt_util.utcnow() - cache_age,
            municipality_code=cache_municipality,
        )

    assert await coordinator.async_load_forecast_cache() is False
    coordinator._is_first_refresh = False
    await coordinator._async_update_data()

    api.get_municipal_forecast.assert_awaited_once_with("080193")


@pytest.mark.asyncio
async def test_cache_exactly_eight_hours_old_is_accepted(hass):
    """The cache remains valid through the eight-hour boundary."""
    entry = make_entry()
    coordinator = MeteocatCoordinator(hass, entry)
    now = dt_util.utcnow()
    with patch(
        "custom_components.meteocat_community_edition.coordinator.dt_util.utcnow",
        return_value=now,
    ):
        await store_forecast_cache(
            hass,
            entry,
            updated_at=now - FORECAST_CACHE_MAX_AGE,
        )
        assert await coordinator.async_load_forecast_cache() is True
        assert coordinator._has_fresh_forecast_cache() is True


@pytest.mark.asyncio
async def test_fresh_hourly_only_cache_is_accepted(hass):
    """Cache validation follows the forecasts enabled for the entry."""
    entry = make_entry()
    entry.data[CONF_ENABLE_FORECAST_DAILY] = False
    entry.data[CONF_ENABLE_FORECAST_HOURLY] = True
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    coordinator.api = api
    await store_forecast_cache(
        hass,
        entry,
        forecast=None,
        forecast_hourly={"dies": [{"data": "today"}]},
    )

    assert await coordinator.async_load_forecast_cache() is True
    await coordinator._async_update_data()

    api.get_municipal_forecast.assert_not_called()
    api.get_hourly_forecast.assert_not_called()


@pytest.mark.asyncio
async def test_cache_missing_an_enabled_forecast_is_rejected(hass):
    """All enabled forecast types must be present in a reusable cache."""
    entry = make_entry()
    entry.data[CONF_ENABLE_FORECAST_HOURLY] = True
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    coordinator.api = api
    await store_forecast_cache(
        hass,
        entry,
        forecast_hourly=None,
    )

    assert await coordinator.async_load_forecast_cache() is False
    coordinator._is_first_refresh = False
    await coordinator._async_update_data()

    api.get_municipal_forecast.assert_awaited_once_with("080193")
    api.get_hourly_forecast.assert_awaited_once_with("080193")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "updated_at",
    [None, "not-a-date", (dt_util.utcnow() + timedelta(hours=1)).isoformat()],
    ids=("missing", "malformed", "future"),
)
async def test_invalid_cache_timestamp_is_rejected(hass, updated_at):
    """Invalid or future timestamps cannot be used to skip startup requests."""
    entry = make_entry()
    coordinator = MeteocatCoordinator(hass, entry)
    stored = {
        "municipality_code": "080193",
        "updated_at": updated_at,
        "forecast": {"dies": [{"data": "today"}]},
        "forecast_hourly": None,
    }
    coordinator._get_forecast_store().async_load = AsyncMock(return_value=stored)

    assert await coordinator.async_load_forecast_cache() is False


@pytest.mark.asyncio
async def test_empty_forecast_response_is_not_persisted(hass):
    """An empty API response does not become a cacheable prior forecast."""
    entry = make_entry()
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    api.get_municipal_forecast.return_value = None
    coordinator.api = api
    coordinator._is_first_refresh = False

    await coordinator._async_update_data()

    store = Store(
        hass,
        FORECAST_CACHE_VERSION,
        forecast_cache_store_key(entry.entry_id),
    )
    assert await store.async_load() is None


@pytest.mark.asyncio
async def test_partial_forecast_response_is_not_persisted(hass):
    """A partial response cannot make an incomplete cache appear fresh."""
    entry = make_entry()
    entry.data[CONF_ENABLE_FORECAST_HOURLY] = True
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    api.get_hourly_forecast.return_value = None
    coordinator.api = api
    coordinator._is_first_refresh = False

    await coordinator._async_update_data()

    store = Store(
        hass,
        FORECAST_CACHE_VERSION,
        forecast_cache_store_key(entry.entry_id),
    )
    assert await store.async_load() is None


@pytest.mark.asyncio
async def test_external_startup_refreshes_measurements_but_reuses_forecast(hass):
    """External mode keeps current station measurements fresh on startup."""
    entry = make_entry(MODE_EXTERNAL)
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    coordinator.api = api
    await store_forecast_cache(hass, entry)

    assert await coordinator.async_load_forecast_cache() is True
    await coordinator._async_update_data()

    api.get_station_measurements.assert_awaited_once_with("YM")
    api.get_municipal_forecast.assert_not_called()
    api.get_hourly_forecast.assert_not_called()
    api.get_quotes.assert_awaited_once()


@pytest.mark.asyncio
async def test_local_startup_reuses_fresh_forecast_cache(hass):
    """Local mode reuses recent forecast data during startup."""
    entry = make_entry()
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    coordinator.api = api
    await store_forecast_cache(hass, entry)

    assert await coordinator.async_load_forecast_cache() is True
    await coordinator._async_update_data()

    api.get_municipal_forecast.assert_not_awaited()
    api.get_hourly_forecast.assert_not_awaited()
    api.get_quotes.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_scheduled_local_update_still_fetches_forecast_with_fresh_cache(hass):
    """The startup cache rule does not suppress scheduled local forecasts."""
    entry = make_entry()
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    coordinator.api = api
    await store_forecast_cache(hass, entry)
    assert await coordinator.async_load_forecast_cache() is True
    coordinator._is_first_refresh = False

    await coordinator._async_update_data()

    api.get_municipal_forecast.assert_awaited_once_with("080193")


@pytest.mark.asyncio
async def test_scheduled_external_update_still_fetches_forecast_with_fresh_cache(hass):
    """The startup cache rule does not suppress configured external forecasts."""
    entry = make_entry(MODE_EXTERNAL)
    coordinator = MeteocatCoordinator(hass, entry)
    api = make_api()
    coordinator.api = api
    await store_forecast_cache(hass, entry)
    assert await coordinator.async_load_forecast_cache() is True
    coordinator._is_first_refresh = False

    with patch(
        "custom_components.meteocat_community_edition.coordinator.dt_util.now",
        return_value=datetime(2026, 11, 29, 6, tzinfo=timezone.utc),
    ):
        await coordinator._async_update_data()

    api.get_station_measurements.assert_awaited_once_with("YM")
    api.get_municipal_forecast.assert_awaited_once_with("080193")


@pytest.mark.asyncio
async def test_entry_removal_deletes_forecast_cache(hass):
    """Deleting an integration entry removes its persistent forecast file."""
    entry = make_entry()
    store = await store_forecast_cache(hass, entry)
    assert await store.async_load() is not None

    await async_remove_entry(hass, entry)

    assert not Path(store.path).exists()


@pytest.mark.asyncio
async def test_unloading_entry_keeps_forecast_cache(hass):
    """A reload/unload must not delete the persistent forecast file."""
    entry = make_entry()
    store = await store_forecast_cache(hass, entry)
    coordinator = MagicMock()
    coordinator.async_shutdown = AsyncMock()
    entry.runtime_data = coordinator

    with patch.object(
        hass.config_entries,
        "async_unload_platforms",
        new=AsyncMock(return_value=True),
    ):
        await async_unload_entry(hass, entry)

    assert await store.async_load() is not None
