"""Tests for quota update logic in coordinator."""
import sys
import os
import logging
from unittest.mock import AsyncMock, MagicMock, patch

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import pytest
from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.util import dt as dt_util

from custom_components.meteocat_community_edition.button import (
    MeteocatRefreshAlertsButton,
    MeteocatRefreshQuotesButton,
)
from custom_components.meteocat_community_edition.coordinator import (
    MeteocatAPIError,
    MeteocatAuthError,
    MeteocatCoordinator,
)
from custom_components.meteocat_community_edition.const import (
    CONF_ENABLE_SMP_ALERTS,
    MODE_EXTERNAL,
    MODE_LOCAL,
)
from custom_components.meteocat_community_edition.sensor import (
    MeteocatEstimatedDaysRemainingSensor,
    MeteocatLastQuotesUpdateSensor,
    MeteocatQuotaSensor,
    MeteocatQuotaSummarySensor,
)

# Patch device_registry globally for all tests in this file
@pytest.fixture(autouse=True)
def patch_device_registry():
    """Patch device_registry for tests that call _async_update_data."""
    mock_device = MagicMock()
    mock_device.id = "test_device_id"
    
    with patch('custom_components.meteocat_community_edition.coordinator.dr.async_get') as mock_dr:
        mock_registry = MagicMock()
        mock_registry.async_get_device.return_value = mock_device
        mock_dr.return_value = mock_registry
        yield

@pytest.fixture
def mock_hass():
    """Create a mock Home Assistant instance."""
    hass = MagicMock()
    hass.bus = MagicMock()
    hass.bus.fire = MagicMock()
    return hass

@pytest.fixture
def mock_api():
    """Create a mock API client."""
    api = MagicMock()
    api.get_station_measurements = AsyncMock(return_value=[
        {
            "codi": "YM",
            "variables": [{"codi": 32, "lectures": [{"valor": 15.5}]}]
        }
    ])
    api.get_stations = AsyncMock(return_value=[
        {"codi": "YM", "nom": "Granollers", "coordenades": {"latitud": 41.6, "longitud": 2.3}}
    ])
    api.get_municipal_forecast = AsyncMock(return_value={
        "dies": [{"data": "2025-01-07", "variables": {"tmin": 5, "tmax": 15}}]
    })
    api.get_hourly_forecast = AsyncMock(return_value={})
    api.find_municipality_for_station = AsyncMock(return_value="081131")
    api.get_quotes = AsyncMock(return_value={
        "client": {"nom": "Test"}, 
        "plans": [{"nom": "p1", "consultesRestants": 100}]
    })
    return api

@pytest.fixture
def mock_entry():
    """Create a mock config entry."""
    entry = MagicMock()
    entry.data = {
        "api_key": "test_api_key",
        "mode": MODE_EXTERNAL,
        "station_code": "YM",
        # intentionally leaving out station_data to force get_stations if needed, 
        # but for these tests we might want to avoid it to simplify.
        # But coordinator calls get_stations if not present.
    }
    entry.options = {}
    return entry


@pytest.mark.parametrize("config_location", ["data", "options"])
def test_coordinator_reads_smp_alert_setting(mock_hass, mock_entry, config_location):
    """Load the SMP alerts setting from its stored config location."""
    config = mock_entry.data if config_location == "data" else mock_entry.options
    config[CONF_ENABLE_SMP_ALERTS] = True

    coordinator = MeteocatCoordinator(mock_hass, mock_entry)

    assert coordinator.enable_smp_alerts is True


@pytest.mark.asyncio
async def test_quotes_updated_when_fetching_measurements(mock_hass, mock_api, mock_entry):
    """Test that quotes are fetched when measurements are fetched, even if forecast is not."""
    coordinator = MeteocatCoordinator(mock_hass, mock_entry)
    coordinator.api = mock_api
    
    # Pre-load data with existing quotes
    coordinator.data = {
        "forecast": {"existing": "data"},
        "quotes": {"plans": [{"nom": "p1", "consultesRestants": 999}]}
    }
    
    # Configure to fetch measurements BUT skip forecast
    coordinator._force_measurements = True
    coordinator._force_forecast = False
    
    # Avoid first refresh logic
    coordinator._is_first_refresh = False
    
    # Execute update
    with patch.object(coordinator, '_should_fetch_forecast', return_value=False):
        await coordinator._async_update_data()
    
    # Verify get_quotes was called
    mock_api.get_quotes.assert_called()

