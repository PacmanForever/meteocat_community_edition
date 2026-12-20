"""Button platform for Meteocat (Community Edition)."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import ATTRIBUTION, CONF_MODE, DOMAIN, MANUFACTURER, MODE_LOCAL, MODE_EXTERNAL
from .coordinator import MeteocatConfigEntry, MeteocatCoordinator
from .hub import station_entries_for_platform

PARALLEL_UPDATES = 1


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MeteocatConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up buttons for each station service."""
    for station_entry, subentry_id in station_entries_for_platform(entry):
        def add_station_entities(
            station_entities: list[ButtonEntity],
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


async def _async_setup_station(
    hass: HomeAssistant,
    entry: MeteocatConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Meteocat button entities."""
    coordinator: MeteocatCoordinator = entry.runtime_data
    
    from .const import CONF_MUNICIPALITY_NAME, CONF_STATION_NAME
    
    mode = entry.data.get(CONF_MODE, MODE_EXTERNAL)

    if mode == MODE_EXTERNAL:
        station_code = entry.data.get("station_code")
        station_name = entry.data.get(CONF_STATION_NAME, f"Station {station_code}")
        entity_name = station_name
        device_name = f"{station_name} {station_code}"
    else:  # MODE_LOCAL
        municipality_code = entry.data.get("municipality_code")
        entity_name = entry.data.get(CONF_MUNICIPALITY_NAME, f"Municipality {municipality_code}")
        device_name = entity_name
    
    buttons = []
    
    if mode == MODE_EXTERNAL:
        # Meteocat station mode: Two buttons (Measurements and Forecast)
        buttons.append(
            MeteocatRefreshMeasurementsButton(coordinator, entry, entity_name, device_name, mode)
        )
        buttons.append(
            MeteocatRefreshForecastButton(coordinator, entry, entity_name, device_name, mode)
        )
    else:
        # Local mode: One button (Forecast)
        buttons.append(
            MeteocatRefreshForecastButton(coordinator, entry, entity_name, device_name, mode)
        )

    buttons.append(
        MeteocatRefreshAlertsButton(
            coordinator, entry, entity_name, device_name, mode
        )
    )
    buttons.append(
        MeteocatRefreshQuotesButton(
            coordinator, entry, entity_name, device_name, mode
        )
    )
    
    async_add_entities(buttons)


class MeteocatRefreshMeasurementsButton(CoordinatorEntity[MeteocatCoordinator], ButtonEntity):
    """Button to manually refresh Meteocat measurements."""

    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
    ) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_translation_key = "refresh_measurements"
        self._attr_unique_id = f"{entry.entry_id}_refresh_measurements"
        self._attr_has_entity_name = True
        self._entity_name = entity_name
        self._device_name = device_name
        self._mode = mode
        self._entry = entry
        self._attr_icon = "mdi:refresh"
        # Generate entity_id based on mode
        base_name = entity_name.lower().replace(" ", "_")
        if mode == MODE_EXTERNAL:
            station_code = entry.data.get("station_code", "").lower()
            code_lower = station_code.replace(" ", "_")
            self.entity_id = f"button.{base_name}_{code_lower}_refresh_measurements"
        else:  # Should not happen for measurements button, but safe fallback
            self.entity_id = f"button.{base_name}_refresh_measurements"
        # Set device info to group with sensors and weather entity
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estació Meteocat",
        }

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:refresh"

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Always available to allow manual refresh even if API is down
        return True

    async def async_press(self) -> None:
        """Handle the button press."""
        if hasattr(self.coordinator, "async_refresh_measurements"):
            await self.coordinator.async_refresh_measurements()
        else:
            await self.coordinator.async_request_refresh()


class MeteocatRefreshForecastButton(CoordinatorEntity[MeteocatCoordinator], ButtonEntity):
    """Button to manually refresh Meteocat forecast."""

    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
    ) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_translation_key = "refresh_forecast"
        self._attr_unique_id = f"{entry.entry_id}_refresh_forecast"
        self._attr_has_entity_name = True
        self._entity_name = entity_name
        self._device_name = device_name
        self._mode = mode
        self._entry = entry
        self._attr_icon = "mdi:refresh"
        
        # Generate entity_id based on mode
        base_name = entity_name.lower().replace(" ", "_")
        if mode == MODE_EXTERNAL:
            station_code = entry.data.get("station_code", "").lower()
            code_lower = station_code.replace(" ", "_")
            self.entity_id = f"button.{base_name}_{code_lower}_refresh_forecast"
        else:  # MODE_LOCAL
            self.entity_id = f"button.{base_name}_refresh_forecast"
        
        # Set device info to group with sensors and weather entity
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estació Meteocat" if mode == MODE_EXTERNAL else "Estació Local",
        }

    @property
    def icon(self) -> str:
        """Return the icon."""
        return "mdi:refresh"

    @property
    def available(self) -> bool:
        """Return True if entity is available."""
        # Always available to allow manual refresh even if API is down
        return True

    async def async_press(self) -> None:
        """Handle the button press."""
        if hasattr(self.coordinator, "async_refresh_forecast"):
            await self.coordinator.async_refresh_forecast()
        else:
            await self.coordinator.async_request_refresh()


class MeteocatRefreshAlertsButton(
    CoordinatorEntity[MeteocatCoordinator], ButtonEntity
):
    """Button to manually refresh Meteocat SMP alerts."""

    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
    ) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_translation_key = "refresh_alerts"
        self._attr_unique_id = f"{entry.entry_id}_refresh_alerts"
        self._attr_has_entity_name = True
        self._attr_icon = "mdi:refresh"

        base_name = entity_name.lower().replace(" ", "_")
        if mode == MODE_EXTERNAL:
            station_code = entry.data.get("station_code", "").lower()
            code_lower = station_code.replace(" ", "_")
            self.entity_id = f"button.{base_name}_{code_lower}_refresh_alerts"
        else:
            self.entity_id = f"button.{base_name}_refresh_alerts"

        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estació Meteocat" if mode == MODE_EXTERNAL else "Estació Local",
        }

    @property
    def available(self) -> bool:
        """Keep the button available so failed alerts can be retried."""
        return True

    async def async_press(self) -> None:
        """Fetch SMP alerts without refreshing forecasts or measurements."""
        await self.coordinator.async_refresh_alerts(force=True)


class MeteocatRefreshQuotesButton(
    CoordinatorEntity[MeteocatCoordinator], ButtonEntity
):
    """Button to manually refresh API quota data."""

    _attr_attribution = ATTRIBUTION

    def __init__(
        self,
        coordinator: MeteocatCoordinator,
        entry: ConfigEntry,
        entity_name: str,
        device_name: str,
        mode: str,
    ) -> None:
        """Initialize the button."""
        super().__init__(coordinator)
        self._attr_translation_key = "refresh_quotes"
        self._attr_unique_id = f"{entry.entry_id}_refresh_quotes"
        self._attr_has_entity_name = True
        self._attr_icon = "mdi:refresh"

        base_name = entity_name.lower().replace(" ", "_")
        if mode == MODE_EXTERNAL:
            station_code = entry.data.get("station_code", "").lower()
            code_lower = station_code.replace(" ", "_")
            self.entity_id = f"button.{base_name}_{code_lower}_refresh_quotes"
        else:
            self.entity_id = f"button.{base_name}_refresh_quotes"

        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": device_name,
            "manufacturer": MANUFACTURER,
            "sw_version": None,
            "model": "Estació Meteocat" if mode == MODE_EXTERNAL else "Estació Local",
        }

    @property
    def available(self) -> bool:
        """Keep the button available so failed quota queries can be retried."""
        return True

    async def async_press(self) -> None:
        """Fetch quota data without refreshing forecasts, measurements, or alerts."""
        await self.coordinator.async_refresh_quotes()
