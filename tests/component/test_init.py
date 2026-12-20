"""Tests for Meteocat __init__.py setup and unload."""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import pytest
from unittest.mock import MagicMock, AsyncMock, patch

from homeassistant.const import Platform

from custom_components.meteocat_community_edition import (
    async_setup_entry,
    async_update_options,
    async_unload_entry,
    async_remove_entry,
    PLATFORMS,
)
from custom_components.meteocat_community_edition.const import (
    DOMAIN,
    MODE_EXTERNAL,
    MODE_LOCAL,
    CONF_MODE,
    CONF_API_KEY,
    CONF_STATION_CODE,
    CONF_MUNICIPALITY_CODE,
)


@pytest.fixture
def mock_hass():
    """Create a mock Home Assistant instance."""
    hass = MagicMock()
    hass.data = {}
    hass.config_entries = MagicMock()
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    hass.config_entries.async_reload = AsyncMock()
    return hass


@pytest.fixture
def mock_entry_estacio():
    """Create a mock config entry for MODE_EXTERNAL."""
    entry = MagicMock()
    entry.entry_id = "test_entry_estacio"
    entry.data = {
        CONF_API_KEY: "test_api_key",
        CONF_MODE: MODE_EXTERNAL,
        CONF_STATION_CODE: "YM",
    }
    entry.options = {}
    entry.runtime_data = None
    entry.add_update_listener = MagicMock(return_value=MagicMock())
    entry.async_on_unload = MagicMock()
    return entry


@pytest.fixture
def mock_entry_municipi():
    """Create a mock config entry for MODE_LOCAL."""
    entry = MagicMock()
    entry.entry_id = "test_entry_municipi"
    entry.data = {
        CONF_API_KEY: "test_api_key",
        CONF_MODE: MODE_LOCAL,
        CONF_MUNICIPALITY_CODE: "081131",
    }
    entry.options = {}
    entry.runtime_data = None
    entry.add_update_listener = MagicMock(return_value=MagicMock())
    entry.async_on_unload = MagicMock()
    return entry


@pytest.mark.asyncio
async def test_async_setup_entry_external_mode(mock_hass, mock_entry_estacio):
    """Test setup entry for MODE_EXTERNAL loads all platforms."""
    with patch('custom_components.meteocat_community_edition.MeteocatCoordinator') as mock_coordinator_class:
        mock_coordinator = MagicMock()
        mock_coordinator.async_config_entry_first_refresh = AsyncMock()
        mock_coordinator.async_load_forecast_cache = AsyncMock(return_value=False)
        mock_coordinator.async_load_smp_state = AsyncMock()
        mock_coordinator.async_ensure_smp_alerts_initialized = AsyncMock()
        mock_coordinator.async_ensure_quotes_initialized = AsyncMock()
        mock_coordinator_class.return_value = mock_coordinator
        
        result = await async_setup_entry(mock_hass, mock_entry_estacio)
        
        # Should return True
        assert result is True
        
        # Should create coordinator
        mock_coordinator_class.assert_called_once_with(mock_hass, mock_entry_estacio)
        
        # Should do first refresh
        mock_coordinator.async_config_entry_first_refresh.assert_called_once()
        mock_coordinator.async_ensure_smp_alerts_initialized.assert_awaited_once()
        mock_coordinator.async_ensure_quotes_initialized.assert_awaited_once()
        
        assert mock_entry_estacio.runtime_data == mock_coordinator
        
        # Should load all platforms (weather, sensor, button)
        mock_hass.config_entries.async_forward_entry_setups.assert_called_once()
        call_args = mock_hass.config_entries.async_forward_entry_setups.call_args
        assert call_args[0][0] == mock_entry_estacio
        platforms = call_args[0][1]
        assert Platform.WEATHER in platforms
        assert Platform.SENSOR in platforms
        assert Platform.BUTTON in platforms
        assert Platform.IMAGE in platforms
        
        # Should register update listener
        mock_entry_estacio.add_update_listener.assert_called_once()
        mock_entry_estacio.async_on_unload.assert_called_once()