@pytest.mark.asyncio
async def test_quotes_updated_when_fetching_forecast(mock_hass, mock_api, mock_entry):
    """Test that quotes are fetched when forecast is fetched."""
    coordinator = MeteocatCoordinator(mock_hass, mock_entry)
    coordinator.api = mock_api
    mock_api.get_quotes.return_value = {
        "client": {"nom": "Test"},
        "plans": [{"nom": "Predicció_100", "consultesRestants": 100}],
    }
    
    # Pre-load data with existing quotes
    coordinator.data = {
        "forecast": {"existing": "data"},
        "quotes": {"plans": [{"nom": "p1", "consultesRestants": 999}]}
    }
    
    # Configure to fetch forecast BUT skip measurements (e.g. manual forecast refresh)
    coordinator._force_measurements = False
    coordinator._force_forecast = True
    coordinator.municipality_code = "081131"
    
    # Execute update
    data = await coordinator._async_update_data()
    
    # Verify get_quotes was called
    mock_api.get_quotes.assert_called()
    assert data["quotes"]["plans"][0]["consultesRestants"] == 100

@pytest.mark.asyncio
async def test_quotes_not_fetched_on_measurement_only_retry(mock_hass, mock_api, mock_entry):
    """Skip quota refresh on measurement-only retries."""
    coordinator = MeteocatCoordinator(mock_hass, mock_entry)
    coordinator.api = mock_api
    
    # Simulate Retry Mode
    coordinator._is_retry_update = True
    
    # Execute update
    with patch.object(coordinator, "_should_fetch_forecast", return_value=False):
        await coordinator._async_update_data()
    
    # Verify get_quotes was NOT called
    mock_api.get_quotes.assert_not_called()


@pytest.mark.asyncio
async def test_quotes_refreshed_on_forecast_retry(mock_hass, mock_api, mock_entry):
    """Refresh quotas when a forecast request is retried."""
    coordinator = MeteocatCoordinator(mock_hass, mock_entry)
    coordinator.api = mock_api
    coordinator.municipality_code = "081131"
    coordinator._is_retry_update = True
    coordinator._force_forecast = True

    await coordinator._async_update_data()

    mock_api.get_municipal_forecast.assert_awaited_once_with("081131")
    mock_api.get_quotes.assert_awaited_once_with()


@pytest.mark.asyncio
async def test_manual_quotes_refresh_updates_only_quotes(
    mock_hass, mock_api, mock_entry
):
    """A manual quote refresh publishes API values without fetching other data."""
    coordinator = MeteocatCoordinator(mock_hass, mock_entry)
    coordinator.api = mock_api
    previous_alerts = [{"meteor": "Vent"}]
    coordinator.data = {
        "forecast": {"existing": "forecast"},
        "smp_alerts": previous_alerts,
        "quotes": {"plans": [{"nom": "Predicció", "consultesRestants": 99}]},
    }
    new_quotes = {
        "plans": [{"nom": "Predicció", "consultesRestants": 98}]
    }
    mock_api.get_quotes.return_value = new_quotes

    with patch.object(coordinator, "async_set_updated_data") as set_updated_data:
        await coordinator.async_refresh_quotes()

    mock_api.get_quotes.assert_awaited_once_with()
    mock_api.get_municipal_forecast.assert_not_awaited()
    mock_api.get_hourly_forecast.assert_not_awaited()
    mock_api.get_station_measurements.assert_not_awaited()
    updated_data = set_updated_data.call_args.args[0]
    assert updated_data["quotes"] == new_quotes
    assert updated_data["quotes_updated_at"] is not None
    assert updated_data["quotes_error"] is None
    assert updated_data["forecast"] == {"existing": "forecast"}
    assert updated_data["smp_alerts"] == previous_alerts
    assert coordinator._quotes_query_attempted is True


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", [MODE_LOCAL, MODE_EXTERNAL])
@pytest.mark.parametrize("refresh_alerts", [False, True])
async def test_manual_refresh_publishes_quota_entity_states(
    hass, mock_api, mock_entry, mode, refresh_alerts
):
    """Publish returned quota values to HA after either manual refresh."""
    mock_entry.data["mode"] = mode
    coordinator = MeteocatCoordinator(hass, mock_entry)
    coordinator.api = mock_api
    coordinator.comarca_code = "01"
    coordinator.enable_smp_alerts = True
    coordinator.async_save_smp_state = AsyncMock()
    initial_plans = [
        {"nom": "Predicció_100", "consultesRestants": 90},
        {"nom": "Quota", "consultesRestants": 284},
    ]
    updated_plans = [
        {"nom": "Predicció_100", "consultesRestants": 89},
        {"nom": "Quota", "consultesRestants": 283},
    ]
    coordinator.data = {"quotes": {"plans": initial_plans}}
    mock_api.get_quotes.return_value = {"plans": updated_plans}
    mock_api.get_smp_open_episodes = AsyncMock(return_value=[])
    station_code = "YM" if mode == MODE_EXTERNAL else None
    args = (coordinator, mock_entry)
    location = ("Granollers", "Granollers YM", mode, station_code)
    prediction = MeteocatQuotaSensor(*args, initial_plans[0], *location)
    quota = MeteocatQuotaSensor(*args, initial_plans[1], *location)
    days = MeteocatEstimatedDaysRemainingSensor(*args, initial_plans[0], *location)
    summary = MeteocatQuotaSummarySensor(*args, *location)
    timestamp = MeteocatLastQuotesUpdateSensor(*args, *location)
    component = EntityComponent(logging.getLogger(__name__), "sensor", hass)
    await component.async_add_entities([prediction, quota, days, summary, timestamp])

    assert hass.states.get(prediction.entity_id).state == "90"
    assert hass.states.get(quota.entity_id).state == "284"
    initial_days = hass.states.get(days.entity_id).state
    button_class = (
        MeteocatRefreshAlertsButton if refresh_alerts else MeteocatRefreshQuotesButton
    )
    button = button_class(coordinator, mock_entry, "Granollers", "Granollers YM", mode)
    await button.async_press()
    await hass.async_block_till_done()

    assert hass.states.get(prediction.entity_id).state == "89"
    assert hass.states.get(quota.entity_id).state == "283"
    assert hass.states.get(days.entity_id).state != initial_days
    assert hass.states.get(summary.entity_id).attributes["plans"][0][
        "consultes_restants"
    ] == 89
    assert hass.states.get(timestamp.entity_id).state not in ("unknown", "unavailable")
    mock_api.get_quotes.assert_awaited_once_with()
    if refresh_alerts:
        mock_api.get_smp_open_episodes.assert_awaited_once_with()
    else:
        mock_api.get_smp_open_episodes.assert_not_awaited()
        await button.async_press()
        await hass.async_block_till_done()
        assert mock_api.get_quotes.await_count == 2
        assert hass.states.get(prediction.entity_id).state == "89"
        assert hass.states.get(quota.entity_id).state == "283"


