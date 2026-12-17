"""Tests for migrating legacy station entries into grouped hubs."""
from custom_components.meteocat_community_edition.config_flow import (
    async_migrate_entry,
)
from custom_components.meteocat_community_edition.const import (
    CONF_API_KEY,
    CONF_HUB_MODE,
    CONF_MODE,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    DOMAIN,
    MODE_EXTERNAL,
)
from pytest_homeassistant_custom_component.common import MockConfigEntry


async def test_migrate_first_station_into_its_hub(hass):
    """The first legacy station becomes a hub with its own subentry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="YM",
        title="Granollers YM",
        data={
            CONF_API_KEY: "station-key",
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "YM",
            CONF_STATION_NAME: "Granollers",
        },
        options={"api_base_url": "https://api.example.test"},
        version=1,
    )
    entry.add_to_hass(hass)

    assert await async_migrate_entry(hass, entry)

    assert entry.title == "Estacions Meteocat"
    assert entry.data == {CONF_HUB_MODE: MODE_EXTERNAL, CONF_MODE: MODE_EXTERNAL}
    assert entry.entry_id in entry.subentries
    station = entry.subentries[entry.entry_id]
    assert station.data[CONF_API_KEY] == "station-key"
    assert station.data["api_base_url"] == "https://api.example.test"
    assert station.unique_id == "YM"


async def test_migrate_station_into_existing_hub(hass):
    """Additional legacy stations are added without sharing their credentials."""
    hub = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hub_external",
        title="Estacions Meteocat",
        data={CONF_HUB_MODE: MODE_EXTERNAL, CONF_MODE: MODE_EXTERNAL},
        version=2,
    )
    hub.add_to_hass(hass)
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="X1",
        title="Station X1",
        data={
            CONF_API_KEY: "another-key",
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "X1",
            CONF_STATION_NAME: "Station",
        },
        version=1,
    )
    entry.add_to_hass(hass)

    assert await async_migrate_entry(hass, entry)
    await hass.async_block_till_done()

    assert len(hub.subentries) == 1
    station = next(iter(hub.subentries.values()))
    assert station.data[CONF_API_KEY] == "another-key"
    assert CONF_API_KEY not in hub.data
    assert hass.config_entries.async_get_entry(entry.entry_id) is None
