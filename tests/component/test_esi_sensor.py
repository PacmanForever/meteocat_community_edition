"""Tests for the European Snow Index sensors."""

from unittest.mock import MagicMock

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from custom_components.meteocat_community_edition.const import MODE_EXTERNAL, MODE_LOCAL
from custom_components.meteocat_community_edition.sensor import (
    MeteocatESISensor,
    MeteocatESILiteralSensor,
)


class MockState:
    """Represent a Home Assistant sensor state."""

    def __init__(self, state: str) -> None:
        self.state = state


@pytest.fixture
def mock_coordinator():
    coordinator = MagicMock()
    coordinator.data = {}
    return coordinator


@pytest.fixture
def external_entry():
    entry = MagicMock()
    entry.entry_id = "test_entry"
    entry.data = {
        "mode": MODE_EXTERNAL,
        "station_code": "YM",
    }
    return entry


def test_external_esi_calculates_temperature_plus_derived_dew_point(
    mock_coordinator, external_entry
):
    sensor = MeteocatESISensor(
        mock_coordinator, external_entry, "Test Station YM"
    )
    mock_coordinator.data = {
        "measurements": [
            {
                "variables": [
                    {"codi": 32, "lectures": [{"valor": 20}]},
                    {"codi": 33, "lectures": [{"valor": 50}]},
                ]
            }
        ]
    }

    sensor._update_external_value()

    assert sensor.native_value == pytest.approx(29.26, abs=0.02)
    assert sensor.available is True
    assert sensor.native_unit_of_measurement is None


@pytest.mark.parametrize(
    "measurements",
    [
        [],
        [
            {
                "variables": [
                    {"codi": 33, "lectures": [{"valor": 100}]},
                ]
            }
        ],
        [
            {
                "variables": [
                    {"codi": 99, "lectures": [{"valor": 3}]},
                    {"codi": 32, "lectures": []},
                    {"codi": 33, "lectures": [{"valor": "invalid"}]},
                ]
            }
        ],
    ],
)
def test_external_esi_handles_empty_or_invalid_measurements(
    mock_coordinator, external_entry, measurements
):
    sensor = MeteocatESISensor(
        mock_coordinator, external_entry, "Test Station YM"
    )
    mock_coordinator.data = {"measurements": measurements}

    sensor._update_external_value()

    assert sensor.native_value is None
    assert sensor.available is False


def test_local_esi_uses_configured_dew_point_sensor(
    mock_coordinator,
):
    entry = MagicMock()
    entry.entry_id = "local_entry"
    entry.data = {
        "mode": MODE_LOCAL,
        "sensor_temperature": "sensor.temperature",
        "sensor_humidity": "sensor.humidity",
        "sensor_dew_point": "sensor.dew_point",
    }
    sensor = MeteocatESISensor(mock_coordinator, entry, "Test Municipality")
    sensor.hass = MagicMock()
    sensor.hass.states.get.side_effect = {
        "sensor.temperature": MockState("3"),
        "sensor.dew_point": MockState("-3"),
    }.get

    sensor._update_local_value()

    assert sensor.native_value == 0
    assert sensor.available is True


def test_local_esi_calculates_dew_point_from_humidity(mock_coordinator):
    entry = MagicMock()
    entry.entry_id = "local_entry"
    entry.data = {
        "mode": MODE_LOCAL,
        "sensor_temperature": "sensor.temperature",
        "sensor_humidity": "sensor.humidity",
    }
    sensor = MeteocatESISensor(mock_coordinator, entry, "Test Municipality")
    sensor.hass = MagicMock()
    sensor.hass.states.get.side_effect = {
        "sensor.temperature": MockState("3"),
        "sensor.humidity": MockState("100"),
    }.get

    sensor._update_local_value()

    assert sensor.native_value == 6
    assert sensor.available is True


def test_external_esi_coordinator_update_writes_state(
    mock_coordinator, external_entry
):
    sensor = MeteocatESISensor(
        mock_coordinator, external_entry, "Test Station YM"
    )
    mock_coordinator.data = {
        "measurements": [
            {
                "variables": [
                    {"codi": 32, "lectures": [{"valor": 3}]},
                    {"codi": 33, "lectures": [{"valor": 100}]},
                ]
            }
        ]
    }
    sensor.async_write_ha_state = MagicMock()

    sensor._handle_coordinator_update()

    assert sensor.native_value == 6
    sensor.async_write_ha_state.assert_called_once()


