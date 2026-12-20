"""Tests for Meteocat button setup."""
from unittest.mock import MagicMock, AsyncMock, patch
import pytest

from homeassistant.const import Platform
from custom_components.meteocat_community_edition.button import (
    MeteocatRefreshAlertsButton,
    MeteocatRefreshQuotesButton,
    async_setup_entry,
)
from custom_components.meteocat_community_edition.const import DOMAIN, MODE_EXTERNAL, MODE_LOCAL

@pytest.fixture
def mock_hass():
    """Mock Home Assistant."""
    hass = MagicMock()
    hass.data = {DOMAIN: {}}
    return hass

@pytest.fixture
def mock_coordinator():
    """Mock coordinator."""
    return MagicMock()

@pytest.fixture
def mock_entry():
    """Mock config entry."""
    entry = MagicMock()
    entry.entry_id = "test_entry"
    entry.data = {
        "mode": MODE_EXTERNAL,
        "station_code": "YM",
        "station_name": "Granollers",
    }
    return entry

@pytest.mark.asyncio
async def test_async_setup_entry_external_mode(mock_hass, mock_coordinator, mock_entry):
    """Test setup for Meteocat station mode."""
    mock_entry.runtime_data = mock_coordinator
    async_add_entities = MagicMock()
    
    await async_setup_entry(mock_hass, mock_entry, async_add_entities)
    
    async_add_entities.assert_called_once()
    args = async_add_entities.call_args[0][0]
    assert len(args) == 4
    assert args[0].unique_id == "test_entry_refresh_measurements"
    assert args[1].unique_id == "test_entry_refresh_forecast"
    assert args[2].unique_id == "test_entry_refresh_alerts"
    assert args[3].unique_id == "test_entry_refresh_quotes"

@pytest.mark.asyncio
async def test_async_setup_entry_adds_alert_button_when_disabled(
    mock_hass, mock_coordinator, mock_entry
):
    """Keep the manual alert button available when automatic polling is disabled."""
    mock_entry.runtime_data = mock_coordinator
    mock_coordinator.enable_smp_alerts = False
    async_add_entities = MagicMock()

    await async_setup_entry(mock_hass, mock_entry, async_add_entities)

    buttons = async_add_entities.call_args.args[0]
    alert_button = next(
        button for button in buttons
        if isinstance(button, MeteocatRefreshAlertsButton)
    )
    assert alert_button.unique_id == "test_entry_refresh_alerts"

@pytest.mark.asyncio
async def test_async_setup_entry_local_mode(mock_hass, mock_coordinator):
    """Test setup in local mode."""
    entry = MagicMock()
    entry.entry_id = "test_entry_muni"
    entry.data = {
        "mode": MODE_LOCAL,
        "municipality_code": "081131",
        "municipality_name": "Granollers",
    }
    
    entry.runtime_data = mock_coordinator
    async_add_entities = MagicMock()
    
    await async_setup_entry(mock_hass, entry, async_add_entities)
    
    async_add_entities.assert_called_once()
    args = async_add_entities.call_args[0][0]
    assert len(args) == 3
    assert args[0].unique_id == "test_entry_muni_refresh_forecast"
    assert args[1].unique_id == "test_entry_muni_refresh_alerts"
    assert args[2].unique_id == "test_entry_muni_refresh_quotes"

@pytest.mark.asyncio
async def test_async_setup_entry_local_mode_has_alert_button_when_disabled(
    mock_hass, mock_coordinator
):
    """Add manual SMP refresh to local mode even when automatic alerts are disabled."""
    entry = MagicMock()
    entry.entry_id = "test_entry_muni"
    entry.data = {
        "mode": MODE_LOCAL,
        "municipality_code": "081131",
        "municipality_name": "Granollers",
    }
    entry.runtime_data = mock_coordinator
    mock_coordinator.enable_smp_alerts = False
    async_add_entities = MagicMock()

    await async_setup_entry(mock_hass, entry, async_add_entities)

    buttons = async_add_entities.call_args.args[0]
    assert len(buttons) == 3
    assert any(
        isinstance(button, MeteocatRefreshAlertsButton) for button in buttons
    )
    assert any(
        isinstance(button, MeteocatRefreshQuotesButton) for button in buttons
    )
