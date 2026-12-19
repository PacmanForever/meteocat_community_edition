"""Tests for grouped station hubs and platform subentry assignment."""
from types import MappingProxyType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.meteocat_community_edition import (
    async_setup_entry,
    async_update_options,
)
from custom_components.meteocat_community_edition import binary_sensor, button, sensor, weather
from custom_components.meteocat_community_edition.const import (
    CONF_API_KEY,
    CONF_HUB_MODE,
    CONF_MODE,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    CONF_STATION_RULES,
    DOMAIN,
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


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("rules", "expected_title"),
    [
        ([{"id": "hot"}], "Configuració de: Granollers YM\u2002\u2002⚡"),
        ([], "Configuració de: Granollers YM"),
    ],
)
async def test_hub_setup_syncs_station_rules_marker(hass, rules, expected_title):
    """Existing station titles are synchronized from their saved rules."""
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
            data=MappingProxyType(
                {
                    CONF_MODE: MODE_EXTERNAL,
                    CONF_API_KEY: "station-key",
                    CONF_STATION_CODE: "YM",
                    CONF_STATION_NAME: "Granollers",
                    CONF_STATION_RULES: rules,
                }
            ),
            subentry_type="station",
            title="Granollers YM",
            unique_id="YM",
        ),
    )
    hass.config_entries.async_forward_entry_setups = AsyncMock()

    coordinator = MagicMock()
    coordinator.data = {"forecast": {"days": []}}
    coordinator.last_update_errors = set()
    coordinator.requires_api_refresh_for_entry.return_value = True
    coordinator.async_load_forecast_cache = AsyncMock()
    coordinator.async_load_smp_state = AsyncMock()
    coordinator.async_config_entry_first_refresh = AsyncMock()
    coordinator.async_ensure_smp_alerts_initialized = AsyncMock()
    coordinator.async_ensure_quotes_initialized = AsyncMock()
    coordinator._schedule_next_update = MagicMock()
    coordinator._schedule_next_alert_update = MagicMock()
    coordinator.station_rule_manager.async_setup = MagicMock()

    with patch(
        "custom_components.meteocat_community_edition.MeteocatCoordinator",
        return_value=coordinator,
    ):
        assert await async_setup_entry(hass, hub)

    station = next(iter(hub.subentries.values()))
    assert station.title == expected_title


@pytest.mark.asyncio
async def test_station_subentry_title_tracks_device_name_changes(hass):
    """Station configuration titles follow device renames and resets."""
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
            data=MappingProxyType(
                {
                    CONF_MODE: MODE_EXTERNAL,
                    CONF_API_KEY: "station-key",
                    CONF_STATION_CODE: "YM",
                    CONF_STATION_NAME: "Granollers",
                    CONF_STATION_RULES: [{"id": "hot"}],
                }
            ),
            subentry_type="station",
            title="Granollers YM",
            unique_id="YM",
        ),
    )
    device_registry = dr.async_get(hass)
    subentry_id = next(iter(hub.subentries))
    device = device_registry.async_get_or_create(
        config_entry_id=hub.entry_id,
        config_subentry_id=subentry_id,
        identifiers={(DOMAIN, subentry_id)},
        name="Granollers YM",
    )
    device_registry.async_update_device(
        device.id, name_by_user="Estació preferida"
    )
    hass.config_entries.async_forward_entry_setups = AsyncMock()

    coordinator = MagicMock()
    coordinator.data = None
    coordinator.last_update_errors = set()
    coordinator.async_load_forecast_cache = AsyncMock()
    coordinator.async_load_smp_state = AsyncMock()
    coordinator.async_config_entry_first_refresh = AsyncMock()
    coordinator._schedule_next_update = MagicMock()
    coordinator._schedule_next_alert_update = MagicMock()
    coordinator.station_rule_manager.async_setup = MagicMock()

    with patch(
        "custom_components.meteocat_community_edition.MeteocatCoordinator",
        return_value=coordinator,
    ):
        assert await async_setup_entry(hass, hub)

    subentry = next(iter(hub.subentries.values()))
    assert subentry.title == "Configuració de: Estació preferida\u2002\u2002⚡"

    hass.config_entries.async_reload = AsyncMock()
    device_registry.async_update_device(
        device.id, name_by_user="Estació actualitzada"
    )
    await hass.async_block_till_done()
    assert subentry.title == "Configuració de: Estació actualitzada\u2002\u2002⚡"

    device_registry.async_update_device(device.id, name_by_user=None)
    await hass.async_block_till_done()
    assert subentry.title == "Configuració de: Granollers YM\u2002\u2002⚡"


