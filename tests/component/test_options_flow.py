"""Test the Meteocat options flow."""
from unittest.mock import MagicMock, patch
import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.meteocat_community_edition.const import (
    DOMAIN,
    CONF_API_KEY,
    CONF_MODE,
    MODE_EXTERNAL,
    CONF_STATION_CODE,
    CONF_MUNICIPALITY_CODE,
    CONF_UPDATE_TIME_1,
    CONF_UPDATE_TIME_2,
    CONF_ENABLE_FORECAST_DAILY,
    CONF_ENABLE_FORECAST_HOURLY,
)
from custom_components.meteocat_community_edition.config_flow import (
    MeteocatOptionsFlow,
)


async def _select_station_settings(hass: HomeAssistant, result: dict):
    """Choose station settings from the options menu."""
    return await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"next_step_id": "station_settings"}
    )


@pytest.mark.asyncio
async def test_options_flow_init(hass: HomeAssistant):
    """Test options flow initialization."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test_key",
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "YM",
            CONF_MUNICIPALITY_CODE: "081131",
            CONF_UPDATE_TIME_1: "06:00",
        },
        options={}
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)

    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "init"
    assert result["menu_options"] == ["station_settings", "station_rules"]


@pytest.mark.asyncio
async def test_options_flow_menu_can_open_automations(hass: HomeAssistant):
    """Choosing automations opens that flow without station settings."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test_key",
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "YM",
            CONF_MUNICIPALITY_CODE: "081131",
            CONF_UPDATE_TIME_1: "06:00",
        },
        options={},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"next_step_id": "station_rules"}
    )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "station_rules"


@pytest.mark.asyncio
async def test_options_flow_menu_has_station_options(hass: HomeAssistant):
    """The options menu exposes station settings and automations."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "test_key", CONF_MODE: MODE_EXTERNAL},
        options={},
    )
    flow = MeteocatOptionsFlow(entry)
    flow.hass = MagicMock()
    result = await flow.async_step_init()
    assert result["menu_options"] == ["station_settings", "station_rules"]

@pytest.mark.asyncio
async def test_options_flow_save(hass: HomeAssistant):
    """Test saving options."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test_key",
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "YM",
            CONF_MUNICIPALITY_CODE: "081131",
            CONF_UPDATE_TIME_1: "05:00",
        },
        options={}
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await _select_station_settings(hass, result)
    assert result["step_id"] == "station_settings"
    
    user_input = {
        CONF_UPDATE_TIME_1: "06:00",
        CONF_UPDATE_TIME_2: "14:00",
        CONF_ENABLE_FORECAST_DAILY: True,
        CONF_ENABLE_FORECAST_HOURLY: False,
    }
    
    with patch("custom_components.meteocat_community_edition.async_setup_entry", return_value=True):
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], user_input=user_input
        )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    # Verify that API key is preserved in data (prevents corruption)
    assert entry.data[CONF_API_KEY] == "test_key"
    assert entry.options[CONF_UPDATE_TIME_1] == "06:00"
    assert entry.options[CONF_UPDATE_TIME_2] == "14:00"