@pytest.mark.asyncio
async def test_async_setup_entry_local_mode(mock_hass, mock_entry_municipi):
    """Test setup entry for MODE_LOCAL loads all platforms including weather."""
    with patch('custom_components.meteocat_community_edition.MeteocatCoordinator') as mock_coordinator_class:
        mock_coordinator = MagicMock()
        mock_coordinator.async_config_entry_first_refresh = AsyncMock()
        mock_coordinator.async_load_forecast_cache = AsyncMock(return_value=False)
        mock_coordinator.async_load_smp_state = AsyncMock()
        mock_coordinator.async_ensure_smp_alerts_initialized = AsyncMock()
        mock_coordinator.async_ensure_quotes_initialized = AsyncMock()
        mock_coordinator_class.return_value = mock_coordinator
        
        result = await async_setup_entry(mock_hass, mock_entry_municipi)
        
        # Should return True
        assert result is True
        
        # Should load all platforms including weather
        mock_hass.config_entries.async_forward_entry_setups.assert_called_once()
        mock_coordinator.async_load_forecast_cache.assert_awaited_once()
        mock_coordinator.async_ensure_smp_alerts_initialized.assert_awaited_once()
        call_args = mock_hass.config_entries.async_forward_entry_setups.call_args
        platforms = call_args[0][1]
        assert Platform.WEATHER in platforms
        assert Platform.SENSOR in platforms
        assert Platform.BUTTON in platforms
        assert Platform.BINARY_SENSOR in platforms
        assert Platform.IMAGE in platforms
        assert len(platforms) == 5


@pytest.mark.asyncio
async def test_async_setup_entry_stores_coordinator(mock_hass, mock_entry_estacio):
    """Test that setup entry stores coordinator in hass.data."""
    with patch('custom_components.meteocat_community_edition.MeteocatCoordinator') as mock_coordinator_class:
        mock_coordinator = MagicMock()
        mock_coordinator.async_config_entry_first_refresh = AsyncMock()
        mock_coordinator.async_load_forecast_cache = AsyncMock(return_value=False)
        mock_coordinator.async_load_smp_state = AsyncMock()
        mock_coordinator.async_ensure_smp_alerts_initialized = AsyncMock()
        mock_coordinator.async_ensure_quotes_initialized = AsyncMock()
        mock_coordinator_class.return_value = mock_coordinator
        
        await async_setup_entry(mock_hass, mock_entry_estacio)
        
        assert mock_entry_estacio.runtime_data == mock_coordinator


@pytest.mark.asyncio
async def test_async_update_options(mock_hass, mock_entry_estacio):
    """Test that update options triggers entry reload."""
    await async_update_options(mock_hass, mock_entry_estacio)
    
    # Should reload the entry
    mock_hass.config_entries.async_reload.assert_called_once_with(mock_entry_estacio.entry_id)


@pytest.mark.asyncio
async def test_options_reload_reuses_data_without_api_refresh(
    mock_hass, mock_entry_municipi
):
    """Non-API option edits retain data and skip the reload API request."""
    previous_coordinator = MagicMock()
    previous_coordinator.requires_api_refresh_for_entry.return_value = False
    previous_coordinator.data = {
        "forecast": {"dies": []},
        "quotes": {"plans": []},
        "quotes_updated_at": "2026-12-01T10:00:00+00:00",
    }
    previous_coordinator.last_successful_update_time = "last-success"
    previous_coordinator.last_forecast_update = "last-forecast"
    previous_coordinator.last_measurements_update = None
    previous_coordinator.last_update_errors = set()
    mock_entry_municipi.runtime_data = previous_coordinator

    await async_update_options(mock_hass, mock_entry_municipi)

    new_coordinator = MagicMock()
    new_coordinator.async_config_entry_first_refresh = AsyncMock()
    new_coordinator.async_ensure_smp_alerts_initialized = AsyncMock()
    new_coordinator.async_ensure_quotes_initialized = AsyncMock()
    with patch(
        "custom_components.meteocat_community_edition.MeteocatCoordinator",
        return_value=new_coordinator,
    ):
        await async_setup_entry(mock_hass, mock_entry_municipi)

    assert new_coordinator.data == previous_coordinator.data
    assert new_coordinator.last_successful_update_time == "last-success"
    assert new_coordinator._skip_initial_api_update is True
    new_coordinator.async_config_entry_first_refresh.assert_called_once()


@pytest.mark.asyncio
async def test_async_unload_entry_external_mode(mock_hass, mock_entry_estacio):
    """Test unload entry for MODE_EXTERNAL unloads all platforms."""
    mock_coordinator = MagicMock()
    mock_coordinator.async_shutdown = AsyncMock()
    mock_entry_estacio.runtime_data = mock_coordinator
    
    result = await async_unload_entry(mock_hass, mock_entry_estacio)
    
    # Should return True (unload successful)
    assert result is True
    
    # Should unload all platforms
    mock_hass.config_entries.async_unload_platforms.assert_called_once()
    call_args = mock_hass.config_entries.async_unload_platforms.call_args
    assert call_args[0][0] == mock_entry_estacio
    platforms = call_args[0][1]
    assert Platform.WEATHER in platforms
    assert Platform.SENSOR in platforms
    assert Platform.BUTTON in platforms
    assert Platform.IMAGE in platforms
    
    mock_coordinator.async_shutdown.assert_awaited_once()