@pytest.mark.asyncio
async def test_hub_setup_and_options_reload_preserve_station_data(hass):
    """Hub setup and options reload restore station data without an API refresh."""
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
            data=MappingProxyType(
                {
                    CONF_MODE: MODE_EXTERNAL,
                    CONF_API_KEY: "station-key",
                    CONF_STATION_CODE: "YM",
                    CONF_STATION_NAME: "Granollers",
                }
            ),
            subentry_type="station",
            title="Granollers YM",
            unique_id="YM",
        ),
    )
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.config_entries.async_reload = AsyncMock()

    coordinators = []
    for _ in range(2):
        coordinator = MagicMock()
        coordinator.data = {"forecast": {"days": []}}
        coordinator.last_successful_update_time = "success"
        coordinator.last_forecast_update = "forecast"
        coordinator.last_measurements_update = "measurements"
        coordinator.last_alert_update = "alerts"
        coordinator.last_update_errors = set()
        coordinator.requires_api_refresh_for_entry.return_value = False
        coordinator.async_load_forecast_cache = AsyncMock()
        coordinator.async_load_smp_state = AsyncMock()
        coordinator.async_config_entry_first_refresh = AsyncMock()
        coordinator.async_ensure_smp_alerts_initialized = AsyncMock()
        coordinator.async_ensure_quotes_initialized = AsyncMock()
        coordinator._schedule_next_update = MagicMock()
        coordinator._schedule_next_alert_update = MagicMock()
        coordinator.station_rule_manager.async_setup = MagicMock()
        coordinators.append(coordinator)

    with patch(
        "custom_components.meteocat_community_edition.MeteocatCoordinator",
        side_effect=coordinators,
    ):
        assert await async_setup_entry(hass, hub)
        subentry_id = next(iter(hub.subentries))
        first_runtime = hub.runtime_data.stations[subentry_id]
        await async_update_options(hass, hub)
        assert await async_setup_entry(hass, hub)

    reloaded_coordinator = hub.runtime_data.stations[subentry_id].coordinator
    assert first_runtime.coordinator.data == reloaded_coordinator.data
    assert reloaded_coordinator._skip_initial_api_update is True
    reloaded_coordinator.async_load_forecast_cache.assert_not_awaited()
    reloaded_coordinator.async_config_entry_first_refresh.assert_awaited_once()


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


def test_station_subentry_updates_and_reauth_use_parent_entry(hass, monkeypatch):
    """Station metadata and reauth requests are directed to the parent hub."""
    parent = MagicMock()
    parent.data = {}
    parent.state = ConfigEntryState.SETUP_IN_PROGRESS
    subentry = ConfigSubentry(
        data=MappingProxyType({CONF_API_KEY: "station-key"}),
        subentry_type="station",
        title="Granollers YM",
        unique_id="YM",
    )
    station_entry = MeteocatStationConfigEntry(parent, subentry)
    assert station_entry.state is ConfigEntryState.SETUP_IN_PROGRESS
    update_subentry = MagicMock()
    monkeypatch.setattr(
        hass.config_entries, "async_update_subentry", update_subentry
    )

    station_entry.async_update_data(hass, {CONF_STATION_NAME: "Granollers"})
    station_entry.async_start_reauth(hass)

    update_subentry.assert_called_once_with(
        parent,
        subentry,
        data={CONF_API_KEY: "station-key", CONF_STATION_NAME: "Granollers"},
    )
    parent.async_start_reauth.assert_called_once_with(
        hass,
        context={"subentry_id": subentry.subentry_id},
        data={CONF_API_KEY: "station-key"},
    )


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
