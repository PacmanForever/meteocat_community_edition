"""Tests for Meteocat binary sensor entities."""
import sys
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import pytest

from custom_components.meteocat_community_edition.binary_sensor import (
    MeteocatCalculatedConditionBinarySensor,
    MeteocatSmpAlertBinarySensor,
    MeteocatUpdateStatusBinarySensor,
)
from custom_components.meteocat_community_edition.const import (
    DOMAIN,
    MANUFACTURER,
    MODE_EXTERNAL,
    MODE_LOCAL,
)


@pytest.fixture
def mock_coordinator_success():
    """Create a mock coordinator with successful update."""
    coordinator = MagicMock()
    coordinator.last_update_success = True
    coordinator.last_successful_update_time = datetime(2025, 11, 27, 12, 0, 0)
    coordinator.enable_forecast_daily = True
    coordinator.enable_forecast_hourly = True
    coordinator.data = {
        "measurements": [{"codi": "YM", "variables": []}],
        "forecast": {"dies": []},
    }
    return coordinator


@pytest.fixture
def mock_coordinator_failure():
    """Create a mock coordinator with failed update."""
    coordinator = MagicMock()
    coordinator.last_update_success = False
    coordinator.last_successful_update_time = None
    coordinator.last_exception = Exception("Connection timeout")
    coordinator.data = {}
    return coordinator


@pytest.fixture
def mock_entry_external():
    """Create a mock config entry for station mode."""
    entry = MagicMock()
    entry.entry_id = "test_entry"
    entry.data = {
        "mode": MODE_EXTERNAL,
        "station_code": "YM",
        "station_name": "Granollers",
    }
    entry.options = {}
    return entry


@pytest.fixture
def mock_entry_locality():
    """Create a mock config entry for municipality mode."""
    entry = MagicMock()
    entry.entry_id = "test_entry"
    entry.data = {
        "mode": MODE_LOCAL,
        "municipality_code": "080193",
        "municipality_name": "Barcelona",
    }
    entry.options = {}
    return entry


def test_binary_sensor_initialization_external_mode(mock_coordinator_success, mock_entry_external):
    """Test binary sensor initialization in station mode."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.unique_id == "test_entry_update_state"
    assert sensor.device_class == "problem"
    assert sensor.entity_category == "diagnostic"
    assert sensor.has_entity_name is True
    assert sensor.translation_key == "update_state"
    assert not hasattr(sensor, "_attr_name")
    assert sensor.entity_id == "binary_sensor.granollers_ym_update"


def test_binary_sensor_initialization_local_mode(mock_coordinator_success, mock_entry_locality):
    """Test binary sensor initialization in municipality mode."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        None,
    )
    
    assert sensor.unique_id == "test_entry_update_state"
    assert sensor.entity_category == "diagnostic"
    assert sensor.has_entity_name is True
    assert sensor.translation_key == "update_state"
    assert not hasattr(sensor, "_attr_name")
    assert sensor.entity_id == "binary_sensor.barcelona_update"


