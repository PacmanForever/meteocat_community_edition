"""Test binary sensor setup for different modes."""
import pytest
from unittest.mock import MagicMock, patch
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from custom_components.meteocat_community_edition.binary_sensor import (
    MeteocatCalculatedConditionBinarySensor,
    MeteocatForecastConfigurationBinarySensor,
    MeteocatSmpAlertBinarySensor,
    MeteocatSmpAlertsEnabledBinarySensor,
    async_setup_entry,
)
from custom_components.meteocat_community_edition.const import (
    CONF_MODE,
    CONF_MUNICIPALITY_CODE,
    CONF_MUNICIPALITY_NAME,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    DOMAIN,
    MODE_EXTERNAL,
    MODE_LOCAL,
)
from pytest_homeassistant_custom_component.common import MockConfigEntry

@pytest.fixture
def mock_coordinator():
    """Mock the coordinator."""
    coordinator = MagicMock()
    return coordinator

async def test_binary_sensor_setup_external(hass: HomeAssistant, mock_coordinator):
    """Test setup with external mode."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "X4",
            CONF_STATION_NAME: "Test Station",
        },
    )
    entry.add_to_hass(hass)
    
    entry.runtime_data = mock_coordinator
    mock_coordinator.data = {}
    mock_coordinator.enable_forecast_daily = True
    mock_coordinator.enable_forecast_hourly = False
    
    mock_add_entities = MagicMock()
    
    await async_setup_entry(hass, entry, mock_add_entities)
    
    assert mock_add_entities.call_count == 1
    args = mock_add_entities.call_args[0][0]
    assert len(args) == 17
    config_sensor = next(
        entity
        for entity in args
        if isinstance(entity, MeteocatSmpAlertsEnabledBinarySensor)
    )
    assert config_sensor._attr_entity_category.value == "diagnostic"
    assert config_sensor.entity_id == (
        "binary_sensor.test_station_hazard_alerts_enabled"
    )
    mock_coordinator.enable_smp_alerts = False
    assert config_sensor.is_on is False
    assert config_sensor.icon == "mdi:check-circle"
    mock_coordinator.enable_smp_alerts = True
    assert config_sensor.is_on is True
    assert config_sensor.icon == "mdi:alert-circle"
    forecast_sensors = {
        entity._forecast_type: entity
        for entity in args
        if isinstance(entity, MeteocatForecastConfigurationBinarySensor)
    }
    assert set(forecast_sensors) == {"daily", "hourly"}
    assert forecast_sensors["daily"].is_on is True
    assert forecast_sensors["daily"].entity_id == (
        "binary_sensor.test_station_x4_forecast_daily_enabled"
    )
    assert forecast_sensors["daily"].icon == "mdi:calendar-check"
    assert forecast_sensors["hourly"].is_on is False
    assert forecast_sensors["hourly"].icon == "mdi:calendar-remove"
    assert all(
        entity._attr_entity_category.value == "diagnostic"
        for entity in forecast_sensors.values()
    )
    alert_entities = [
        entity for entity in args if isinstance(entity, MeteocatSmpAlertBinarySensor)
    ]
    assert len(alert_entities) == 10
    assert all(entity.device_class is None for entity in alert_entities)
    assert sum(entity._meteor_key is None for entity in alert_entities) == 1
    meteor_entities = [
        entity for entity in alert_entities if entity._meteor_key is not None
    ]
    assert {
        entity._attr_translation_key for entity in meteor_entities
    } == {
        "smp_alert_rain_accumulation",
        "smp_alert_rain_intensity",
        "smp_alert_wind",
        "smp_alert_heat",
        "smp_alert_cold",
        "smp_alert_sea_state",
        "smp_alert_snow",
        "smp_alert_night_heat",
        "smp_alert_violent_weather",
    }
    assert all(entity.has_entity_name for entity in alert_entities)
    assert next(entity for entity in alert_entities if entity._meteor_key is None).entity_id == (
        "binary_sensor.test_station_alert_all"
    )
    assert next(
        entity for entity in alert_entities if entity._meteor_key == "wind"
    ).entity_id == "binary_sensor.test_station_alert_wind"
    violent_weather_sensor = next(
        entity for entity in meteor_entities if entity._meteor_key == "violent_weather"
    )
    assert violent_weather_sensor.entity_id == (
        "binary_sensor.test_station_alert_violent_weather"
    )
    assert violent_weather_sensor.icon == "mdi:check-circle"
    mock_coordinator.data = {"smp_alerts": [{"meteor": "Temps violent"}]}
    assert violent_weather_sensor.is_on
    assert violent_weather_sensor.icon == "mdi:alert"
    conditions = {
        entity._condition: entity
        for entity in args
        if isinstance(entity, MeteocatCalculatedConditionBinarySensor)
    }
    assert set(conditions) == {"freezing", "windy", "muggy"}
    assert conditions["freezing"].entity_id == (
        "binary_sensor.test_station_x4_freezing"
    )
    assert all(not entity.available for entity in conditions.values())

    mock_coordinator.data = {
        "measurements": [
            {
                "variables": [
                    {"codi": 30, "lectures": [{"valor": 5}]},
                    {"codi": 32, "lectures": [{"valor": 10}]},
                    {"codi": 33, "lectures": [{"valor": 50}]},
                ]
            }
        ]
    }
    assert all(entity.available for entity in conditions.values())

async def test_binary_sensor_setup_local(hass: HomeAssistant, mock_coordinator):
    """Test setup with local mode."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_MODE: MODE_LOCAL,
            CONF_MUNICIPALITY_CODE: "080193",
            CONF_MUNICIPALITY_NAME: "Barcelona",
        },
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)
    registry.async_get_or_create(
        "binary_sensor",
        DOMAIN,
        f"{entry.entry_id}_update_state",
        suggested_object_id="barcelona_update_state",
        config_entry=entry,
    )
    
    entry.runtime_data = mock_coordinator
    
    mock_add_entities = MagicMock()
    
    await async_setup_entry(hass, entry, mock_add_entities)
    
    assert mock_add_entities.call_count == 1
    args = mock_add_entities.call_args[0][0]
    assert len(args) == 14
    alert_entities = [
        entity for entity in args if isinstance(entity, MeteocatSmpAlertBinarySensor)
    ]
    assert len(alert_entities) == 10
    entity = next(
        entity
        for entity in args
        if getattr(entity, "_attr_translation_key", None) == "update_state"
    )
    assert entity._mode == MODE_LOCAL
    # Check that for local, name is just municipality name
    assert entity._attr_name == "Última actualització correcte"
    assert entity.entity_id == "binary_sensor.barcelona_update"
    assert registry.async_get_entity_id(
        "binary_sensor", DOMAIN, f"{entry.entry_id}_update_state"
    ) == "binary_sensor.barcelona_update"


