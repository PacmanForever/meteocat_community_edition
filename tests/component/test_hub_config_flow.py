"""Tests for configuring independent station subentries under a hub."""
from unittest.mock import AsyncMock, patch

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.meteocat_community_edition.const import (
    CONF_API_KEY,
    CONF_COMARCA_CODE,
    CONF_HUB_MODE,
    CONF_MODE,
    CONF_STATION_CODE,
    DOMAIN,
    MODE_EXTERNAL,
)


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

    assert result["type"] == "create_entry"
    assert len(hub.subentries) == 1
    station = next(iter(hub.subentries.values()))
    assert station.data[CONF_API_KEY] == "station-specific-key"
    assert station.data[CONF_STATION_CODE] == "YM"
    assert CONF_API_KEY not in hub.data