def test_update_status_name_uses_home_assistant_translation(
    mock_coordinator_success, mock_entry_locality
):
    """The sensor exposes its translated name through Home Assistant."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success, mock_entry_locality, "Barcelona", "Barcelona",
        MODE_LOCAL,
    )
    platform_data = SimpleNamespace(
        platform_name=DOMAIN, domain="binary_sensor",
        platform_translations={
            f"component.{DOMAIN}.entity.binary_sensor.update_state.name":
            "Última actualització"
        },
        component_translations={},
    )
    sensor.platform = SimpleNamespace(
        platform_data=platform_data,
        platform_name=DOMAIN,
        domain="binary_sensor",
        platform_translations=platform_data.platform_translations,
        component_translations={},
    )
    sensor.platform_data = platform_data

    assert sensor.name == "Última actualització"


def test_calculated_external_conditions(mock_coordinator_success, mock_entry_external):
    """Test external conditions and calculate muggy from temperature and humidity."""
    mock_coordinator_success.data = {
        "measurements": [
            {
                "variables": [
                    {"codi": 32, "lectures": [{"valor": 0}]},
                    {"codi": 33, "lectures": [{"valor": 70}]},
                    {"codi": 30, "lectures": [{"valor": 1}]},
                ]
            }
        ]
    }
    freezing_sensor = MeteocatCalculatedConditionBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "freezing",
    )
    windy_sensor = MeteocatCalculatedConditionBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "windy",
    )
    muggy_sensor = MeteocatCalculatedConditionBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "muggy",
    )

    assert freezing_sensor.is_on is True
    assert windy_sensor.is_on is True
    assert muggy_sensor.is_on is False
    assert muggy_sensor.available is True

    mock_coordinator_success.data["measurements"][0]["variables"][0]["lectures"][0][
        "valor"
    ] = 25
    assert freezing_sensor.is_on is False
    assert muggy_sensor.is_on is True


@pytest.mark.parametrize(
    "data",
    [
        None,
        {},
        {"measurements": None},
        {"measurements": []},
        {"measurements": [None]},
        {"measurements": [{}]},
        {"measurements": [{"variables": None}]},
        {"measurements": [{"variables": [{"codi": 30, "lectures": []}]}]},
        {
            "measurements": [
                {"variables": [{"codi": 30, "lectures": [{"valor": "invalid"}]}]}
            ]
        },
        {
            "measurements": [
                {"variables": [{"codi": 30, "lectures": [{"valor": "nan"}]}]}
            ]
        },
    ],
)
def test_calculated_external_condition_handles_invalid_measurements(
    mock_coordinator_success, mock_entry_external, data
):
    """Malformed or missing measurements do not produce a condition value."""
    mock_coordinator_success.data = data
    sensor = MeteocatCalculatedConditionBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "windy",
    )

    assert sensor._get_value("wind") is None


def test_local_muggy_uses_configured_dew_point_sensor(mock_entry_locality):
    """Test a configured local dew point sensor takes precedence."""
    from types import SimpleNamespace

    coordinator = MagicMock()
    sensor = MeteocatCalculatedConditionBinarySensor(
        coordinator,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        "muggy",
        {"temperature": "sensor.temperature", "humidity": "sensor.humidity",
         "dew_point": "sensor.dew_point"},
    )
    states = {
        "sensor.temperature": SimpleNamespace(state="30"),
        "sensor.humidity": SimpleNamespace(state="90"),
        "sensor.dew_point": SimpleNamespace(state="18"),
    }
    sensor.hass = MagicMock()
    sensor.hass.states.get.side_effect = states.get

    assert sensor.is_on is True
    assert sensor.available is True

    states["sensor.dew_point"] = SimpleNamespace(state="17.9")
    assert sensor.is_on is False
    states["sensor.dew_point"] = SimpleNamespace(state="unavailable")
    assert sensor.is_on is False
    assert sensor.available is False


@pytest.mark.asyncio
async def test_local_condition_subscribes_to_source_updates(hass, mock_entry_locality):
    """Source-state changes schedule a state write for local conditions."""
    coordinator = MagicMock()
    sensor = MeteocatCalculatedConditionBinarySensor(
        coordinator,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        "windy",
        {"wind": "sensor.wind"},
    )
    sensor.hass = hass
    sensor.async_on_remove = MagicMock()
    unsubscribe = MagicMock()

    with patch(
        "custom_components.meteocat_community_edition.binary_sensor.async_track_state_change_event",
        return_value=unsubscribe,
    ) as track_state_change:
        await sensor.async_added_to_hass()

    track_state_change.assert_called_once_with(
        hass, ["sensor.wind"], sensor._handle_local_update
    )
    sensor.async_on_remove.assert_any_call(unsubscribe)

    sensor.async_write_ha_state = MagicMock()
    sensor._handle_local_update(MagicMock())
    sensor.async_write_ha_state.assert_called_once()


def test_local_muggy_calculates_dew_point_without_wind(mock_entry_locality):
    """Test local muggy fallback calculates dew point from temperature and humidity."""
    from types import SimpleNamespace

    coordinator = MagicMock()
    sensor = MeteocatCalculatedConditionBinarySensor(
        coordinator,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        "muggy",
        {"temperature": "sensor.temperature", "humidity": "sensor.humidity"},
    )
    states = {
        "sensor.temperature": SimpleNamespace(state="25"),
        "sensor.humidity": SimpleNamespace(state="70"),
    }
    sensor.hass = MagicMock()
    sensor.hass.states.get.side_effect = states.get

    assert sensor.available is True
    assert sensor.is_on is True

    states["sensor.humidity"] = SimpleNamespace(state="40")
    assert sensor.is_on is False


def test_local_raining_condition_uses_configured_intensity(mock_entry_locality):
    """Test local rain condition uses only the configured intensity sensor."""
    from types import SimpleNamespace

    mock_entry_locality.data["sensor_rain_intensity"] = "sensor.rain_intensity"
    coordinator = MagicMock()
    sensor = MeteocatCalculatedConditionBinarySensor(
        coordinator,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        "raining",
        {"rain": "sensor.rain_intensity"},
    )
    states = {"sensor.rain_intensity": SimpleNamespace(state="0.2")}
    sensor.hass = MagicMock()
    sensor.hass.states.get.side_effect = states.get

    assert sensor.is_on is True
    assert sensor.available is True

    states["sensor.rain_intensity"] = SimpleNamespace(state="0")
    assert sensor.is_on is False


def test_binary_sensor_success_state(mock_coordinator_success, mock_entry_external):
    """Test binary sensor shows OFF when update is successful (no problem)."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.is_on is False  # OFF = no problem
    assert sensor.icon == "mdi:check-circle"
    
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "ok"
    assert "last_success" in attrs


