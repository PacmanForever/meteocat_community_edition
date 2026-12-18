"""Tests for the European Snow Index sensors."""

from unittest.mock import MagicMock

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
