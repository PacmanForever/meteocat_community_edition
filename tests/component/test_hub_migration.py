"""Tests for migrating legacy station entries into grouped hubs."""
from types import MappingProxyType

import pytest
from homeassistant.config_entries import ConfigSubentry

from custom_components import meteocat_community_edition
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
    MODE_LOCAL,
)
from pytest_homeassistant_custom_component.common import MockConfigEntry


def test_migration_handler_is_exposed_on_integration_module():
    """Home Assistant discovers migrations on the integration package."""
    assert meteocat_community_edition.async_migrate_entry is async_migrate_entry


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


@pytest.mark.parametrize(
    ("mode", "station_data"),
    [
        ("invalid", {}),
        (MODE_EXTERNAL, {}),
        (MODE_LOCAL, {}),
    ],
)
async def test_migration_rejects_missing_station_identity(hass, mode, station_data):
    """Entries without a valid mode and station identity are not migrated."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="legacy",
        title="Legacy station",
        data={CONF_MODE: mode, **station_data},
        version=1,
    )
    entry.add_to_hass(hass)

    assert not await async_migrate_entry(hass, entry)


async def test_migration_skips_entries_already_at_current_version(hass):
    """A config entry at the current version needs no migration."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="current",
        data={},
        version=2,
    )
    entry.add_to_hass(hass)

    assert await async_migrate_entry(hass, entry)


async def test_migration_rejects_station_already_present_in_hub(hass):
    """A duplicate station is not migrated into an existing hub."""
    hub = MockConfigEntry(
        domain=DOMAIN,
        unique_id="hub_external",
        title="Estacions Meteocat",
        data={CONF_HUB_MODE: MODE_EXTERNAL, CONF_MODE: MODE_EXTERNAL},
        version=2,
    )
    hub.add_to_hass(hass)
    hass.config_entries.async_add_subentry(
        hub,
        ConfigSubentry(
            data=MappingProxyType({CONF_MODE: MODE_EXTERNAL}),
            subentry_type="station",
            title="Granollers YM",
            unique_id="YM",
        ),
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        unique_id="legacy-YM",
        title="Granollers YM",
        data={
            CONF_API_KEY: "station-key",
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "YM",
            CONF_STATION_NAME: "Granollers",
        },
        version=1,
    )
    entry.add_to_hass(hass)

    assert not await async_migrate_entry(hass, entry)