def test_binary_sensor_failure_state(mock_coordinator_failure, mock_entry_external):
    """Test binary sensor shows ON when update fails (problem detected)."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_failure,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.is_on is True  # ON = problem
    assert sensor.icon == "mdi:alert-circle"
    
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "error"
    assert "error" in attrs
    # Should detect no data available
    assert "No data available" in attrs["error"]


def test_binary_sensor_no_data(mock_coordinator_success, mock_entry_external):
    """Test binary sensor shows ON when coordinator has no data (problem)."""
    mock_coordinator_success.data = {}
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.is_on is True  # ON = problem (no data)
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "error"
    assert "No data available" in attrs["error"]


def test_binary_sensor_external_mode_requires_measurements_or_forecast(mock_coordinator_success, mock_entry_external):
    """Test station mode requires measurements data."""
    # With measurements - no problem
    mock_coordinator_success.data = {
        "measurements": [{"codi": "YM"}],
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.is_on is False  # OFF = no problem
    
    # Without measurements - problem
    mock_coordinator_success.data = {
        "forecast": {"dies": [{"data": "2025-11-27"}]},  # Forecast doesn't help without measurements
    }
    
    assert sensor.is_on is True  # ON = problem (no measurements)
    
    # Empty data - problem
    mock_coordinator_success.data = {}
    
    assert sensor.is_on is True  # ON = problem (no data)


def test_binary_sensor_external_mode_checks_all_api_calls_with_municipality(mock_coordinator_success, mock_entry_external):
    """Test station mode checks ALL API calls when municipality_code is present."""
    # Station with municipality: must check measurements + all forecast calls
    mock_coordinator_success.data = {
        "municipality_code": "080193",
        "measurements": [{"codi": "YM"}],
        "forecast": {"dies": [{"data": "2025-11-27"}]},
        "forecast_hourly": {"dies": [{"data": "2025-11-27"}]},
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    # All calls present - no problem
    assert sensor.is_on is False
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "ok"
    
    # Missing measurements - problem
    mock_coordinator_success.data = {
        "municipality_code": "080193",
        "forecast": {"dies": [{"data": "2025-11-27"}]},
        "forecast_hourly": {"dies": [{"data": "2025-11-27"}]},
    }
    
    assert sensor.is_on is True
    attrs = sensor.extra_state_attributes
    assert "measurements" in attrs["error"]
    
    # Missing forecast - problem
    mock_coordinator_success.data = {
        "municipality_code": "080193",
        "measurements": [{"codi": "YM"}],
        "forecast_hourly": {"dies": [{"data": "2025-11-27"}]},
    }
    
    assert sensor.is_on is True
    attrs = sensor.extra_state_attributes
    assert "forecast" in attrs["error"]


def test_binary_sensor_local_mode_requires_forecast(mock_coordinator_success, mock_entry_locality):
    """Test municipality mode requires ALL forecast data (forecast, hourly)."""
    # Has ALL forecasts - no problem
    mock_coordinator_success.data = {
        "forecast": {"dies": [{"data": "2025-11-27"}]},
        "forecast_hourly": {"dies": [{"data": "2025-11-27"}]},
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        None,
    )
    
    assert sensor.is_on is False  # OFF = no problem
    
    # Only one forecast (missing others) - problem
    mock_coordinator_success.data = {
        "forecast": {"dies": [{"data": "2025-11-27"}]},
    }
    
    assert sensor.is_on is True  # ON = problem (missing hourly)
    
    # No forecast - problem
    mock_coordinator_success.data = {}
    
    assert sensor.is_on is True  # ON = problem (no data)


def test_binary_sensor_local_mode_checks_all_api_calls(mock_coordinator_success, mock_entry_locality):
    """Test municipality mode checks ALL API calls: forecast, forecast_hourly."""
    # All API calls present - no problem
    mock_coordinator_success.data = {
        "forecast": {"dies": [{"data": "2025-11-27"}]},
        "forecast_hourly": {"dies": [{"data": "2025-11-27"}]},
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        None,
    )
    
    assert sensor.is_on is False  # OFF = no problem
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "ok"
    
    # Missing forecast - problem
    mock_coordinator_success.data = {
        "forecast_hourly": {"dies": [{"data": "2025-11-27"}]},
    }
    
    assert sensor.is_on is True  # ON = problem
    attrs = sensor.extra_state_attributes
    assert "forecast" in attrs["error"]
    
    # Missing forecast_hourly - problem
    mock_coordinator_success.data = {
        "forecast": {"dies": [{"data": "2025-11-27"}]},
    }
    
    assert sensor.is_on is True  # ON = problem
    attrs = sensor.extra_state_attributes
    assert "forecast_hourly" in attrs["error"]
    
    # Multiple missing calls
    mock_coordinator_success.data = {
        "forecast": {"dies": [{"data": "2025-11-27"}]},
    }
    
    assert sensor.is_on is True  # ON = problem
    attrs = sensor.extra_state_attributes
    assert "forecast_hourly" in attrs["error"]


def test_binary_sensor_quota_exhausted_external_mode(mock_coordinator_success, mock_entry_external):
    """Test binary sensor detects quota exhaustion in station mode."""
    # Simulate quota exhausted: update success with empty measurements
    mock_coordinator_success.last_update_success = True
    mock_coordinator_success.data = {
        "measurements": [],  # Empty list = quota exhausted
        "quotes": {}
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.is_on is True  # ON = problem (missing data)
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "error"
    assert "quota exhausted" in attrs["error"].lower()


def test_binary_sensor_quota_exhausted_local_mode(mock_coordinator_success, mock_entry_locality):
    """Test binary sensor detects quota exhaustion in municipality mode."""
    # Simulate quota exhausted: update success with empty forecasts
    mock_coordinator_success.last_update_success = True
    mock_coordinator_success.data = {
        "forecast": [],  # Empty list = quota exhausted
        "forecast_hourly": [],
        "quotes": {}
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        None,
    )
    
    assert sensor.is_on is True  # ON = problem (missing data)
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "error"
    assert "quota exhausted" in attrs["error"].lower()


def test_binary_sensor_always_available(mock_coordinator_failure, mock_entry_external):
    """Test binary sensor is always available, even when updates fail."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_failure,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    # Should be available even though coordinator failed
    assert sensor.available is True


