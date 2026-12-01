"""Tests for Meteocat button setup."""
from unittest.mock import MagicMock, AsyncMock, patch
import pytest

from homeassistant.const import Platform
from custom_components.meteocat_community_edition.button import (
    MeteocatRefreshAlertsButton,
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
    """Test setup in external mode."""
    mock_entry.runtime_data = mock_coordinator
    async_add_entities = MagicMock()
    
    await async_setup_entry(mock_hass, mock_entry, async_add_entities)
    
    async_add_entities.assert_called_once()
    args = async_add_entities.call_args[0][0]
    assert len(args) == 2
    assert args[0].unique_id == "test_entry_refresh_measurements"
    assert args[1].unique_id == "test_entry_refresh_forecast"

@pytest.mark.asyncio
async def test_async_setup_entry_adds_alert_button_when_enabled(
    mock_hass, mock_coordinator, mock_entry
):
    """Add the manual alert button only when alert polling is enabled."""
    mock_entry.runtime_data = mock_coordinator
    mock_coordinator.enable_smp_alerts = True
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
    assert len(args) == 1
    assert args[0].unique_id == "test_entry_muni_refresh_forecast"

@pytest.mark.asyncio
async def test_async_setup_entry_local_mode_adds_alert_button_when_enabled(
    mock_hass, mock_coordinator
):
    """Add manual SMP refresh to local mode when alerts are enabled."""
    entry = MagicMock()
    entry.entry_id = "test_entry_muni"
    entry.data = {
        "mode": MODE_LOCAL,
        "municipality_code": "081131",
        "municipality_name": "Granollers",
    }
    entry.runtime_data = mock_coordinator
    mock_coordinator.enable_smp_alerts = True
    async_add_entities = MagicMock()

    await async_setup_entry(mock_hass, entry, async_add_entities)

    buttons = async_add_entities.call_args.args[0]
    assert len(buttons) == 2
    assert any(
        isinstance(button, MeteocatRefreshAlertsButton) for button in buttons
    )
