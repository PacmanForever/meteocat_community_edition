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


async def _complete_station_rules(hass: HomeAssistant, result: dict):
    """Finish the always-present final station rules step."""
    if result.get("step_id") == "station_rules":
        return await hass.config_entries.options.async_configure(
            result["flow_id"], user_input={"rule_action": "done"}
        )
    return result


async def _select_station_settings(hass: HomeAssistant, result: dict):
    """Choose station settings from the options menu."""
    return await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"task": "station_settings"}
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

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "init"
    assert "task" in {str(key) for key in result["data_schema"].schema}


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
        result["flow_id"], user_input={"task": "station_automations"}
    )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "station_rules"


@pytest.mark.asyncio
async def test_options_flow_menu_labels_are_localized(hass: HomeAssistant):
    """The two options menu choices use all supported languages."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "test_key", CONF_MODE: MODE_EXTERNAL},
        options={},
    )
    expected_labels = {
        "ca": ["Configurar l’estació", "Gestionar automatitzacions"],
        "en": ["Configure station", "Manage automations"],
        "es": ["Configurar la estación", "Gestionar automatizaciones"],
    }

    flow = MeteocatOptionsFlow(entry)
    flow.hass = MagicMock()
    for language, labels in expected_labels.items():
        flow.hass.config.language = language
        result = await flow.async_step_init()
        task_selector = next(
            selector
            for marker, selector in result["data_schema"].schema.items()
            if str(marker) == "task"
        )
        assert [option["label"] for option in task_selector.config["options"]] == labels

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
            CONF_UPDATE_TIME_1: "06:00",
        },
        options={}
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await _select_station_settings(hass, result)
    assert result["step_id"] == "station_settings"
    
    user_input = {
        CONF_UPDATE_TIME_1: "07:00",
        CONF_UPDATE_TIME_2: "15:00",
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