def test_smp_alert_sensor_available_after_manual_refresh_without_daily_opt_in(
    mock_coordinator_success, mock_entry_locality
):
    """Manual alert results remain visible when scheduled polling is disabled."""
    mock_coordinator_success.enable_smp_alerts = False
    mock_coordinator_success.comarca_code = "13"
    mock_coordinator_success.data = {"smp_alerts": []}
    sensor = MeteocatSmpAlertBinarySensor(
        mock_coordinator_success,
        mock_entry_locality,
        "Barcelona",
        None,
    )

    assert sensor.available is True


def test_binary_sensor_device_info_external_mode(mock_coordinator_success, mock_entry_external):
    """Test binary sensor device info in station mode."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    device_info = sensor.device_info
    assert device_info["name"] == "Granollers YM"
    assert device_info["model"] == "Estació Meteocat"
    assert device_info["manufacturer"] == MANUFACTURER
    assert device_info["sw_version"] is None
    assert (DOMAIN, "test_entry") in device_info["identifiers"]


def test_binary_sensor_device_info_local_mode(mock_coordinator_success, mock_entry_locality):
    """Test binary sensor device info in municipality mode."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        None,
    )
    
    device_info = sensor.device_info
    assert device_info["name"] == "Barcelona"
    assert device_info["model"] == "Estació Local"
    assert device_info["manufacturer"] == MANUFACTURER
    assert device_info["sw_version"] is None