@pytest.mark.asyncio
async def test_async_unload_entry_local_mode(mock_hass, mock_entry_municipi):
    """Test unload entry for MODE_LOCAL unloads all platforms."""
    mock_coordinator = MagicMock()
    mock_coordinator.async_shutdown = AsyncMock()
    mock_entry_municipi.runtime_data = mock_coordinator
    
    result = await async_unload_entry(mock_hass, mock_entry_municipi)
    
    # Should return True
    assert result is True
    
    # Should unload all platforms (weather now supported in local mode)
    call_args = mock_hass.config_entries.async_unload_platforms.call_args
    platforms = call_args[0][1]
    assert Platform.WEATHER in platforms
    assert Platform.SENSOR in platforms
    assert Platform.BUTTON in platforms
    assert Platform.BINARY_SENSOR in platforms
    assert Platform.IMAGE in platforms
    assert len(platforms) == 5


@pytest.mark.asyncio
async def test_async_unload_entry_failed_unload(mock_hass, mock_entry_estacio):
    """Test unload entry when platform unload fails."""
    mock_coordinator = MagicMock()
    mock_coordinator.async_shutdown = AsyncMock()
    mock_entry_estacio.runtime_data = mock_coordinator
    
    # Make unload fail
    mock_hass.config_entries.async_unload_platforms.return_value = False
    
    result = await async_unload_entry(mock_hass, mock_entry_estacio)
    
    # Should return False
    assert result is False
    
    mock_coordinator.async_shutdown.assert_not_awaited()


@pytest.mark.asyncio
async def test_platforms_constant():
    """Test that PLATFORMS constant contains expected platforms."""
    assert Platform.WEATHER in PLATFORMS
    assert Platform.SENSOR in PLATFORMS
    assert Platform.BUTTON in PLATFORMS
    assert Platform.BINARY_SENSOR in PLATFORMS
    assert Platform.IMAGE in PLATFORMS
    assert len(PLATFORMS) == 5


@pytest.mark.asyncio
async def test_async_setup_entry_default_mode(mock_hass):
    """Test setup entry defaults to MODE_EXTERNAL if mode not specified."""
    # Entry without CONF_MODE
    entry = MagicMock()
    entry.entry_id = "test_entry_no_mode"
    entry.data = {
        CONF_API_KEY: "test_api_key",
        CONF_STATION_CODE: "YM",
    }
    entry.options = {}
    entry.add_update_listener = MagicMock(return_value=MagicMock())
    entry.async_on_unload = MagicMock()
    
    with patch('custom_components.meteocat_community_edition.MeteocatCoordinator') as mock_coordinator_class:
        mock_coordinator = MagicMock()
        mock_coordinator.async_config_entry_first_refresh = AsyncMock()
        mock_coordinator.async_load_forecast_cache = AsyncMock(return_value=False)
        mock_coordinator.async_load_smp_state = AsyncMock()
        mock_coordinator.async_ensure_smp_alerts_initialized = AsyncMock()
        mock_coordinator.async_ensure_quotes_initialized = AsyncMock()
        mock_coordinator_class.return_value = mock_coordinator
        
        result = await async_setup_entry(mock_hass, entry)
        
        # Should default to ESTACIO mode and load all platforms
        assert result is True
        call_args = mock_hass.config_entries.async_forward_entry_setups.call_args
        platforms = call_args[0][1]
        assert Platform.WEATHER in platforms