@pytest.mark.parametrize(
    ("states", "expected_available"),
    [
        ({"sensor.temperature": None, "sensor.humidity": MockState("50")}, False),
        (
            {
                "sensor.temperature": MockState("unknown"),
                "sensor.humidity": MockState("50"),
            },
            False,
        ),
        (
            {
                "sensor.temperature": MockState("20"),
                "sensor.humidity": MockState("unavailable"),
            },
            False,
        ),
        (
            {
                "sensor.temperature": MockState("20"),
                "sensor.humidity": MockState("invalid"),
            },
            False,
        ),
        (
            {
                "sensor.temperature": MockState("20"),
                "sensor.humidity": MockState("0"),
            },
            False,
        ),
    ],
)
def test_local_esi_handles_unavailable_or_invalid_sources(
    mock_coordinator, states, expected_available
):
    entry = MagicMock()
    entry.entry_id = "local_entry"
    entry.data = {
        "mode": MODE_LOCAL,
        "sensor_temperature": "sensor.temperature",
        "sensor_humidity": "sensor.humidity",
    }
    sensor = MeteocatESISensor(mock_coordinator, entry, "Test Municipality")
    sensor.hass = MagicMock()
    sensor.hass.states.get.side_effect = states.get

    sensor._update_local_value()

    assert sensor.native_value is None
    assert sensor.available is expected_available


def test_local_esi_is_unavailable_when_direct_dew_point_is_missing(
    mock_coordinator,
):
    entry = MagicMock()
    entry.entry_id = "local_entry"
    entry.data = {
        "mode": MODE_LOCAL,
        "sensor_temperature": "sensor.temperature",
        "sensor_dew_point": "sensor.dew_point",
    }
    sensor = MeteocatESISensor(mock_coordinator, entry, "Test Municipality")
    sensor.hass = MagicMock()
    sensor.hass.states.get.side_effect = {
        "sensor.temperature": MockState("3"),
        "sensor.dew_point": None,
    }.get

    sensor._update_local_value()

    assert sensor.native_value is None
    assert sensor.available is False


@pytest.mark.parametrize(
    ("esi", "expected"),
    [
        (-7, "snow"),
        (0, "snow"),
        (2, "mixed"),
        (4, "mixed"),
        (7, "rain"),
        (12, "rain"),
    ],
)
def test_literal_esi_classifies_index_values(
    mock_coordinator, external_entry, esi, expected
):
    sensor = MeteocatESILiteralSensor(
        mock_coordinator, external_entry, "Test Station YM"
    )

    assert sensor._attr_translation_key == "esi_description"
    assert sensor._attr_unique_id == "test_entry_esi_literal"
    assert sensor.entity_id == "sensor.test_station_ym_esi_literal"

    sensor._set_esi_value(esi)

    assert sensor.native_value == expected
    assert sensor.available is True


def test_literal_esi_is_unavailable_without_calculable_inputs(
    mock_coordinator, external_entry
):
    sensor = MeteocatESILiteralSensor(
        mock_coordinator, external_entry, "Test Station YM"
    )
    mock_coordinator.data = {
        "measurements": [{"variables": [{"codi": 32, "lectures": [{"valor": 2}]}]}]
    }

    sensor._update_external_value()

    assert sensor.native_value is None
    assert sensor.available is False


@pytest.mark.asyncio
async def test_local_esi_registers_and_handles_source_updates(mock_coordinator):
    entry = MagicMock()
    entry.entry_id = "local_entry"
    entry.data = {
        "mode": MODE_LOCAL,
        "sensor_temperature": "sensor.temperature",
        "sensor_humidity": "sensor.humidity",
    }
    sensor = MeteocatESISensor(mock_coordinator, entry, "Test Municipality")
    sensor.hass = MagicMock()
    sensor.hass.states.get.side_effect = {
        "sensor.temperature": MockState("3"),
        "sensor.humidity": MockState("100"),
    }.get
    sensor.async_on_remove = MagicMock()
    sensor.async_write_ha_state = MagicMock()
    listener = MagicMock()

    with (
        patch(
            "custom_components.meteocat_community_edition.sensor_derived.CoordinatorEntity.async_added_to_hass",
            new_callable=AsyncMock,
        ),
        patch(
            "custom_components.meteocat_community_edition.sensor_derived.async_track_state_change_event",
            return_value=listener,
        ) as track_state_change,
    ):
        await sensor.async_added_to_hass()
        sensor._handle_local_update(MagicMock())

    track_state_change.assert_called_once_with(
        sensor.hass,
        ["sensor.temperature", "sensor.humidity"],
        sensor._handle_local_update,
    )
    sensor.async_on_remove.assert_called_once_with(listener)
    sensor.async_write_ha_state.assert_called_once()
    assert sensor.native_value == 6


@pytest.mark.asyncio
async def test_external_esi_updates_when_added_to_hass(
    mock_coordinator, external_entry
):
    sensor = MeteocatESISensor(
        mock_coordinator, external_entry, "Test Station YM"
    )
    mock_coordinator.data = {
        "measurements": [
            {
                "variables": [
                    {"codi": 32, "lectures": [{"valor": 3}]},
                    {"codi": 33, "lectures": [{"valor": 100}]},
                ]
            }
        ]
    }

    with patch(
        "custom_components.meteocat_community_edition.sensor_derived.CoordinatorEntity.async_added_to_hass",
        new_callable=AsyncMock,
    ):
        await sensor.async_added_to_hass()

    assert sensor.native_value == 6
    assert sensor.available is True