def test_binary_sensor_icon_when_ok(mock_coordinator_success, mock_entry_external):
    """Test binary sensor shows check-circle icon when no problem."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.is_on is False
    assert sensor.icon == "mdi:check-circle"


def test_binary_sensor_icon_when_problem(mock_coordinator_failure, mock_entry_external):
    """Test binary sensor shows alert-circle icon when problem detected."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_failure,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.is_on is True
    assert sensor.icon == "mdi:alert-circle"


def test_binary_sensor_attributes_when_ok(mock_coordinator_success, mock_entry_external):
    """Test binary sensor attributes when everything is ok."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "ok"
    assert "last_success" in attrs
    assert "error" not in attrs
    assert attrs["last_success"] == "2025-11-27T12:00:00"


def test_binary_sensor_attributes_when_error(mock_coordinator_success, mock_entry_external):
    """Test binary sensor attributes show specific error message."""
    # Simulate empty data (quota exhausted)
    mock_coordinator_success.data = {
        "measurements": [],  # Empty list indicates quota exhausted
        "quotes": {}
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    attrs = sensor.extra_state_attributes
    assert attrs["status"] == "error"
    assert "error" in attrs
    assert "quota exhausted" in attrs["error"].lower()


def test_binary_sensor_device_class_is_problem(mock_coordinator_success, mock_entry_external):
    """Test binary sensor has device_class PROBLEM."""
    from homeassistant.components.binary_sensor import BinarySensorDeviceClass
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.device_class == BinarySensorDeviceClass.PROBLEM


def test_binary_sensor_entity_category_is_diagnostic(mock_coordinator_success, mock_entry_external):
    """Test binary sensor has entity_category DIAGNOSTIC."""
    from homeassistant.helpers.entity import EntityCategory
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert sensor.entity_category == EntityCategory.DIAGNOSTIC


def test_binary_sensor_translation_key(mock_coordinator_success, mock_entry_external):
    """Test binary sensor has correct translation_key."""
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_external,
        "Granollers",
        "Granollers YM",
        MODE_EXTERNAL,
        "YM",
    )
    
    assert hasattr(sensor, "_attr_translation_key")
    assert sensor._attr_translation_key == "update_state"


def test_binary_sensor_ok_disabled_forecast_missing(mock_coordinator_success, mock_entry_locality):
    """Test sensor is OFF (OK) when disabled forecast is missing."""
    # Disable daily forecast
    mock_coordinator_success.enable_forecast_daily = False
    mock_coordinator_success.enable_forecast_hourly = True
    
    mock_coordinator_success.data = {
        "forecast": None,  # Missing, but disabled
        "forecast_hourly": {"dies": [{"data": "2025-11-27"}]},
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        None,
    )
    
    assert sensor.is_on is False
    assert sensor.extra_state_attributes["status"] == "ok"


def test_binary_sensor_ok_disabled_hourly_missing(mock_coordinator_success, mock_entry_locality):
    """Test sensor is OFF (OK) when disabled hourly forecast is missing."""
    # Disable hourly forecast
    mock_coordinator_success.enable_forecast_daily = True
    mock_coordinator_success.enable_forecast_hourly = False
    
    mock_coordinator_success.data = {
        "forecast": {"dies": [{"data": "2025-11-27"}]},
        "forecast_hourly": None,  # Missing, but disabled
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        None,
    )
    
    assert sensor.is_on is False
    assert sensor.extra_state_attributes["status"] == "ok"


def test_binary_sensor_ok_both_disabled_missing(mock_coordinator_success, mock_entry_locality):
    """Test sensor is OFF (OK) when both forecasts are disabled and missing."""
    mock_coordinator_success.enable_forecast_daily = False
    mock_coordinator_success.enable_forecast_hourly = False
    
    mock_coordinator_success.data = {
        "forecast": None,
        "forecast_hourly": None,
    }
    
    sensor = MeteocatUpdateStatusBinarySensor(
        mock_coordinator_success,
        mock_entry_locality,
        "Barcelona",
        "Barcelona",
        MODE_LOCAL,
        None,
    )
    
    assert sensor.is_on is False
    assert sensor.extra_state_attributes["status"] == "ok"