@pytest.mark.asyncio
async def test_async_setup_entry_multiple_entries(mock_hass, mock_entry_estacio, mock_entry_municipi):
    """Test setup multiple entries stores both coordinators."""
    with patch('custom_components.meteocat_community_edition.MeteocatCoordinator') as mock_coordinator_class:
        
        mock_coordinator_1 = MagicMock()
        mock_coordinator_1.async_config_entry_first_refresh = AsyncMock()
        mock_coordinator_1.async_load_forecast_cache = AsyncMock(return_value=False)
        mock_coordinator_1.async_load_smp_state = AsyncMock()
        mock_coordinator_1.async_ensure_smp_alerts_initialized = AsyncMock()
        mock_coordinator_1.async_ensure_quotes_initialized = AsyncMock()
        
        mock_coordinator_2 = MagicMock()
        mock_coordinator_2.async_config_entry_first_refresh = AsyncMock()
        mock_coordinator_2.async_load_forecast_cache = AsyncMock(return_value=False)
        mock_coordinator_2.async_load_smp_state = AsyncMock()
        mock_coordinator_2.async_ensure_smp_alerts_initialized = AsyncMock()
        mock_coordinator_2.async_ensure_quotes_initialized = AsyncMock()
        
        # Return different coordinators for each call
        mock_coordinator_class.side_effect = [mock_coordinator_1, mock_coordinator_2]
        
        # Setup first entry
        await async_setup_entry(mock_hass, mock_entry_estacio)
        
        # Setup second entry
        await async_setup_entry(mock_hass, mock_entry_municipi)
        
        assert mock_entry_estacio.runtime_data == mock_coordinator_1
        assert mock_entry_municipi.runtime_data == mock_coordinator_2


@pytest.mark.asyncio
async def test_api_key_migration_from_options_to_data(mock_hass, mock_entry_estacio):
    """Test that API key is migrated from options to data during setup."""
    # Setup entry with API key in options (old format)
    mock_entry_estacio.data = {CONF_MODE: MODE_EXTERNAL, CONF_STATION_CODE: "YM"}
    mock_entry_estacio.options = {CONF_API_KEY: "migrated_api_key"}
    
    # Mock the coordinator and config entry update
    mock_coordinator = MagicMock()
    mock_coordinator.async_config_entry_first_refresh = AsyncMock()
    mock_coordinator.async_load_forecast_cache = AsyncMock(return_value=False)
    mock_coordinator.async_load_smp_state = AsyncMock()
    mock_coordinator.async_ensure_smp_alerts_initialized = AsyncMock()
    mock_coordinator.async_ensure_quotes_initialized = AsyncMock()
    mock_coordinator._schedule_next_update = MagicMock()
    
    with patch('custom_components.meteocat_community_edition.MeteocatCoordinator', return_value=mock_coordinator) as mock_coordinator_class, \
         patch.object(mock_hass.config_entries, 'async_update_entry', new_callable=MagicMock) as mock_update_entry:
        
        await async_setup_entry(mock_hass, mock_entry_estacio)
        
        # Verify migration happened
        assert mock_update_entry.call_count == 2  # One for migration, one for removing from options
        
        # First call: migrate API key to data
        first_call = mock_update_entry.call_args_list[0]
        assert first_call[1]['data'][CONF_API_KEY] == "migrated_api_key"
        
        # Second call: remove from options
        second_call = mock_update_entry.call_args_list[1]
        assert CONF_API_KEY not in second_call[1]['options']
        
        # Verify coordinator was created and setup continued
        mock_coordinator_class.assert_called_once()
        mock_coordinator.async_config_entry_first_refresh.assert_called_once()
        mock_coordinator._schedule_next_update.assert_called_once()


@pytest.mark.asyncio
async def test_api_key_no_migration_when_already_in_data(mock_hass, mock_entry_estacio):
    """Test that API key migration doesn't happen when it's already in data."""
    # Setup entry with API key in data (new format)
    mock_entry_estacio.data = {
        CONF_API_KEY: "existing_api_key",
        CONF_MODE: MODE_EXTERNAL,
        CONF_STATION_CODE: "YM"
    }
    mock_entry_estacio.options = {CONF_API_KEY: "old_api_key"}  # This should be ignored
    
    # Mock the coordinator
    mock_coordinator = MagicMock()
    mock_coordinator.async_config_entry_first_refresh = AsyncMock()
    mock_coordinator.async_load_forecast_cache = AsyncMock(return_value=False)
    mock_coordinator.async_load_smp_state = AsyncMock()
    mock_coordinator.async_ensure_smp_alerts_initialized = AsyncMock()
    mock_coordinator.async_ensure_quotes_initialized = AsyncMock()
    mock_coordinator._schedule_next_update = MagicMock()
    
    with patch('custom_components.meteocat_community_edition.MeteocatCoordinator', return_value=mock_coordinator) as mock_coordinator_class, \
         patch.object(mock_hass.config_entries, 'async_update_entry', new_callable=AsyncMock) as mock_update_entry:
        
        await async_setup_entry(mock_hass, mock_entry_estacio)
        
        # Verify no migration calls happened
        mock_update_entry.assert_not_called()
        
        # Verify coordinator was created with data API key
        mock_coordinator_class.assert_called_once()
        call_args = mock_coordinator_class.call_args
        assert call_args[0][1].data[CONF_API_KEY] == "existing_api_key"
