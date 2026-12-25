"""Sensor entities for Meteocat (Community Edition).

This module provides all sensor entities for both MODE_EXTERNAL and MODE_LOCAL.

Geographic sensors (Comarca, Municipi, Prov\u00edncia):
- Data source: entry.data (static metadata saved during config_flow)
- NO API calls during runtime (quota optimization)
- Conditionally created based on data availability

Timestamp sensors:
- \u00daltima actualitzaci\u00f3: Last successful update time (from coordinator)
- Pr\u00f2xima actualitzaci\u00f3: Next scheduled update time (from coordinator.next_scheduled_update)
- Category: diagnostic

Last updated: 2025-11-27
"""
from __future__ import annotations

import logging

from homeassistant.components.sensor import (
    SensorEntity,
)
from homeassistant.helpers import entity_registry as er
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_MODE,
    CONF_MUNICIPALITY_CODE,
    CONF_MUNICIPALITY_NAME,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    CONF_SENSOR_TEMPERATURE,
    CONF_SENSOR_HUMIDITY,
    CONF_SENSOR_DEW_POINT,
    CONF_SENSOR_WIND_SPEED,
    DOMAIN,
    MODE_LOCAL,
    MODE_EXTERNAL,
)
from .coordinator import MeteocatConfigEntry, MeteocatCoordinator

from .sensor_quota import (
    MeteocatQuotaSensor,
    MeteocatQuotaSummarySensor,
    MeteocatEstimatedDaysRemainingSensor,
)
from .sensor_measurements import (
    MeteocatXemaSensor,
    SENSOR_TYPES,
)
from .sensor_forecast import (
    MeteocatForecastSensor,
)
from .sensor_updates import (
    MeteocatLastUpdateSensor,
    MeteocatNextForecastUpdateSensor,
    MeteocatLastForecastUpdateSensor,
    MeteocatLastAlertsUpdateSensor,
    MeteocatLastQuotesUpdateSensor,
    MeteocatNextUpdateSensor,
    MeteocatUpdateTimeSensor,
)
from .sensor_location import (
    MeteocatAltitudeSensor,
    MeteocatLatitudeSensor,
    MeteocatLongitudeSensor,
    MeteocatMunicipalityNameSensor,
    MeteocatComarcaNameSensor,
    MeteocatMunicipalityLatitudeSensor,
    MeteocatMunicipalityLongitudeSensor,
    MeteocatProvinciaNameSensor,
    MeteocatStationComarcaNameSensor,
    MeteocatStationMunicipalityNameSensor,
    MeteocatStationProvinciaNameSensor,
)
from .sensor_derived import (
    MeteocatUTCISensor,
    MeteocatUTCILiteralSensor,
    MeteocatBeaufortSensor,
    MeteocatBeaufortDescriptionSensor,
    MeteocatESISensor,
    MeteocatESILiteralSensor,
)
from .hub import station_entries_for_platform

_LOGGER = logging.getLogger(__name__)
PARALLEL_UPDATES = 0


# Sensor types configuration
# Maps variable code to sensor configuration


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MeteocatConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up sensors for each station service in this hub."""
    for station_entry, subentry_id in station_entries_for_platform(entry):
        def add_station_entities(
            station_entities: list[SensorEntity],
            update_before_add: bool = False,
        ) -> None:
            if subentry_id is None:
                if update_before_add:
                    async_add_entities(station_entities, True)
                else:
                    async_add_entities(station_entities)
            else:
                if update_before_add:
                    async_add_entities(
                        station_entities,
                        True,
                        config_subentry_id=subentry_id,
                    )
                else:
                    async_add_entities(
                        station_entities, config_subentry_id=subentry_id
                    )

        await _async_setup_station(hass, station_entry, add_station_entities)


def _create_quota_entities(
    coordinator: MeteocatCoordinator,
    entry: MeteocatConfigEntry,
    entity_name: str,
    device_name: str,
    mode: str,
    station_code: str | None,
) -> list[SensorEntity]:
    """Create per-plan quota sensors from the coordinator's current data."""
    data = coordinator.data
    quotes = data.get("quotes") if isinstance(data, dict) else None
    plans = quotes.get("plans") if isinstance(quotes, dict) else None
    if not isinstance(plans, list):
        return []

    entities: list[SensorEntity] = []
    for plan in plans:
        if not isinstance(plan, dict) or not isinstance(plan.get("nom"), str):
            continue

        plan_name = plan["nom"].lower()
        if "refer" in plan_name or "xdde" in plan_name:
            continue
        if mode == MODE_LOCAL and "xema" in plan_name:
            continue

        plan_station_code = station_code if mode == MODE_EXTERNAL else None
        entities.extend(
            [
                MeteocatQuotaSensor(
                    coordinator,
                    entry,
                    plan,
                    entity_name,
                    device_name,
                    mode,
                    plan_station_code,
                ),
                MeteocatEstimatedDaysRemainingSensor(
                    coordinator,
                    entry,
                    plan,
                    entity_name,
                    device_name,
                    mode,
                    plan_station_code,
                ),
            ]
        )

    return entities


