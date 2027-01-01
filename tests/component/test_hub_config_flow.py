"""Tests for configuring independent station subentries under a hub."""
from types import MappingProxyType, SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import voluptuous as vol
from homeassistant.config_entries import ConfigSubentry
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.meteocat_community_edition.const import (
    CONF_API_KEY,
    CONF_COMARCA_CODE,
    CONF_HUB_MODE,
    CONF_MODE,
    CONF_SENSOR_HUMIDITY,
    CONF_SENSOR_TEMPERATURE,
    CONF_STATION_CODE,
    CONF_STATION_RULES,
    DEFAULT_API_BASE_URL,
    DOMAIN,
    MODE_EXTERNAL,
    MODE_LOCAL,
)
from custom_components.meteocat_community_edition.config_flow import (
    MeteocatOptionsFlow,
    MeteocatStationSubentryFlow,
)
from custom_components.meteocat_community_edition.hub import MeteocatHubRuntime


async def test_station_subentry_flow_saves_station_specific_api_credentials(hass):
    """The service flow stores its credentials on the new station subentry."""
    hub = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hub_external",
        title="Estacions Meteocat",
        data={CONF_HUB_MODE: MODE_EXTERNAL, CONF_MODE: MODE_EXTERNAL},
        version=2,
    )
    hub.add_to_hass(hass)

    with patch(
        "custom_components.meteocat_community_edition.config_flow.MeteocatAPI"
    ) as api_class:
        api = api_class.return_value
        api.get_comarques = AsyncMock(return_value=[{"codi": "1", "nom": "Alt Camp"}])
        api.get_stations_by_comarca = AsyncMock(
            return_value=[{"codi": "YM", "nom": "Granollers"}]
        )

        flow = hass.config_entries.subentries
        result = await flow.async_init(
            (hub.entry_id, "station"),
            context={"source": "user"},
        )
        schema_fields = {
            marker.schema if isinstance(marker, vol.Marker) else marker
            for marker in result["data_schema"].schema
        }
        assert schema_fields == {CONF_API_KEY}

        result = await flow.async_configure(
            result["flow_id"], {CONF_API_KEY: "station-specific-key"}
        )
        assert result["step_id"] == "comarca"

        result = await flow.async_configure(
            result["flow_id"], {CONF_COMARCA_CODE: "1"}
        )
        assert result["step_id"] == "station"

        result = await flow.async_configure(
            result["flow_id"], {CONF_STATION_CODE: "YM"}
        )
        assert result["step_id"] == "update_times"

        result = await flow.async_configure(
            result["flow_id"],
            {
                "update_time_1": "06:00",
                "update_time_2": "14:00",
                "update_time_3": "",
                "enable_forecast_daily": True,
                "enable_forecast_hourly": False,
                "enable_smp_alerts": False,
            },
        )

        assert api_class.call_args.args[2] == DEFAULT_API_BASE_URL

    assert result["type"] == "create_entry"
    assert len(hub.subentries) == 1
    station = next(iter(hub.subentries.values()))
    assert station.title == "Configuració de: Granollers YM"
    assert station.data[CONF_API_KEY] == "station-specific-key"
    assert station.data[CONF_STATION_CODE] == "YM"
    assert CONF_API_KEY not in hub.data


async def test_station_subentry_reconfigure_uses_its_runtime_coordinator(hass):
    """Reconfiguration passes the selected station's coordinator to options."""
    coordinator = object()
    subentry = SimpleNamespace(
        subentry_id="station-service",
        data=MappingProxyType({CONF_MODE: MODE_EXTERNAL, CONF_API_KEY: "key"}),
        title="Granollers YM",
        unique_id="YM",
    )
    parent = SimpleNamespace(
        data={CONF_HUB_MODE: MODE_EXTERNAL, CONF_MODE: MODE_EXTERNAL},
        runtime_data=MeteocatHubRuntime(
            {"station-service": SimpleNamespace(coordinator=coordinator)}
        ),
    )
    flow = MeteocatStationSubentryFlow()
    flow.hass = hass
    flow.context = {}
    flow.handler = ("hub-id", "station")
    flow.flow_id = "flow-id"
    flow._get_entry = lambda: parent
    flow._get_reconfigure_subentry = lambda: subentry

    with patch(
        "custom_components.meteocat_community_edition.config_flow.MeteocatOptionsFlow"
    ) as options_flow_class:
        options_flow = options_flow_class.return_value
        options_flow.async_step_init = AsyncMock(
            return_value={"type": "form", "step_id": "init"}
        )

        result = await flow.async_step_reconfigure()

    assert result == {
        "type": "form",
        "step_id": "init",
        "handler": ("hub-id", "station"),
    }
    assert options_flow._station_config_entry.runtime_data is coordinator
    assert options_flow._subentry is subentry


