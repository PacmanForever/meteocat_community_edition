"""Test local weather condition logic coverage."""
from unittest.mock import MagicMock, patch
import pytest
from homeassistant.const import STATE_UNKNOWN, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.components.weather import (
    ATTR_CONDITION_SUNNY,
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_RAINY,
)

from custom_components.meteocat_community_edition.weather import MeteocatLocalWeather
from custom_components.meteocat_community_edition.const import (
    CONF_MUNICIPALITY_NAME,
    CONF_SENSOR_RAIN_INTENSITY,
    CONF_SENSOR_WIND_GUST,
    CONF_SENSOR_WIND_SPEED,
    CONF_SENSOR_DEW_POINT,
    DOMAIN,
)

@pytest.fixture
def mock_coordinator():
    """Mock the coordinator."""
    coordinator = MagicMock()
    coordinator.data = {
        "forecast": {
            "dies": [
                {
                    "variables": {
                        "estatCel": {"valor": 1},  # Sunny
                        "precipitacio": {"valor": 0},
                    }
                }
            ]
        }
    }
    return coordinator

@pytest.fixture
def mock_config_entry():
    """Mock the config entry."""
    entry = MagicMock()
    entry.entry_id = "test_entry_id"
    entry.data = {
        CONF_MUNICIPALITY_NAME: "Test Municipality",
        "mapping_type": "meteocat",
        "custom_condition_mapping": {},
        "local_condition_entity": "sensor.local_condition",
        CONF_SENSOR_RAIN_INTENSITY: "sensor.rain_intensity",
        CONF_SENSOR_WIND_GUST: "sensor.wind_gust",
        CONF_SENSOR_WIND_SPEED: "sensor.wind_speed",
        CONF_SENSOR_DEW_POINT: "sensor.dew_point",
    }
    return entry

async def test_local_condition_entity_numeric_state(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test local condition entity returning a numeric state that maps to a condition."""
    # Setup entity
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    # Patch _is_night to return False to ensure we get "sunny" and not "clear-night"
    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        # Mock sensor state "1" (Sunny in default mapping)
        hass.states.async_set("sensor.local_condition", "1")
        
        assert weather.condition == "sunny"

async def test_local_condition_entity_sunny_becomes_clear_night_at_night(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """A mapped sunny local condition should become clear-night after sunset."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    hass.states.async_set("sensor.local_condition", "1")

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=True):
        assert weather.condition == "clear-night"