@pytest.mark.asyncio
async def test_manual_quotes_refresh_exposes_api_failure(
    mock_hass, mock_api, mock_entry
):
    """Keep the last quota values and expose the refresh error."""
    coordinator = MeteocatCoordinator(mock_hass, mock_entry)
    coordinator.api = mock_api
    old_quotes = {"plans": [{"nom": "Predicció", "consultesRestants": 93}]}
    old_timestamp = "2026-12-01T10:00:00+00:00"
    coordinator.data = {
        "quotes": old_quotes,
        "quotes_updated_at": old_timestamp,
    }
    mock_api.get_quotes.side_effect = MeteocatAPIError("Quota request failed")

    with patch.object(coordinator, "async_set_updated_data") as set_updated_data:
        await coordinator.async_refresh_quotes()

    mock_api.get_quotes.assert_awaited_once_with()
    updated_data = set_updated_data.call_args.args[0]
    assert updated_data["quotes"] == old_quotes
    assert updated_data["quotes_updated_at"] == old_timestamp
    assert updated_data["quotes_error"] == "Quota request failed"
    assert coordinator._quotes_query_attempted is True


@pytest.mark.asyncio
async def test_initial_quotes_query_runs_if_no_query_was_attempted(
    mock_hass, mock_api, mock_entry
):
    """Fetch quotes once when setup has no successful quote timestamp or attempt."""
    coordinator = MeteocatCoordinator(mock_hass, mock_entry)
    coordinator.api = mock_api
    coordinator.data = {
        "quotes": {"plans": [{"nom": "Predicció", "consultesRestants": 93}]}
    }

    with patch.object(coordinator, "async_set_updated_data") as set_updated_data:
        await coordinator.async_ensure_quotes_initialized()

    mock_api.get_quotes.assert_awaited_once_with()
    updated_data = set_updated_data.call_args.args[0]
    assert updated_data["quotes_updated_at"] is not None
    assert coordinator._quotes_query_attempted is True


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("query_attempted", "updated_at"),
    [(True, None), (False, "2026-12-01T10:00:00+00:00")],
)
async def test_initial_quotes_query_is_not_duplicated(
    mock_hass, mock_api, mock_entry, query_attempted, updated_at
):
    """Do not repeat a quota query already attempted or recorded as successful."""
    coordinator = MeteocatCoordinator(mock_hass, mock_entry)
    coordinator.api = mock_api
    coordinator._quotes_query_attempted = query_attempted
    coordinator.data = {
        "quotes": {"plans": [{"nom": "Predicció", "consultesRestants": 93}]},
        "quotes_updated_at": updated_at,
    }

    await coordinator.async_ensure_quotes_initialized()

    mock_api.get_quotes.assert_not_awaited()


@pytest.mark.asyncio
async def test_failed_initial_quotes_query_is_not_retried(
    mock_hass, mock_api, mock_entry
):
    """Do not retry a failed quote request at the end of startup."""
    coordinator = MeteocatCoordinator(mock_hass, mock_entry)
    coordinator.api = mock_api
    mock_api.get_quotes.side_effect = MeteocatAPIError("Quota request failed")

    with patch.object(coordinator, "async_set_updated_data"):
        await coordinator.async_refresh_quotes()
        await coordinator.async_ensure_quotes_initialized()

    mock_api.get_quotes.assert_awaited_once_with()