async def test_station_subentry_custom_mapping_submission(hass):
    """Saving a custom weather mapping through the subentry flow succeeds."""
    hub = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hub_local",
        title="Local hub",
        data={CONF_HUB_MODE: MODE_LOCAL, CONF_MODE: MODE_LOCAL},
        version=2,
    )
    hub.add_to_hass(hass)
    hub.runtime_data = None
    subentry = ConfigSubentry(
        data=MappingProxyType(
            {
                CONF_MODE: MODE_LOCAL,
                CONF_API_KEY: "key",
                CONF_SENSOR_TEMPERATURE: "sensor.temperature",
                CONF_SENSOR_HUMIDITY: "sensor.humidity",
                "mapping_type": "custom",
                "local_condition_entity": "sensor.weather_condition",
                "custom_condition_mapping": {"8": "sunny"},
            }
        ),
        subentry_type="station",
        title="Local station",
        unique_id="local-station",
    )
    hass.config_entries.async_add_subentry(hub, subentry)
    flow = hass.config_entries.subentries
    result = await flow.async_init(
        (hub.entry_id, "station"),
        context={
            "source": "reconfigure",
            "entry_id": hub.entry_id,
            "subentry_id": subentry.subentry_id,
        },
    )
    result = await flow.async_configure(
        result["flow_id"], {"next_step_id": "station_settings"}
    )
    result = await flow.async_configure(
        result["flow_id"],
        {
            "update_time_1": "06:00",
            "update_time_2": "14:00",
            "update_time_3": "",
            "enable_forecast_daily": True,
            "enable_forecast_hourly": False,
            "enable_smp_alerts": False,
        },
    )
    result = await flow.async_configure(
        result["flow_id"],
        {
            CONF_SENSOR_TEMPERATURE: "sensor.temperature",
            CONF_SENSOR_HUMIDITY: "sensor.humidity",
        },
    )
    result = await flow.async_configure(
        result["flow_id"], {"mapping_type": "custom"}
    )
    result = await flow.async_configure(
        result["flow_id"],
        {
            "local_condition_entity": "sensor.weather_condition",
            "clear-night": "",
            "sunny": "8",
            "partlycloudy": "6",
            "cloudy": "2",
        },
    )

    assert result["type"] == "abort"
    assert hub.subentries[subentry.subentry_id].data["custom_condition_mapping"] == {
        "8": "sunny",
        "6": "partlycloudy",
        "2": "cloudy",
    }


async def test_station_subentry_automation_removal_is_saved(hass):
    """Saving an automation change overrides the unchanged station data copy."""
    hub = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hub_local",
        title="Local hub",
        data={CONF_HUB_MODE: MODE_LOCAL, CONF_MODE: MODE_LOCAL},
        version=2,
    )
    hub.add_to_hass(hass)
    hub.runtime_data = None
    rule = {
        "id": "existing",
        "parameter": CONF_SENSOR_TEMPERATURE,
        "operator": ">",
        "threshold": 25,
        "actions": [],
    }
    subentry = ConfigSubentry(
        data=MappingProxyType(
            {
                CONF_MODE: MODE_LOCAL,
                CONF_API_KEY: "key",
                CONF_SENSOR_TEMPERATURE: "sensor.temperature",
                CONF_SENSOR_HUMIDITY: "sensor.humidity",
                CONF_STATION_RULES: [rule],
            }
        ),
        subentry_type="station",
        title="Local station",
        unique_id="local-station",
    )
    hass.config_entries.async_add_subentry(hub, subentry)
    flow = hass.config_entries.subentries
    result = await flow.async_init(
        (hub.entry_id, "station"),
        context={
            "source": "reconfigure",
            "entry_id": hub.entry_id,
            "subentry_id": subentry.subentry_id,
        },
    )
    result = await flow.async_configure(
        result["flow_id"], {"next_step_id": "station_rules"}
    )
    result = await flow.async_configure(
        result["flow_id"], {"rule_action": "remove", "rule_id": "existing"}
    )
    assert result["step_id"] == "station_rule_remove_confirmation"
    result = await flow.async_configure(
        result["flow_id"], {"next_step_id": "station_rule_remove"}
    )
    assert result["step_id"] == "station_rules"
    result = await flow.async_configure(
        result["flow_id"], {"rule_action": "done"}
    )

    assert result["type"] == "abort"
    assert (
        hub.subentries[subentry.subentry_id].data[CONF_STATION_RULES] == []
    )


async def test_station_rules_marker_updates_subentry_title(hass):
    """The visible station subentry title reflects whether rules are configured."""
    hub = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hub_external",
        title="Estacions Meteocat",
        data={CONF_HUB_MODE: MODE_EXTERNAL, CONF_MODE: MODE_EXTERNAL},
        version=2,
    )
    hub.add_to_hass(hass)
    subentry = SimpleNamespace(
        subentry_id="station-service",
        title="Granollers YM",
        data={CONF_STATION_CODE: "YM"},
    )
    subentry_flow = SimpleNamespace(async_update_and_abort=Mock())
    options_flow = MeteocatOptionsFlow(hub)
    options_flow.hass = hass
    options_flow._subentry_flow = subentry_flow
    options_flow._subentry = subentry
    options_flow.updated_data = {CONF_STATION_CODE: "YM"}
    options_flow.updated_options = {
        CONF_STATION_RULES: [{"id": "hot"}],
    }

    await options_flow._save_changes()

    assert subentry_flow.async_update_and_abort.call_args.kwargs["title"] == (
        "Configuració de: Granollers YM\u2002\u2002⚡"
    )

    subentry.title = "Configuració de: Granollers YM  ⚡"
    options_flow.updated_options[CONF_STATION_RULES] = []
    await options_flow._save_changes()

    assert subentry_flow.async_update_and_abort.call_args.kwargs["title"] == (
        "Configuració de: Granollers YM"
    )