async def test_local_condition_entity_valid_string_state(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test local condition entity returning a valid condition string."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    # Mock sensor state "rainy"
    hass.states.async_set("sensor.local_condition", "rainy")
    
    assert weather.condition == "rainy"

async def test_local_condition_entity_custom_mapping(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test local condition entity with custom mapping."""
    # update config for custom mapping
    mock_config_entry.data["mapping_type"] = "custom"
    mock_config_entry.data["custom_condition_mapping"] = {"100": "pouring"}
    
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    # Mock sensor state "100"
    hass.states.async_set("sensor.local_condition", "100")
    
    assert weather.condition == "pouring"

async def test_local_condition_entity_invalid_state_returns_none(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test that invalid state in condition entity falls back to forecast."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    # Local condition invalid
    hass.states.async_set("sensor.local_condition", "invalid_garbage")
    # Rain sensor active
    hass.states.async_set("sensor.rain_intensity", "5.0")
    
    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        # Invalid local value should fall back to forecast data
        assert weather.condition == "rainy"

async def test_local_condition_entity_unknown_unavailable(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test local condition entity being unknown or unavailable."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        hass.states.async_set("sensor.local_condition", STATE_UNKNOWN)
        
        # Should fall back to forecast (sunny/cloudy from mock_coordinator)
        assert weather.condition == "sunny" 

async def test_local_condition_entity_mapping_miss(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test local condition entity value not found in mapping falls back to forecast."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    # "999" is not in default map
    hass.states.async_set("sensor.local_condition", "999")
    
    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition == "sunny"

async def test_local_weather_tracks_local_condition_entity(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test the local condition entity is included in tracked sensor updates."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    with patch(
        "custom_components.meteocat_community_edition.weather.MeteocatWeather.async_added_to_hass",
        return_value=None,
    ), patch(
        "homeassistant.helpers.event.async_track_state_change_event"
    ) as mock_track:
        weather.async_on_remove = MagicMock()

        await weather.async_added_to_hass()

        tracked_entities = mock_track.call_args.args[1]
        assert "sensor.local_condition" in tracked_entities
        assert "sensor.rain_intensity" in tracked_entities

async def test_get_sensor_value_error_handling(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test _get_sensor_value error cases."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass
    weather._sensors["temp"] = "sensor.temp"

    # Case 1: State is not a number
    hass.states.async_set("sensor.temp", "not_a_number")
    assert weather._get_sensor_value("temp") is None

    # Case 2: Entity does not exist
    # (no state set)
    assert weather._get_sensor_value("non_existent") is None

async def test_forecast_daily_full_attributes(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test async_forecast_daily with all attributes to hit parsing logic."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    
    # beef up the coordinator data
    mock_coordinator.data["forecast"] = {
        "dies": [
            {
                "data": "2023-10-27Z",
                "variables": {
                    "tmin": {"valor": 10.0},
                    "tmax": {"valor": 20.0},
                    "estatCel": {"valor": 1},
                    "precipitacio": {"valor": 50}, # 50% probability
                }
            }
        ]
    }
    
    forecast = await weather.async_forecast_daily()
    assert len(forecast) == 1
    item = forecast[0]
    assert item["native_templow"] == 10.0
    assert item["native_temperature"] == 20.0
    assert item["condition"] == "sunny"
    assert item["precipitation_probability"] == 50.0

async def test_forecast_daily_bad_data(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Test async_forecast_daily with bad data types."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    
    mock_coordinator.data["forecast"] = {
        "dies": [
            {
                "data": "2023-10-27Z",
                "variables": {
                    "tmin": {"valor": "bad"},
                    "tmax": {"valor": "bad"},
                    "precipitacio": {"valor": "bad"},
                }
            }
        ]
    }
    
    forecast = await weather.async_forecast_daily()
    assert len(forecast) == 1
    # Should have datetime but missing other values
    assert "native_templow" not in forecast[0]

async def test_calculated_condition_rainy_override_precedes_local_mapping(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Rain intensity should override the mapped local condition."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    hass.states.async_set("sensor.local_condition", "1")
    hass.states.async_set("sensor.rain_intensity", "5")

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition == "rainy"

async def test_calculated_condition_pouring(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Rain intensity between 10 and 49 should force pouring."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    hass.states.async_set("sensor.rain_intensity", "12")

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition == "pouring"

async def test_calculated_condition_lightning_rainy(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Very high rain intensity should force lightning-rainy."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    hass.states.async_set("sensor.rain_intensity", "50")

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition == "lightning-rainy"

async def test_calculated_condition_windy(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Zero rain plus gust over threshold should force windy."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    hass.states.async_set("sensor.rain_intensity", "0")
    hass.states.async_set("sensor.wind_gust", "21")

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition == "windy"

async def test_calculated_condition_fog(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Fog should require zero rain, high humidity, a close dew point and light wind."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass
    weather._sensors["temp"] = "sensor.temp"
    weather._sensors["humidity"] = "sensor.humidity"

    hass.states.async_set("sensor.rain_intensity", "0")
    hass.states.async_set("sensor.humidity", "97")
    hass.states.async_set("sensor.wind_speed", "4.9")
    hass.states.async_set("sensor.temp", "12.2")
    hass.states.async_set("sensor.dew_point", "11.8")

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition == "fog"

@pytest.mark.parametrize(
    ("temperature", "wind_speed"),
    [
        ("12.3", "4.9"),
        ("12.2", "5"),
        ("12.2", None),
    ],
)
async def test_calculated_condition_fog_requires_close_dew_point_and_light_wind(
    hass: HomeAssistant, mock_coordinator, mock_config_entry, temperature, wind_speed
):
    """Fog should not be inferred at the dew point or wind speed boundaries."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass
    weather._sensors["temp"] = "sensor.temp"
    weather._sensors["humidity"] = "sensor.humidity"

    hass.states.async_set("sensor.rain_intensity", "0")
    hass.states.async_set("sensor.humidity", "97")
    hass.states.async_set("sensor.temp", temperature)
    hass.states.async_set("sensor.dew_point", "11.8")
    if wind_speed is not None:
        hass.states.async_set("sensor.wind_speed", wind_speed)

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition == "sunny"

async def test_calculated_condition_priority(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Higher priority calculated overrides should win when multiple rules match."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    hass.states.async_set("sensor.rain_intensity", "0")
    hass.states.async_set("sensor.wind_gust", "30")
    hass.states.async_set("sensor.humidity", "99")
    hass.states.async_set("sensor.temp", "10.0")
    hass.states.async_set("sensor.dew_point", "9.5")

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition == "windy"

async def test_calculated_condition_hail_not_forced(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Hail should not be inferred in this iteration."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    hass.states.async_set("sensor.rain_intensity", "80")

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition != "hail"
        assert weather.condition == "lightning-rainy"

async def test_calculated_condition_requires_needed_sensors(hass: HomeAssistant, mock_coordinator, mock_config_entry):
    """Fog should not be calculated when required sensors are missing."""
    weather = MeteocatLocalWeather(mock_coordinator, mock_config_entry)
    weather.hass = hass

    hass.states.async_set("sensor.rain_intensity", "0")
    hass.states.async_set("sensor.humidity", "97")

    with patch.object(MeteocatLocalWeather, "_is_night", return_value=False):
        assert weather.condition == "sunny"