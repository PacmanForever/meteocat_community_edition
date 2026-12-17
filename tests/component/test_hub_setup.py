"""Tests for grouped station hubs and platform subentry assignment."""
from types import MappingProxyType, SimpleNamespace
from unittest.mock import MagicMock

import pytest
from homeassistant.config_entries import ConfigSubentry

from custom_components.meteocat_community_edition import binary_sensor, button, sensor, weather
from custom_components.meteocat_community_edition.const import (
    CONF_API_KEY,
    CONF_HUB_MODE,
    CONF_MODE,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    MODE_EXTERNAL,
)
from custom_components.meteocat_community_edition.hub import (
    MeteocatHubRuntime,
    MeteocatStationConfigEntry,
    MeteocatStationRuntime,
    station_entries_for_platform,
)


def _hub_with_stations():
    """Create one hub with independently configured station services."""
    hub = SimpleNamespace(
        entry_id="external-hub",
        data={CONF_HUB_MODE: MODE_EXTERNAL, CONF_MODE: MODE_EXTERNAL},
        runtime_data=None,
    )
    stations = {}
    for subentry_id, station_code, api_key in (
        ("station-one", "YM", "first-key"),
        ("station-two", "X1", "second-key"),
    ):
        subentry = ConfigSubentry(
            data=MappingProxyType(
                {
                    CONF_MODE: MODE_EXTERNAL,
                    CONF_API_KEY: api_key,
                    CONF_STATION_CODE: station_code,
                    CONF_STATION_NAME: station_code,
                }
            ),
            subentry_id=subentry_id,
            subentry_type="station",
            title=station_code,
            unique_id=station_code,
        )
        station_entry = MeteocatStationConfigEntry(hub, subentry)
        station_entry.runtime_data = MagicMock()
        stations[subentry_id] = MeteocatStationRuntime(
            station_entry, station_entry.runtime_data
        )
    hub.runtime_data = MeteocatHubRuntime(stations)
    return hub


def test_hub_stations_keep_credentials_separate():
    """Station credentials live in each service, not in the shared hub."""
    hub = _hub_with_stations()

    station_entries = station_entries_for_platform(hub)

    assert CONF_API_KEY not in hub.data
    assert {
        station_entry.data[CONF_API_KEY]
        for station_entry, _ in station_entries
    } == {"first-key", "second-key"}
    assert {subentry_id for _, subentry_id in station_entries} == {
        "station-one",
        "station-two",
    }


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("platform", "setup_method"),
    [
        (sensor, "_async_setup_station"),
        (button, "_async_setup_station"),
        (binary_sensor, "_async_setup_station"),
    ],
)
async def test_platform_entities_are_assigned_to_their_station_subentry(
    hass, monkeypatch, platform, setup_method
):
    """Entity creation associates each station's entities with its subentry."""
    hub = _hub_with_stations()
    added: list[tuple[list[object], str | None]] = []

    def add_entities(
        entities, update_before_add=False, *, config_subentry_id=None
    ):
        added.append((entities, config_subentry_id))

    async def setup_station(_hass, _station_entry, add_station_entities):
        add_station_entities([object()])

    monkeypatch.setattr(platform, setup_method, setup_station)

    await platform.async_setup_entry(hass, hub, add_entities)

    assert {subentry_id for _, subentry_id in added} == {
        "station-one",
        "station-two",
    }


@pytest.mark.asyncio
async def test_weather_entities_are_assigned_to_their_station_subentry(
    hass, monkeypatch
):
    """Weather entities created for a hub are registered under each service."""
    hub = _hub_with_stations()
    added: list[str | None] = []

    def add_entities(
        _entities, update_before_add=False, *, config_subentry_id=None
    ):
        added.append(config_subentry_id)

    monkeypatch.setattr(weather, "MeteocatWeather", MagicMock())

    await weather.async_setup_entry(hass, hub, add_entities)

    assert set(added) == {"station-one", "station-two"}