async def _async_setup_station(
    hass: HomeAssistant,
    entry: MeteocatConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Meteocat sensor entities."""
    coordinator: MeteocatCoordinator = entry.runtime_data
    
    # Create sensor list
    entities: list[SensorEntity] = []
    
    # Get entity name based on mode
    mode = entry.data.get(CONF_MODE, MODE_EXTERNAL)
    station_code = entry.data.get(CONF_STATION_CODE, "")
    municipality_code = entry.data.get(CONF_MUNICIPALITY_CODE, "")
    
    if mode == MODE_EXTERNAL:
        station_name = entry.data.get(CONF_STATION_NAME, f"Station {station_code}")
        entity_name = station_name  # Visual name without code (for forecast sensors)
        entity_name_with_code = f"{station_name} {station_code}"  # For device grouping
        
        # Determine available variables from coordinator data
        available_variables = set()
        if (coordinator.data and 
            "measurements" in coordinator.data and 
            isinstance(coordinator.data.get("measurements"), list) and 
            len(coordinator.data["measurements"]) > 0):
             vars_list = coordinator.data["measurements"][0].get("variables", [])
             for v in vars_list:
                 if "codi" in v:
                     available_variables.add(v["codi"])
                     available_variables.add(str(v["codi"]))

        # Add XEMA sensors
        for variable_code in SENSOR_TYPES:
            entities.append(
                MeteocatXemaSensor(coordinator, entry, entity_name, variable_code)
            )
        
        # Add UTCI Sensor (External)
        entities.append(MeteocatUTCISensor(coordinator, entry, entity_name_with_code))
        # Add UTCI Literal Sensor (External)
        entities.append(MeteocatUTCILiteralSensor(coordinator, entry, entity_name_with_code))
        entities.append(MeteocatESISensor(coordinator, entry, entity_name_with_code))
        entities.append(
            MeteocatESILiteralSensor(coordinator, entry, entity_name_with_code)
        )

        # Add Beaufort Sensors (External) - Only if Wind Speed (30) is monitored
        # Check against int 30 (usual) or string "30" (just in case)
        if 30 in available_variables or "30" in available_variables:
            entities.append(MeteocatBeaufortSensor(coordinator, entry, entity_name_with_code))
            entities.append(MeteocatBeaufortDescriptionSensor(coordinator, entry, entity_name_with_code))
    else:
        entity_name = entry.data.get(
            CONF_MUNICIPALITY_NAME, f"Municipality {municipality_code}"
        )
        entity_name_with_code = entity_name  # For device grouping

        # Add UTCI Sensor (Local)
        if (entry.data.get(CONF_SENSOR_TEMPERATURE) and 
            entry.data.get(CONF_SENSOR_HUMIDITY) and 
            entry.data.get(CONF_SENSOR_WIND_SPEED)):
            entities.append(MeteocatUTCISensor(coordinator, entry, entity_name_with_code))
            entities.append(MeteocatUTCILiteralSensor(coordinator, entry, entity_name_with_code))

        if entry.data.get(CONF_SENSOR_TEMPERATURE) and (
            entry.data.get(CONF_SENSOR_HUMIDITY)
            or entry.data.get(CONF_SENSOR_DEW_POINT)
        ):
            entities.append(MeteocatESISensor(coordinator, entry, entity_name_with_code))
            entities.append(
                MeteocatESILiteralSensor(coordinator, entry, entity_name_with_code)
            )
        
        # Add Beaufort Sensors (Local)
        if entry.data.get(CONF_SENSOR_WIND_SPEED):
            entities.append(MeteocatBeaufortSensor(coordinator, entry, entity_name_with_code))
            entities.append(MeteocatBeaufortDescriptionSensor(coordinator, entry, entity_name_with_code))
    
    # Clean up forecast sensors if disabled or not supported in current mode
    try:
        registry = er.async_get(hass)
        for forecast_type in ["hourly", "daily"]:
            # Check if enabled config
            is_enabled = getattr(coordinator, f"enable_forecast_{forecast_type}", False)
            
            # Sensors are only supported in LOCAL mode currently
            should_exist = (mode == MODE_LOCAL) and is_enabled
            
            if not should_exist:
                unique_id = f"{entry.entry_id}_forecast_{forecast_type}"
                if entity_id := registry.async_get_entity_id("sensor", DOMAIN, unique_id):
                    _LOGGER.debug("Removing disabled/unsupported forecast sensor: %s", entity_id)
                    registry.async_remove(entity_id)
    except Exception as err:
        _LOGGER.warning("Error cleaning up disabled sensors: %s", err)

    # Add forecast sensors for local mode
    if mode == MODE_LOCAL:
        if coordinator.enable_forecast_hourly:
            entities.append(MeteocatForecastSensor(coordinator, entry, entity_name_with_code, entity_name, "hourly"))
        if coordinator.enable_forecast_daily:
            entities.append(MeteocatForecastSensor(coordinator, entry, entity_name_with_code, entity_name, "daily"))
            
        # Add municipality info sensors
        entities.extend([
            MeteocatMunicipalityNameSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code),
            MeteocatComarcaNameSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code),
        ])
        
        # Add province name sensor if available
        if entry.data.get("provincia_name"):
            entities.append(
                MeteocatProvinciaNameSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code)
            )
        
        # Add coordinate sensors if data available
        if entry.data.get("municipality_lat") is not None:
            entities.append(
                MeteocatMunicipalityLatitudeSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code)
            )
        if entry.data.get("municipality_lon") is not None:
            entities.append(
                MeteocatMunicipalityLongitudeSensor(coordinator, entry, entity_name, entity_name_with_code, municipality_code)
            )
    
    quota_entities = _create_quota_entities(
        coordinator,
        entry,
        entity_name,
        entity_name_with_code,
        mode,
        station_code if mode == MODE_EXTERNAL else None,
    )
    entities.extend(quota_entities)
    
    entities.append(
        MeteocatQuotaSummarySensor(
            coordinator,
            entry,
            entity_name,
            entity_name_with_code,
            mode,
            station_code if mode == MODE_EXTERNAL else None,
        )
    )

    # Add update timestamp sensors (for both modes)
    entities.extend([
        MeteocatLastUpdateSensor(coordinator, entry, entity_name, entity_name_with_code, mode, station_code if mode == MODE_EXTERNAL else None),
        MeteocatNextUpdateSensor(coordinator, entry, entity_name, entity_name_with_code, mode, station_code if mode == MODE_EXTERNAL else None),
        MeteocatLastAlertsUpdateSensor(
            coordinator,
            entry,
            entity_name,
            entity_name_with_code,
            mode,
            station_code if mode == MODE_EXTERNAL else None,
        ),
        MeteocatLastQuotesUpdateSensor(
            coordinator,
            entry,
            entity_name,
            entity_name_with_code,
            mode,
            station_code if mode == MODE_EXTERNAL else None,
        ),
        MeteocatUpdateTimeSensor(coordinator, entry, entity_name, entity_name_with_code, mode, 1, station_code if mode == MODE_EXTERNAL else None),
        MeteocatUpdateTimeSensor(coordinator, entry, entity_name, entity_name_with_code, mode, 2, station_code if mode == MODE_EXTERNAL else None),
    ])
    
    # Add forecast update sensors for Meteocat stations only.
    if mode == MODE_EXTERNAL:
        entities.extend([
            MeteocatNextForecastUpdateSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
            MeteocatLastForecastUpdateSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
        ])
    
    # Add 3rd update time sensor if configured
    if coordinator.update_time_3:
        entities.append(
            MeteocatUpdateTimeSensor(coordinator, entry, entity_name, entity_name_with_code, mode, 3, station_code if mode == MODE_EXTERNAL else None)
        )
    
    # Add station location sensors for Meteocat stations only.
    if mode == MODE_EXTERNAL:
        entities.extend([
            MeteocatAltitudeSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
            MeteocatLatitudeSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
            MeteocatLongitudeSensor(coordinator, entry, entity_name, entity_name_with_code, station_code),
        ])
        
        # Add comarca name sensor (always available for stations)
        entities.append(
            MeteocatStationComarcaNameSensor(coordinator, entry, entity_name, entity_name_with_code, station_code)
        )
        
        # Add municipality name sensor if available
        if entry.data.get("station_municipality_name"):
            entities.append(
                MeteocatStationMunicipalityNameSensor(coordinator, entry, entity_name, entity_name_with_code, station_code)
            )
        
        # Add province name sensor if available
        if entry.data.get("station_provincia_name"):
            entities.append(
                MeteocatStationProvinciaNameSensor(coordinator, entry, entity_name, entity_name_with_code, station_code)
            )
    
    
    async_add_entities(entities)

    added_quota_unique_ids = {
        entity.unique_id for entity in quota_entities
    }

    def _add_new_quota_entities() -> None:
        """Add quota entities for plans that arrived after platform setup."""
        new_entities = [
            entity
            for entity in _create_quota_entities(
                coordinator,
                entry,
                entity_name,
                entity_name_with_code,
                mode,
                station_code if mode == MODE_EXTERNAL else None,
            )
            if entity.unique_id not in added_quota_unique_ids
        ]
        if new_entities:
            added_quota_unique_ids.update(
                entity.unique_id for entity in new_entities
            )
            async_add_entities(new_entities)

    entry.async_on_unload(
        coordinator.async_add_listener(_add_new_quota_entities)
    )