async def test_binary_sensor_setup_adds_only_conditions_with_configured_sources(
    hass: HomeAssistant, mock_coordinator
):
    """Test local condition entities are created only when their inputs are configured."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_MODE: MODE_LOCAL,
            CONF_MUNICIPALITY_CODE: "080193",
            CONF_MUNICIPALITY_NAME: "Barcelona",
            "sensor_temperature": "sensor.temperature",
            "sensor_humidity": "sensor.humidity",
        },
    )
    entry.add_to_hass(hass)
    entry.runtime_data = mock_coordinator
    mock_add_entities = MagicMock()

    await async_setup_entry(hass, entry, mock_add_entities)

    entities = mock_add_entities.call_args[0][0]
    conditions = [
        entity
        for entity in entities
        if isinstance(entity, MeteocatCalculatedConditionBinarySensor)
    ]
    assert {entity._condition for entity in conditions} == {"freezing", "muggy"}
    freezing_sensor = next(
        entity for entity in conditions if entity._condition == "freezing"
    )
    assert freezing_sensor.entity_id == "binary_sensor.barcelona_freezing"


async def test_binary_sensor_setup_local_muggy_with_configured_dew_point(
    hass: HomeAssistant, mock_coordinator
):
    """Create muggy when only a direct dew point source is configured."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_MODE: MODE_LOCAL,
            CONF_MUNICIPALITY_CODE: "080193",
            CONF_MUNICIPALITY_NAME: "Barcelona",
            "sensor_dew_point": "sensor.dew_point",
        },
    )
    entry.add_to_hass(hass)
    entry.runtime_data = mock_coordinator
    mock_add_entities = MagicMock()

    await async_setup_entry(hass, entry, mock_add_entities)

    conditions = [
        entity
        for entity in mock_add_entities.call_args[0][0]
        if isinstance(entity, MeteocatCalculatedConditionBinarySensor)
    ]
    assert {entity._condition for entity in conditions} == {"muggy"}


async def test_binary_sensor_setup_external_muggy_needs_no_wind(
    hass: HomeAssistant, mock_coordinator
):
    """Create external muggy when XEMA temperature and humidity are available."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "X4",
            CONF_STATION_NAME: "Test Station",
        },
    )
    entry.add_to_hass(hass)
    mock_coordinator.data = {
        "measurements": [
            {
                "variables": [
                    {"codi": 32, "lectures": [{"valor": 25}]},
                    {"codi": 33, "lectures": [{"valor": 70}]},
                ]
            }
        ]
    }
    entry.runtime_data = mock_coordinator
    mock_add_entities = MagicMock()

    await async_setup_entry(hass, entry, mock_add_entities)

    conditions = [
        entity
        for entity in mock_add_entities.call_args[0][0]
        if isinstance(entity, MeteocatCalculatedConditionBinarySensor)
    ]
    assert {entity._condition for entity in conditions} == {"freezing", "windy", "muggy"}
    muggy_sensor = next(
        entity for entity in conditions if entity._condition == "muggy"
    )
    assert muggy_sensor.available is True
    assert muggy_sensor.is_on is True
    windy_sensor = next(
        entity for entity in conditions if entity._condition == "windy"
    )
    assert windy_sensor.available is False
