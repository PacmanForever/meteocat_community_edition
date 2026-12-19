"""Config flow for Meteocat (Community Edition) integration."""
from __future__ import annotations

from collections import OrderedDict
import logging
from types import MappingProxyType
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import config_validation as cv, selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import MeteocatAPI, MeteocatAPIError
from .station_rules_flow import StationRulesFlowMixin
from .hub import (
    STATION_RULES_MARKER,
    station_device_name,
    station_subentry_title,
    station_title_with_rule_marker,
)
from .const import (
    CONF_API_BASE_URL,
    CONF_API_KEY,
    CONF_COMARCA_CODE,
    CONF_COMARCA_NAME,
    CONF_MODE,
    CONF_MUNICIPALITY_CODE,
    CONF_MUNICIPALITY_NAME,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    CONF_UPDATE_TIME_1,
    CONF_UPDATE_TIME_2,
    CONF_UPDATE_TIME_3,
    CONF_ENABLE_FORECAST_DAILY,
    CONF_ENABLE_FORECAST_HOURLY,
    CONF_ENABLE_SMP_ALERTS,
    CONF_SENSOR_TEMPERATURE,
    CONF_SENSOR_HUMIDITY,
    CONF_SENSOR_PRESSURE,
    CONF_SENSOR_RAIN_INTENSITY,
    CONF_SENSOR_WIND_SPEED,
    CONF_SENSOR_WIND_BEARING,
    CONF_SENSOR_WIND_GUST,
    CONF_SENSOR_VISIBILITY,
    CONF_SENSOR_UV_INDEX,
    CONF_SENSOR_OZONE,
    CONF_SENSOR_CLOUD_COVERAGE,
    CONF_SENSOR_DEW_POINT,
    CONF_SENSOR_APPARENT_TEMPERATURE,
    CONF_STATION_RULES,
    CONF_HUB_MODE,
    CONF_MIGRATED_TO_HUB,
    DEFAULT_API_BASE_URL,
    DEFAULT_UPDATE_TIME_1,
    DEFAULT_UPDATE_TIME_2,
    DOMAIN,
    MODE_LOCAL,
    MODE_LOCAL_LABEL,
    MODE_EXTERNAL,
    MODE_EXTERNAL_LABEL,
    METEOCAT_CONDITION_MAP,
)

_LOGGER = logging.getLogger(__name__)
SUBENTRY_TYPE_STATION = "station"
HUB_TITLES = {
    MODE_EXTERNAL: "Estacions Meteocat",
    MODE_LOCAL: "Estacions locals",
}
async def _async_set_flow_unique_id(flow: Any, unique_id: str) -> Any:
    """Set a unique ID for both regular config flows and subentry flows."""
    if isinstance(flow, config_entries.ConfigSubentryFlow):
        flow.context["unique_id"] = unique_id
        entry = flow._get_entry()
        if any(
            subentry.unique_id == unique_id
            for subentry in entry.subentries.values()
        ):
            return flow.async_abort(reason="already_configured")
        return None

    await flow.async_set_unique_id(unique_id)
    flow._abort_if_unique_id_configured()
    return None


from .config_flow_helpers import (
    VALID_WEATHER_CONDITIONS,
    is_valid_time_format,
    process_custom_mapping_form,
    validate_update_times,
)


class MeteocatConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Meteocat (Community Edition)."""

    VERSION = 2

    def __init__(self) -> None:
        """Initialize the config flow."""
        super().__init__()
        self.api_key: str | None = None
        self.mode: str | None = None
        self.enable_smp_alerts = False
        self.comarca_code: str | None = None
        self.comarca_name: str | None = None
        self.station_code: str | None = None
        self.station_name: str | None = None
        self.entry: config_entries.ConfigEntry | None = None
        self.subentry_id: str | None = None
        self._comarques: list[dict[str, Any]] = []
        self.api_base_url: str = DEFAULT_API_BASE_URL

    async def async_step_condition_mapping_type(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step 1: Select mapping type only."""
        import voluptuous as vol
        errors = {}
        if user_input is not None:
            mapping_type = user_input.get("mapping_type")
            if not mapping_type:
                errors["mapping_type"] = "required"
            elif mapping_type not in ["meteocat", "custom"]:
                errors["mapping_type"] = "value_not_allowed"
            elif mapping_type == "meteocat":
                entry_data = dict(getattr(self, "_update_times_input", {}))
                entry_data.update(getattr(self, "_local_sensors_input", {}))
                entry_data["mapping_type"] = "meteocat"
                entry_data[CONF_MODE] = self.mode  # Add the selected mode
                # Add municipality and comarca data for sensors
                if hasattr(self, 'municipality_code') and self.municipality_code:
                    entry_data[CONF_MUNICIPALITY_CODE] = self.municipality_code
                if hasattr(self, 'municipality_name'):
                    entry_data[CONF_MUNICIPALITY_NAME] = self.municipality_name
                if hasattr(self, 'comarca_code') and self.comarca_code:
                    entry_data[CONF_COMARCA_CODE] = self.comarca_code
                if hasattr(self, 'comarca_name'):
                    entry_data[CONF_COMARCA_NAME] = self.comarca_name
                # Add API key and base URL
                entry_data[CONF_API_KEY] = self.api_key
                entry_data[CONF_API_BASE_URL] = self.api_base_url
                if hasattr(self, 'municipality_lat') and self.municipality_lat is not None:
                    entry_data["municipality_lat"] = self.municipality_lat
                if hasattr(self, 'municipality_lon') and self.municipality_lon is not None:
                    entry_data["municipality_lon"] = self.municipality_lon
                if hasattr(self, 'provincia_code') and self.provincia_code:
                    entry_data["provincia_code"] = self.provincia_code
                if hasattr(self, 'provincia_name') and self.provincia_name:
                    entry_data["provincia_name"] = self.provincia_name
                return self.async_create_entry(
                    title=self.municipality_name,
                    data=entry_data,
                    options={CONF_API_BASE_URL: self.api_base_url},
                )
            elif mapping_type == "custom":
                return await self.async_step_condition_mapping_custom()

        from homeassistant.helpers import selector
        
        # Determine current mapping_type value for default
        current_mapping_type = "meteocat"  # Default fallback
        if (hasattr(self, 'config_entry') and self.config_entry and 
            hasattr(self.config_entry, 'data') and self.config_entry.data and
            self.config_entry.entry_id):  # Only for real options flows, not during creation
            # Options flow - get from entry data
            mapping_value = self.config_entry.data.get("mapping_type")
            if isinstance(mapping_value, str) and mapping_value in ["meteocat", "custom"]:
                current_mapping_type = mapping_value
            # If invalid or missing, keep default "meteocat"
        
        schema = vol.Schema({
            vol.Optional(
                "mapping_type",
                default=current_mapping_type,
                description={"suggested_value": "mapping_type_label"}
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[
                        {"value": "meteocat", "label": "Meteocat"},
                        {"value": "custom", "label": "Personalitzat"}
                    ]
                )
            ),
        })
        return self.async_show_form(
            step_id="condition_mapping_type",
            data_schema=schema,
            errors=errors,
            description_placeholders={"description": "mapping_description"},
        )

    async def async_step_condition_mapping_custom(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step 2: Custom mapping config (entity + mapping)."""
        from homeassistant.helpers import selector
        import voluptuous as vol
        errors = {}
        
        if user_input is not None:
            local_entity = user_input.get("local_condition_entity")
            # custom_mapping is not a single field anymore, handled by process_custom_mapping_form

            if not local_entity or local_entity == "":
                errors["local_condition_entity"] = "required"
            
            if not errors:
                # Parse the mapping
                try:
                    parsed_mapping = process_custom_mapping_form(user_input)
                except ValueError as e:
                    if "multiple conditions" in str(e):
                        errors["base"] = "duplicate_codes"
                    else:
                        errors["base"] = "invalid_format"
                else:
                    entry_data = {}
                    if hasattr(self, '_update_times_input') and self._update_times_input:
                        entry_data.update(self._update_times_input)
                    if hasattr(self, '_local_sensors_input') and self._local_sensors_input:
                        entry_data.update(self._local_sensors_input)
                    
                    entry_data["mapping_type"] = "custom"
                    entry_data["custom_condition_mapping"] = parsed_mapping
                    entry_data["local_condition_entity"] = local_entity
                    entry_data[CONF_MODE] = self.mode  # Add the selected mode
                    # Add municipality and comarca data for sensors
                    if hasattr(self, 'municipality_code') and self.municipality_code:
                        entry_data[CONF_MUNICIPALITY_CODE] = self.municipality_code
                    if hasattr(self, 'municipality_name'):
                        entry_data[CONF_MUNICIPALITY_NAME] = self.municipality_name
                    if hasattr(self, 'comarca_code') and self.comarca_code:
                        entry_data[CONF_COMARCA_CODE] = self.comarca_code
                    if hasattr(self, 'comarca_name'):
                        entry_data[CONF_COMARCA_NAME] = self.comarca_name
                    # Add API key and base URL
                    entry_data[CONF_API_KEY] = self.api_key
                    entry_data[CONF_API_BASE_URL] = self.api_base_url
                    if hasattr(self, 'municipality_lat') and self.municipality_lat is not None:
                        entry_data["municipality_lat"] = self.municipality_lat
                    if hasattr(self, 'municipality_lon') and self.municipality_lon is not None:
                        entry_data["municipality_lon"] = self.municipality_lon
                    if hasattr(self, 'provincia_code') and self.provincia_code:
                        entry_data["provincia_code"] = self.provincia_code
                    if hasattr(self, 'provincia_name') and self.provincia_name:
                        entry_data["provincia_name"] = self.provincia_name
                    return self.async_create_entry(
                        title=self.municipality_name,
                        data=entry_data,
                        options={CONF_API_BASE_URL: self.api_base_url},
                    )

        schema_dict = {
            vol.Required(
                "local_condition_entity"
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", multiple=False)
            )
        }
        
        for condition in VALID_WEATHER_CONDITIONS:
            schema_dict[vol.Optional(condition)] = selector.TextSelector()

        schema = vol.Schema(schema_dict)
        return self.async_show_form(
            step_id="condition_mapping_custom",
            data_schema=schema,
            errors=errors,
            description_placeholders={},
        )


    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> FlowResult:
        """Handle re-authentication when API key is invalid or expired."""
        self.entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        self.subentry_id = self.context.get("subentry_id")
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle re-authentication confirmation."""
        errors: dict[str, str] = {}
        
        if user_input is not None:
            new_api_key = user_input[CONF_API_KEY].strip()
            
            # Validate new API key
            try:
                session = async_get_clientsession(self.hass)
                # Use existing base URL or default
                api_base_url = DEFAULT_API_BASE_URL
                subentry = (
                    self.entry.subentries.get(self.subentry_id)
                    if self.entry and self.subentry_id
                    else None
                )
                if subentry:
                    api_base_url = subentry.data.get(
                        CONF_API_BASE_URL, DEFAULT_API_BASE_URL
                    )
                elif self.entry:
                    entry_options = getattr(self.entry, "options", None) or {}
                    api_base_url = entry_options.get(
                        CONF_API_BASE_URL,
                        self.entry.data.get(CONF_API_BASE_URL, DEFAULT_API_BASE_URL),
                    )
                
                api = MeteocatAPI(new_api_key, session, api_base_url)
                
                # Test the new API key
                await api.get_comarques()
                
                if self.entry and subentry:
                    self.hass.config_entries.async_update_subentry(
                        self.entry,
                        subentry,
                        data={**subentry.data, CONF_API_KEY: new_api_key},
                    )
                elif self.entry:
                    self.hass.config_entries.async_update_entry(
                        entry=self.entry,
                        data={**self.entry.data, CONF_API_KEY: new_api_key}
                    )
                    await self.hass.config_entries.async_reload(self.entry.entry_id)
                
                return self.async_abort(reason="reauth_successful")
                
            except MeteocatAPIError:
                errors["base"] = "invalid_auth"
            except Exception:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected exception during reauth")
                errors["base"] = "unknown"
        
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({
                vol.Required(CONF_API_KEY): str,
            }),
            description_placeholders={
                "error_info": "Your API key has expired or is invalid. Please enter a new valid API key."
            },
            errors=errors,
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Create a hub that groups station services of one type."""
        if user_input is not None:
            mode = user_input[CONF_MODE]
            if any(
                entry.data.get(CONF_HUB_MODE) == mode
                for entry in self.hass.config_entries.async_entries(DOMAIN)
            ):
                return self.async_abort(reason="already_configured")

            await self.async_set_unique_id(f"hub_{mode}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=HUB_TITLES[mode],
                data={CONF_HUB_MODE: mode, CONF_MODE: mode},
            )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MODE, default=MODE_EXTERNAL): vol.In(
                        {
                            MODE_EXTERNAL: HUB_TITLES[MODE_EXTERNAL],
                            MODE_LOCAL: HUB_TITLES[MODE_LOCAL],
                        }
                    )
                }
            ),
        )

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: config_entries.ConfigEntry
    ) -> dict[str, type[config_entries.ConfigSubentryFlow]]:
        """Allow station services to be created inside their matching hub."""
        if config_entry.data.get(CONF_HUB_MODE) not in (MODE_EXTERNAL, MODE_LOCAL):
            return {}
        return {SUBENTRY_TYPE_STATION: MeteocatStationSubentryFlow}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the legacy station options flow."""
        return MeteocatOptionsFlow(config_entry)

    @classmethod
    @callback
    def async_supports_options_flow(
        cls, config_entry: config_entries.ConfigEntry
    ) -> bool:
        """Keep shared options off hubs; configure stations via their subentries."""
        return CONF_HUB_MODE not in config_entry.data

    async def async_step_mode(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the mode selection step - XEMA station or municipal forecasts."""
        if user_input is not None:
            self.mode = user_input[CONF_MODE]
            return await self.async_step_comarca()

        external_label = MODE_EXTERNAL_LABEL
        local_label = MODE_LOCAL_LABEL

        return self.async_show_form(
            step_id="mode",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MODE, default=MODE_EXTERNAL): vol.In({
                        MODE_EXTERNAL: external_label,
                        MODE_LOCAL: local_label,
                    }),
                }
            ),
        )

    async def async_step_comarca(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the comarca selection step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.comarca_code = user_input[CONF_COMARCA_CODE]
            
            # Find comarca name
            for comarca in self._comarques:
                if comarca.get("codi") == self.comarca_code:
                    self.comarca_name = comarca.get("nom")
                    break
            
            # Decide next step based on mode
            try:
                session = async_get_clientsession(self.hass)
                api = MeteocatAPI(self.api_key, session, self.api_base_url)
                
                if self.mode == MODE_EXTERNAL:
                    # Fetch stations for selected comarca
                    _LOGGER.debug("Fetching stations for comarca: %s", self.comarca_code)
                    self._stations = await api.get_stations_by_comarca(self.comarca_code)
                    
                    if not self._stations:
                        _LOGGER.warning("No stations found for comarca: %s", self.comarca_code)
                        errors["base"] = "no_stations"
                    else:
                        _LOGGER.debug("Found %d stations for comarca: %s", len(self._stations), self.comarca_code)
                        return await self.async_step_station()
                else:
                    # Fetch municipalities for selected comarca
                    _LOGGER.debug("Fetching municipalities for comarca: %s", self.comarca_code)
                    all_municipalities = await api.get_municipalities()
                    self._municipalities = [
                        muni for muni in all_municipalities
                        if muni.get("comarca", {}).get("codi") == self.comarca_code
                    ]
                    
                    if not self._municipalities:
                        _LOGGER.warning("No municipalities found for comarca: %s", self.comarca_code)
                        errors["base"] = "no_municipalities"
                    else:
                        _LOGGER.debug("Found %d municipalities for comarca: %s", len(self._municipalities), self.comarca_code)
                        return await self.async_step_municipality()
                    
            except MeteocatAPIError as err:
                _LOGGER.error("API error while fetching data for comarca %s: %s", self.comarca_code, err)
                errors["base"] = "cannot_connect"
            except Exception as err:  # pylint: disable=broad-except
                _LOGGER.exception("Unexpected error while fetching data for comarca %s: %s", self.comarca_code, err)
                errors["base"] = "unknown"
                _LOGGER.exception("Unexpected exception")
                errors["base"] = "unknown"

        # Create comarca options
        comarca_options = OrderedDict(
            (comarca.get("codi"), comarca.get("nom"))
            for comarca in sorted(self._comarques, key=lambda x: x.get("nom", "").lower())
        )

        return self.async_show_form(
            step_id="comarca",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_COMARCA_CODE): vol.In(comarca_options),
                }
            ),
            errors=errors,
        )

    async def async_step_station(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the station selection step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.station_code = user_input[CONF_STATION_CODE]
            
            # Find station name and extract all relevant data
            _LOGGER.debug("Looking for station with code: %s", self.station_code)
            _LOGGER.debug("Available stations: %s", [s.get("codi") for s in self._stations])
            for station in self._stations:
                if station.get("codi") == self.station_code:
                    self.station_name = station.get("nom")
                    _LOGGER.debug("Found station name: %s", self.station_name)
                    # Save complete station data for coordinate sensors
                    # This prevents API calls when quota is exhausted
                    self.station_data = station
                    # Extract municipality if available
                    # Saved to entry.data to avoid API calls during runtime
                    municipi = station.get("municipi", {})
                    if isinstance(municipi, dict):
                        self.station_municipality_code = municipi.get("codi")
                        self.station_municipality_name = municipi.get("nom")
                    # Extract province if available (might be in comarca or municipi)
                    # Saved to entry.data to avoid API calls during runtime
                    provincia = station.get("provincia", {})
                    if isinstance(provincia, dict):
                        self.station_provincia_code = provincia.get("codi")
                        self.station_provincia_name = provincia.get("nom")
                    break
            
            if not self.station_name:
                _LOGGER.warning("Station name not found for code %s, using default", self.station_code)
                self.station_name = f"Station {self.station_code}"
            
            # Check if station already configured
            if abort_result := await _async_set_flow_unique_id(
                self, self.station_code
            ):
                return abort_result

            # Set title placeholders for area assignment screen
            try:
                self.context.update({"title_placeholders": {"name": f"{self.station_name} {self.station_code}"}})
            except TypeError:
                # Context is immutable in some cases (like tests), skip setting placeholders
                pass

            # Go to update times configuration
            return await self.async_step_update_times()

        # Create station options
        configured_entries = self.hass.config_entries.async_entries(DOMAIN)
        station_codes_with_rules: set[str] = set()
        for entry in configured_entries:
            if entry.data.get(CONF_STATION_CODE) is not None and (
                entry.options or {}
            ).get(CONF_STATION_RULES):
                station_codes_with_rules.add(str(entry.data[CONF_STATION_CODE]))
            for subentry in entry.subentries.values():
                station_code = subentry.data.get(CONF_STATION_CODE)
                if station_code is not None and subentry.data.get(
                    CONF_STATION_RULES
                ):
                    station_codes_with_rules.add(str(station_code))
        station_options = OrderedDict(
            (
                station.get("codi"),
                f"{station.get('nom')}{STATION_RULES_MARKER}"
                if str(station.get("codi")) in station_codes_with_rules
                else station.get("nom"),
            )
            for station in sorted(self._stations, key=lambda x: x.get("nom", "").lower())
        )

        return self.async_show_form(
            step_id="station",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_STATION_CODE): vol.In(station_options),
                }
            ),
            errors=errors,
        )

    async def async_step_municipality(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the municipality selection step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            self.municipality_code = user_input[CONF_MUNICIPALITY_CODE]
            _LOGGER.debug("Selected municipality code: %s", self.municipality_code)
            
            # Find municipality and extract all relevant data
            for municipality in self._municipalities:
                if municipality.get("codi") == self.municipality_code:
                    self.municipality_name = municipality.get("nom")
                    _LOGGER.debug("Found municipality name: %s", self.municipality_name)
                    # Extract coordinates if available
                    # Saved to entry.data to avoid API calls during runtime
                    coordenades = municipality.get("coordenades", {})
                    self.municipality_lat = coordenades.get("latitud")
                    self.municipality_lon = coordenades.get("longitud")
                    # Extract province if available
                    # Saved to entry.data to avoid API calls during runtime
                    provincia = municipality.get("provincia", {})
                    self.provincia_code = provincia.get("codi")
                    self.provincia_name = provincia.get("nom")
                    
                    # Fallback: if province not found in municipality, try to get it from comarca
                    if not self.provincia_name and self._comarques:
                        _LOGGER.debug("Province not found in municipality, checking comarca %s", self.comarca_code)
                        for comarca in self._comarques:
                            if comarca.get("codi") == self.comarca_code:
                                provincia = comarca.get("provincia", {})
                                if provincia:
                                    self.provincia_code = provincia.get("codi")
                                    self.provincia_name = provincia.get("nom")
                                    _LOGGER.debug("Found province in comarca: %s", self.provincia_name)
                                break
                    break
            
            # Check if municipality already configured
            unique_id = f"municipal_{self.municipality_code}"
            _LOGGER.debug("Setting unique_id: %s", unique_id)
            if abort_result := await _async_set_flow_unique_id(self, unique_id):
                return abort_result
            _LOGGER.debug("Checking if unique_id is already configured")

            # Go to update times configuration (don't update context here to avoid flow issues)
            return await self.async_step_update_times()

        # Create municipality options
        municipality_options = OrderedDict(
            (muni.get("codi"), muni.get("nom"))
            for muni in sorted(self._municipalities, key=lambda x: x.get("nom", "").lower())
        )

        return self.async_show_form(
            step_id="municipality",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MUNICIPALITY_CODE): vol.In(municipality_options),
                }
            ),
            errors=errors,
        )

    async def async_step_update_times(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the update times configuration step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            time1 = user_input.get(CONF_UPDATE_TIME_1, "").strip()
            time2 = user_input.get(CONF_UPDATE_TIME_2, "").strip()
            time3 = user_input.get(CONF_UPDATE_TIME_3, "").strip()
            enable_daily = user_input.get(CONF_ENABLE_FORECAST_DAILY, True)
            enable_hourly = user_input.get(CONF_ENABLE_FORECAST_HOURLY, False)
            enable_smp_alerts = user_input.get(CONF_ENABLE_SMP_ALERTS, False)
            
            # Ensure forecast values are booleans (defensive programming)
            # This prevents validation errors when user input contains invalid types
            if enable_daily is None:
                enable_daily = True
            elif not isinstance(enable_daily, bool):
                enable_daily = bool(enable_daily)
            if enable_hourly is None:
                enable_hourly = False
            elif not isinstance(enable_hourly, bool):
                enable_hourly = bool(enable_hourly)
            if not isinstance(enable_smp_alerts, bool):
                enable_smp_alerts = bool(enable_smp_alerts)
            
            # Validate times
            time_errors = validate_update_times(time1, time2, time3)
            errors.update(time_errors)
            
            # Validate forecast selection
            if enable_daily is False and enable_hourly is False:
                errors["base"] = "must_select_one_forecast"
            
            if not errors:
                self.update_time_1 = time1
                self.update_time_2 = time2
                self.update_time_3 = time3
                self.enable_forecast_daily = enable_daily
                self.enable_forecast_hourly = enable_hourly
                self.enable_smp_alerts = enable_smp_alerts
                self._update_times_input = {
                    CONF_UPDATE_TIME_1: time1,
                    CONF_UPDATE_TIME_2: time2,
                    CONF_UPDATE_TIME_3: time3,
                    CONF_ENABLE_FORECAST_DAILY: enable_daily,
                    CONF_ENABLE_FORECAST_HOURLY: enable_hourly,
                    CONF_ENABLE_SMP_ALERTS: enable_smp_alerts,
                }
                
                # Create the config entry based on mode
                # All metadata saved here to avoid runtime API calls
                if self.mode == MODE_EXTERNAL:
                    _LOGGER.info("Creating entry with title: %s %s", self.station_name, self.station_code)
                    entry_data = {
                        CONF_MODE: MODE_EXTERNAL,  # Add mode for external station
                        CONF_API_KEY: self.api_key,
                        CONF_MODE: MODE_EXTERNAL,
                        CONF_STATION_CODE: self.station_code,
                        CONF_STATION_NAME: self.station_name,
                        CONF_COMARCA_CODE: self.comarca_code,
                        CONF_COMARCA_NAME: self.comarca_name,
                        CONF_UPDATE_TIME_1: self.update_time_1,
                        CONF_UPDATE_TIME_2: self.update_time_2,
                        CONF_UPDATE_TIME_3: self.update_time_3,
                        CONF_ENABLE_FORECAST_DAILY: self.enable_forecast_daily,
                        CONF_ENABLE_FORECAST_HOURLY: self.enable_forecast_hourly,
                        CONF_ENABLE_SMP_ALERTS: self.enable_smp_alerts,
                    }
                    # Save station data for coordinate sensors (prevents API calls when quota exhausted)
                    if hasattr(self, 'station_data') and self.station_data:
                        entry_data["_station_data"] = self.station_data
                    # Add municipality if available
                    if hasattr(self, 'station_municipality_code') and self.station_municipality_code:
                        entry_data["station_municipality_code"] = self.station_municipality_code
                    if hasattr(self, 'station_municipality_name') and self.station_municipality_name:
                        entry_data["station_municipality_name"] = self.station_municipality_name
                    # Add province if available
                    if hasattr(self, 'station_provincia_code') and self.station_provincia_code:
                        entry_data["station_provincia_code"] = self.station_provincia_code
                    if hasattr(self, 'station_provincia_name') and self.station_provincia_name:
                        entry_data["station_provincia_name"] = self.station_provincia_name
                    
                    return self.async_create_entry(
                        title=f"{self.station_name} {self.station_code}",
                        data=entry_data,
                        options={
                            CONF_API_BASE_URL: self.api_base_url,
                        },
                    )
                else:  # MODE_LOCAL
                    return await self.async_step_local_sensors()

        return self.async_show_form(
            step_id="update_times",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_UPDATE_TIME_1, default=DEFAULT_UPDATE_TIME_1): str,
                    vol.Optional(CONF_UPDATE_TIME_2, default=DEFAULT_UPDATE_TIME_2): str,
                    vol.Optional(CONF_UPDATE_TIME_3): str,
                    vol.Required(CONF_ENABLE_FORECAST_DAILY, default=True): bool,
                    vol.Required(CONF_ENABLE_FORECAST_HOURLY, default=False): bool,
                    vol.Required(CONF_ENABLE_SMP_ALERTS, default=False): bool,
                }
            ),
            errors=errors,
        )

    async def async_step_local_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Pantalla de selecció de sensors locals. Després, mapping."""
        from homeassistant.helpers import selector
        import voluptuous as vol
        
        errors = {}
        
        if user_input is not None:
            # Validate required fields
            temp_sensor = user_input.get(CONF_SENSOR_TEMPERATURE)
            hum_sensor = user_input.get(CONF_SENSOR_HUMIDITY)
            
            if not temp_sensor or temp_sensor == "":
                errors[CONF_SENSOR_TEMPERATURE] = "required"
            if not hum_sensor or hum_sensor == "":
                errors[CONF_SENSOR_HUMIDITY] = "required"
                
            if not errors:
                # Desa els sensors locals seleccionats per passar-los a la pantalla de mapping
                self._local_sensors_input = user_input
                return await self.async_step_condition_mapping_type()

        return self.async_show_form(
            step_id="local_sensors",
            data_schema=vol.Schema({
                vol.Required(CONF_SENSOR_TEMPERATURE): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
                ),
                vol.Required(CONF_SENSOR_HUMIDITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="humidity")
                ),
                vol.Optional(CONF_SENSOR_PRESSURE): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class=["pressure", "atmospheric_pressure"])
                ),
                vol.Optional(CONF_SENSOR_RAIN_INTENSITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_SENSOR_WIND_SPEED): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="wind_speed")
                ),
                vol.Optional(CONF_SENSOR_WIND_BEARING): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_SENSOR_WIND_GUST): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="wind_speed")
                ),
                vol.Optional(CONF_SENSOR_VISIBILITY): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_SENSOR_UV_INDEX): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_SENSOR_OZONE): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_SENSOR_CLOUD_COVERAGE): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor")
                ),
                vol.Optional(CONF_SENSOR_DEW_POINT): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
                ),
                vol.Optional(CONF_SENSOR_APPARENT_TEMPERATURE): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="temperature")
                ),
            }),
            errors=errors,
        )

class MeteocatStationSubentryFlow(config_entries.ConfigSubentryFlow):
    """Create and reconfigure one Meteocat station service."""

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        """Edit settings for the selected station service."""
        from .hub import MeteocatHubRuntime, MeteocatStationConfigEntry

        parent = self._get_entry()
        subentry = self._get_reconfigure_subentry()
        options_flow = MeteocatOptionsFlow(parent)
        options_flow.hass = self.hass
        options_flow.context = self.context
        options_flow.handler = self.handler
        options_flow.flow_id = self.flow_id
        options_flow._subentry_flow = self
        options_flow._subentry = subentry
        options_flow._station_config_entry = MeteocatStationConfigEntry(
            parent, subentry
        )
        if isinstance(parent.runtime_data, MeteocatHubRuntime):
            station_runtime = parent.runtime_data.stations.get(subentry.subentry_id)
            if station_runtime:
                options_flow._station_config_entry.runtime_data = (
                    station_runtime.coordinator
                )
        options_flow.updated_data = dict(subentry.data)
        options_flow.updated_options = dict(subentry.data)
        self._options_flow = options_flow
        return await self._async_options_step("async_step_init", user_input)

    async def _async_options_step(
        self, method: str, user_input: dict[str, Any] | None
    ) -> config_entries.SubentryFlowResult:
        result = await getattr(self._options_flow, method)(user_input)
        result["handler"] = self.handler
        return result

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        return await self._async_options_step("async_step_init", user_input)

    async def async_step_station_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        return await self._async_options_step(
            "async_step_station_settings", user_input
        )

    async def async_step_station_rules(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        return await self._async_options_step("async_step_station_rules", user_input)

    async def async_step_station_rule(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        return await self._async_options_step("async_step_station_rule", user_input)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        """Collect the station's independent API credentials."""
        self.mode = self._get_entry().data[CONF_HUB_MODE]
        errors: dict[str, str] = {}
        if user_input is not None:
            self.api_key = user_input[CONF_API_KEY].strip()
            self.api_base_url = (
                user_input.get(CONF_API_BASE_URL, "").strip()
                or DEFAULT_API_BASE_URL
            )
            try:
                api = MeteocatAPI(
                    self.api_key,
                    async_get_clientsession(self.hass),
                    self.api_base_url,
                )
                self._comarques = await api.get_comarques()
                if not self._comarques:
                    errors["base"] = "no_comarques"
                else:
                    return await self.async_step_comarca()
            except MeteocatAPIError:
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error validating station credentials")
                errors["base"] = "unknown"

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_API_KEY): str,
                    vol.Optional(
                        CONF_API_BASE_URL, default=DEFAULT_API_BASE_URL
                    ): str,
                }
            ),
            errors=errors,
        )

    def async_create_entry(
        self,
        *,
        title: str | None = None,
        data: dict[str, Any],
        options: dict[str, Any] | None = None,
    ) -> config_entries.SubentryFlowResult:
        """Save a station and its service-specific settings together."""
        service_data = {**data, **(options or {})}
        if title:
            title = station_subentry_title(title, service_data)
        return super().async_create_entry(
            title=title,
            data=service_data,
            unique_id=getattr(self, "unique_id", None),
        )

    async def async_step_comarca(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        return await MeteocatConfigFlow.async_step_comarca(self, user_input)

    async def async_step_station(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        return await MeteocatConfigFlow.async_step_station(self, user_input)

    async def async_step_municipality(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        return await MeteocatConfigFlow.async_step_municipality(self, user_input)

    async def async_step_update_times(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        return await MeteocatConfigFlow.async_step_update_times(self, user_input)

    async def async_step_local_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        if hasattr(self, "_options_flow"):
            return await self._async_options_step(
                "async_step_local_sensors", user_input
            )
        return await MeteocatConfigFlow.async_step_local_sensors(self, user_input)

    async def async_step_condition_mapping_type(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        if hasattr(self, "_options_flow"):
            return await self._async_options_step(
                "async_step_condition_mapping_type", user_input
            )
        return await MeteocatConfigFlow.async_step_condition_mapping_type(
            self, user_input
        )

    async def async_step_condition_mapping_custom(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.SubentryFlowResult:
        if hasattr(self, "_options_flow"):
            return await self._async_options_step(
                "async_step_condition_mapping_custom", user_input
            )
        return await MeteocatConfigFlow.async_step_condition_mapping_custom(
            self, user_input
        )


class MeteocatOptionsFlow(StationRulesFlowMixin, config_entries.OptionsFlow):
    """Handle options flow for Meteocat (Community Edition)."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry
        self.updated_data = dict(config_entry.data)
        self.updated_options = dict(config_entry.options)
        super().__init__()

    @property
    def config_entry(self):
        """Return the config entry."""
        return self._config_entry

    async def _save_changes(self) -> config_entries.SubentryFlowResult | None:
        """Save the accumulated changes to the config entry."""
        if subentry_flow := getattr(self, "_subentry_flow", None):
            subentry = self._subentry
            service_data = {**self.updated_data, **self.updated_options}
            return await subentry_flow.async_update_and_abort(
                self.config_entry,
                subentry,
                title=station_subentry_title(
                    station_device_name(
                        self.hass, subentry.subentry_id, subentry.title
                    ),
                    service_data,
                ),
                data=service_data,
            )
        self.hass.config_entries.async_update_entry(
            entry=self.config_entry,
            data=self.updated_data,
            options=self.updated_options,
            title=station_title_with_rule_marker(
                self.config_entry.title,
                {**self.updated_data, **self.updated_options},
            ),
        )
        return None

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose which station settings to manage."""
        errors: dict[str, str] = {}
        api_key = self.updated_data.get(CONF_API_KEY) or self.updated_options.get(
            CONF_API_KEY
        )
        if not api_key:
            errors["base"] = "invalid_auth"
        else:
            self.api_key = api_key

        if user_input is not None and not errors:
            task = user_input.get("task")
            if task == "station_settings":
                return await self.async_step_station_settings()
            if task == "station_automations":
                return await self.async_step_station_rules()
            errors["base"] = "invalid_options_task"

        language = self._station_rule_language()
        task_labels = {
            "ca": {
                "station_settings": "Configurar l’estació",
                "station_automations": "Gestionar automatitzacions",
            },
            "en": {
                "station_settings": "Configure station",
                "station_automations": "Manage automations",
            },
            "es": {
                "station_settings": "Configurar la estación",
                "station_automations": "Gestionar automatizaciones",
            },
        }.get(language, {
            "station_settings": "Configure station",
            "station_automations": "Manage automations",
        })

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required("task"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            mode=selector.SelectSelectorMode.LIST,
                            options=[
                                {"value": task, "label": label}
                                for task, label in task_labels.items()
                            ],
                        )
                    )
                }
            ),
            errors=errors,
        )

    async def async_step_station_settings(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Edit schedules, local sensors, and weather condition mapping."""
        errors: dict[str, str] = {}
        
        # Fix invalid mapping_type in entry data before any processing
        current_mapping_type = self.updated_data.get("mapping_type")
        if current_mapping_type is not None and (not isinstance(current_mapping_type, str) or current_mapping_type not in ["meteocat", "custom"]):
            _LOGGER.warning("Invalid mapping_type '%s' (type: %s) found in entry data during init, resetting to 'meteocat'", 
                          current_mapping_type, type(current_mapping_type))
            self.updated_data["mapping_type"] = "meteocat"
        
        # Fix invalid forecast boolean values in entry data before any processing
        current_enable_daily = self.updated_data.get(CONF_ENABLE_FORECAST_DAILY)
        current_enable_hourly = self.updated_data.get(CONF_ENABLE_FORECAST_HOURLY)
        
        if current_enable_daily is not None and not isinstance(current_enable_daily, bool):
            _LOGGER.warning("Invalid enable_forecast_daily '%s' (type: %s) found in entry data during init, resetting to True", 
                          current_enable_daily, type(current_enable_daily))
            self.updated_data[CONF_ENABLE_FORECAST_DAILY] = True
            
        if current_enable_hourly is not None and not isinstance(current_enable_hourly, bool):
            _LOGGER.warning("Invalid enable_forecast_hourly '%s' (type: %s) found in entry data during init, resetting to False", 
                          current_enable_hourly, type(current_enable_hourly))
            self.updated_data[CONF_ENABLE_FORECAST_HOURLY] = False
        
        # CRITICAL: Validate API key exists before allowing any options editing
        api_key = self.updated_data.get(CONF_API_KEY) or self.updated_options.get(CONF_API_KEY)
        
        # Migrate API key from options to data if necessary (for backward compatibility)
        if not self.updated_data.get(CONF_API_KEY) and self.updated_options.get(CONF_API_KEY):
            _LOGGER.info("Migrating API key from options to data for entry '%s'", self.config_entry.title)
            self.updated_data[CONF_API_KEY] = self.updated_options[CONF_API_KEY]
            api_key = self.updated_options[CONF_API_KEY]
        
        if not api_key:
            _LOGGER.error("Entry '%s' is missing API key during options editing. Data keys: %s, Options keys: %s", 
                         self.config_entry.title, list(self.updated_data.keys()), list(self.updated_options.keys()))
            errors["base"] = "invalid_auth"
        
        # Ensure API key is available for the flow
        self.api_key = self.updated_data.get(CONF_API_KEY) or self.updated_options.get(CONF_API_KEY)
        
        if user_input is not None:
            # Validate update times if they're being changed
            time1 = user_input.get(CONF_UPDATE_TIME_1, "").strip()
            time2 = user_input.get(CONF_UPDATE_TIME_2, "").strip()
            time3 = user_input.get(CONF_UPDATE_TIME_3, "").strip()
            enable_daily = user_input.get(CONF_ENABLE_FORECAST_DAILY, True)
            enable_hourly = user_input.get(CONF_ENABLE_FORECAST_HOURLY, False)
            enable_smp_alerts = user_input.get(
                CONF_ENABLE_SMP_ALERTS,
                self.updated_options.get(
                    CONF_ENABLE_SMP_ALERTS,
                    self.updated_data.get(CONF_ENABLE_SMP_ALERTS, False),
                ),
            )
            
            # Ensure forecast values are booleans (defensive programming)
            if enable_daily is None:
                enable_daily = True
            elif not isinstance(enable_daily, bool):
                enable_daily = bool(enable_daily)
            if enable_hourly is None:
                enable_hourly = False
            elif not isinstance(enable_hourly, bool):
                enable_hourly = bool(enable_hourly)
            if not isinstance(enable_smp_alerts, bool):
                enable_smp_alerts = bool(enable_smp_alerts)
            
            time_errors = validate_update_times(time1, time2, time3)
            errors.update(time_errors)
            
            # Validate forecast selection
            mode = self.updated_data.get(CONF_MODE)
            if enable_daily is False and enable_hourly is False:
                errors["base"] = "must_select_one_forecast"
            
            if not errors:
                # Ensure API key is preserved in data
                api_key = self.updated_data.get(CONF_API_KEY) or self.updated_options.get(CONF_API_KEY)
                
                if not api_key:
                    errors["base"] = "invalid_auth"
                else:
                    # Update local state
                    self.updated_data[CONF_API_KEY] = api_key
                    self.updated_options[CONF_API_KEY] = api_key
                    self.updated_options[CONF_UPDATE_TIME_1] = time1
                    self.updated_options[CONF_UPDATE_TIME_2] = time2
                    self.updated_options[CONF_UPDATE_TIME_3] = time3
                    self.updated_options[CONF_ENABLE_FORECAST_DAILY] = enable_daily
                    self.updated_options[CONF_ENABLE_FORECAST_HOURLY] = enable_hourly
                    self.updated_options[CONF_ENABLE_SMP_ALERTS] = enable_smp_alerts
                    
                    if mode == MODE_LOCAL:
                        return await self.async_step_local_sensors()
                    else:
                        _LOGGER.debug("Finishing options flow for external mode, entry data keys: %s", 
                                    list(self.updated_data.keys()))
                        return await self._finish_station_settings()

        # Prepare description placeholders
        description_placeholders = {}
        mode = self.updated_data.get(CONF_MODE)
        description_placeholders["measurements_info"] = ""

        # Validate and fix forecast boolean values before building schema
        current_enable_daily = self.updated_data.get(CONF_ENABLE_FORECAST_DAILY)
        current_enable_hourly = self.updated_data.get(CONF_ENABLE_FORECAST_HOURLY)
        if not isinstance(current_enable_daily, bool):
            current_enable_daily = True  # Default
        if not isinstance(current_enable_hourly, bool):
            current_enable_hourly = False  # Default
        current_enable_smp_alerts = self.updated_options.get(
            CONF_ENABLE_SMP_ALERTS,
            self.updated_data.get(CONF_ENABLE_SMP_ALERTS, False),
        )
        if not isinstance(current_enable_smp_alerts, bool):
            current_enable_smp_alerts = False

        # Build schema
        schema_dict = {
            vol.Required(
                CONF_UPDATE_TIME_1,
                default=self.updated_options.get(
                    CONF_UPDATE_TIME_1, self.updated_data.get(
                        CONF_UPDATE_TIME_1, DEFAULT_UPDATE_TIME_1
                    )
                ),
            ): str,
            vol.Optional(
                CONF_UPDATE_TIME_2,
                default=self.updated_options.get(
                    CONF_UPDATE_TIME_2, self.updated_data.get(
                        CONF_UPDATE_TIME_2, DEFAULT_UPDATE_TIME_2
                    )
                ),
            ): str,
            vol.Optional(
                CONF_UPDATE_TIME_3,
                default=self.updated_options.get(
                    CONF_UPDATE_TIME_3, self.updated_data.get(
                        CONF_UPDATE_TIME_3
                    )
                ) or vol.UNDEFINED,
            ): str,
            vol.Required(
                CONF_ENABLE_FORECAST_DAILY,
                default=self.updated_options.get(
                    CONF_ENABLE_FORECAST_DAILY, current_enable_daily
                ),
            ): bool,
            vol.Required(
                CONF_ENABLE_FORECAST_HOURLY,
                default=self.updated_options.get(
                    CONF_ENABLE_FORECAST_HOURLY, current_enable_hourly
                ),
            ): bool,
            vol.Required(
                CONF_ENABLE_SMP_ALERTS,
                default=current_enable_smp_alerts,
            ): bool,
        }

        # Add mapping type selector for local mode
        if mode == MODE_LOCAL:
            pass  # Mapping type moved to separate step

        # Prepare title placeholders
        title_placeholders = {}
        if mode == MODE_LOCAL:
            title_placeholders["name"] = "estació local"
        else:
            station_name = self.updated_data.get(CONF_STATION_NAME, "")
            station_code = self.updated_data.get(CONF_STATION_CODE, "")
            if station_name and station_code:
                title_placeholders["name"] = f"{station_name} {station_code}"
            else:
                title_placeholders["name"] = station_name or station_code or ""

        # Set title placeholders
        try:
            self.context["title_placeholders"] = title_placeholders
        except (TypeError, AttributeError):
            pass

        return self.async_show_form(
            step_id="station_settings",
            data_schema=vol.Schema(schema_dict),
            description_placeholders=description_placeholders,
            errors=errors,
        )

    async def _finish_station_settings(self) -> FlowResult:
        """Save station settings and close the options flow."""
        if result := await self._save_changes():
            return result
        return self.async_create_entry(title="", data=None)

    async def async_step_local_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the sensors options."""
        from homeassistant.helpers import selector
        import voluptuous as vol
        
        errors = {}
        
        # Get current values
        data = self.updated_data
        
        if user_input is not None:
            # Validate required fields
            temp_sensor = user_input.get(CONF_SENSOR_TEMPERATURE)
            hum_sensor = user_input.get(CONF_SENSOR_HUMIDITY)
            
            if not temp_sensor or temp_sensor == "":
                errors[CONF_SENSOR_TEMPERATURE] = "required"
            if not hum_sensor or hum_sensor == "":
                errors[CONF_SENSOR_HUMIDITY] = "required"
                
            if not errors:
                # Helper to ensure we store strings, not lists
                def get_entity_id(key):
                    val = user_input.get(key)
                    if isinstance(val, list):
                        return val[0] if val else None
                    return val

                # Update local state with sensors
                self.updated_data[CONF_SENSOR_TEMPERATURE] = get_entity_id(CONF_SENSOR_TEMPERATURE)
                self.updated_data[CONF_SENSOR_HUMIDITY] = get_entity_id(CONF_SENSOR_HUMIDITY)
                self.updated_data[CONF_SENSOR_PRESSURE] = get_entity_id(CONF_SENSOR_PRESSURE)
                self.updated_data[CONF_SENSOR_RAIN_INTENSITY] = get_entity_id(CONF_SENSOR_RAIN_INTENSITY)
                self.updated_data[CONF_SENSOR_WIND_SPEED] = get_entity_id(CONF_SENSOR_WIND_SPEED)
                self.updated_data[CONF_SENSOR_WIND_BEARING] = get_entity_id(CONF_SENSOR_WIND_BEARING)
                self.updated_data[CONF_SENSOR_WIND_GUST] = get_entity_id(CONF_SENSOR_WIND_GUST)
                self.updated_data[CONF_SENSOR_VISIBILITY] = get_entity_id(CONF_SENSOR_VISIBILITY)
                self.updated_data[CONF_SENSOR_UV_INDEX] = get_entity_id(CONF_SENSOR_UV_INDEX)
                self.updated_data[CONF_SENSOR_OZONE] = get_entity_id(CONF_SENSOR_OZONE)
                self.updated_data[CONF_SENSOR_CLOUD_COVERAGE] = get_entity_id(CONF_SENSOR_CLOUD_COVERAGE)
                self.updated_data[CONF_SENSOR_DEW_POINT] = get_entity_id(CONF_SENSOR_DEW_POINT)
                self.updated_data[CONF_SENSOR_APPARENT_TEMPERATURE] = get_entity_id(CONF_SENSOR_APPARENT_TEMPERATURE)
                
                return await self.async_step_condition_mapping_type()

        return self.async_show_form(
            step_id="local_sensors",
            data_schema=vol.Schema({
                vol.Required(CONF_SENSOR_TEMPERATURE, description={"suggested_value": data.get(CONF_SENSOR_TEMPERATURE)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="temperature", multiple=False)
                ),
                vol.Required(CONF_SENSOR_HUMIDITY, description={"suggested_value": data.get(CONF_SENSOR_HUMIDITY)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="humidity", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_PRESSURE, description={"suggested_value": data.get(CONF_SENSOR_PRESSURE)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class=["pressure", "atmospheric_pressure"], multiple=False)
                ),
                vol.Optional(CONF_SENSOR_RAIN_INTENSITY, description={"suggested_value": data.get(CONF_SENSOR_RAIN_INTENSITY)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_WIND_SPEED, description={"suggested_value": data.get(CONF_SENSOR_WIND_SPEED)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="wind_speed", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_WIND_BEARING, description={"suggested_value": data.get(CONF_SENSOR_WIND_BEARING)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_WIND_GUST, description={"suggested_value": data.get(CONF_SENSOR_WIND_GUST)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", device_class="wind_speed", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_VISIBILITY, description={"suggested_value": data.get(CONF_SENSOR_VISIBILITY)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_UV_INDEX, description={"suggested_value": data.get(CONF_SENSOR_UV_INDEX)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_OZONE, description={"suggested_value": data.get(CONF_SENSOR_OZONE)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_CLOUD_COVERAGE, description={"suggested_value": data.get(CONF_SENSOR_CLOUD_COVERAGE)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_DEW_POINT, description={"suggested_value": data.get(CONF_SENSOR_DEW_POINT)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", multiple=False)
                ),
                vol.Optional(CONF_SENSOR_APPARENT_TEMPERATURE, description={"suggested_value": data.get(CONF_SENSOR_APPARENT_TEMPERATURE)}): selector.EntitySelector(
                    selector.EntitySelectorConfig(domain="sensor", multiple=False)
                ),
            }),
            errors=errors,
        )

    async def async_step_condition_mapping_type(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step: Select mapping type for options flow."""
        from homeassistant.helpers import selector
        import voluptuous as vol
        errors = {}
        
        # Get current mapping type from updated data
        current_mapping_type = self.updated_data.get("mapping_type", "meteocat")
        if not isinstance(current_mapping_type, str) or current_mapping_type not in ["meteocat", "custom"]:
            _LOGGER.warning("Invalid mapping_type '%s' (type: %s) found in entry data, resetting to 'meteocat'", 
                          current_mapping_type, type(current_mapping_type))
            current_mapping_type = "meteocat"
            self.updated_data["mapping_type"] = "meteocat"
        
        if user_input is not None:
            mapping_type = user_input.get("mapping_type", current_mapping_type)
            _LOGGER.debug("Processing mapping_type: user_input=%s, current=%s, selected=%s", user_input, current_mapping_type, mapping_type)
            if mapping_type not in ["meteocat", "custom"]:
                _LOGGER.error("Invalid mapping_type value: %s (type: %s)", mapping_type, type(mapping_type))
                errors["mapping_type"] = "value_not_allowed"
            elif mapping_type == "meteocat":
                # Update local state
                self.updated_data["mapping_type"] = "meteocat"
                # Remove custom mapping fields if they exist
                self.updated_data.pop("custom_condition_mapping", None)
                self.updated_data.pop("local_condition_entity", None)
                
                # If sensors are already configured (local mode), close the flow
                # Otherwise, go to sensors configuration
                mode = self.updated_data.get(CONF_MODE)
                if mode == MODE_LOCAL and CONF_SENSOR_TEMPERATURE in self.updated_data:
                    return await self._finish_station_settings()
                else:
                    return await self.async_step_local_sensors()
                
            elif mapping_type == "custom":
                # Update local state
                self.updated_data["mapping_type"] = "custom"
                return await self.async_step_condition_mapping_custom()
        
        schema = vol.Schema({
            vol.Required(
                "mapping_type",
                default=current_mapping_type
            ): vol.All(
                selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=[
                            {"value": "meteocat", "label": "Meteocat"},
                            {"value": "custom", "label": "Personalitzat"}
                        ]
                    )
                ),
                vol.In(["meteocat", "custom"])
            ),
        })
        return self.async_show_form(
            step_id="condition_mapping_type",
            data_schema=schema,
            errors=errors,
            description_placeholders={"description": "mapping_description"},
        )

    async def async_step_condition_mapping_custom(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Step: Custom mapping config for options flow."""
        from homeassistant.helpers import selector
        import voluptuous as vol
        errors = {}
        
        # Get current custom mapping data from updated data
        current_entity = self.updated_data.get("local_condition_entity", "")
        current_mapping = self.updated_data.get("custom_condition_mapping", {})
        
        # Pre-process mapping for display (Invert: condition -> "1, 2, 3")
        inverted_mapping = {}
        
        # Only pre-fill from the user's saved custom mapping.
        # Showing Meteocat defaults here is misleading because this screen maps a local sensor.
        source_mapping = current_mapping
        
        if source_mapping:
            for code, condition in source_mapping.items():
                if condition in inverted_mapping:
                    inverted_mapping[condition].append(str(code))
                else:
                    inverted_mapping[condition] = [str(code)]
        
        if user_input is not None:
            # Validate required fields
            local_entity = user_input.get("local_condition_entity")
            # custom_mapping is processed by helper
            
            if not local_entity or local_entity == "":
                errors["local_condition_entity"] = "required"
                
            if not errors:
                # Parse the mapping
                try:
                    parsed_mapping = process_custom_mapping_form(user_input)
                except ValueError as e:
                    if "multiple conditions" in str(e):
                        errors["base"] = "duplicate_codes"
                    else:
                        errors["base"] = "invalid_format"
                else:
                    # Update local state
                    self.updated_data["mapping_type"] = "custom"
                    self.updated_data["custom_condition_mapping"] = parsed_mapping
                    self.updated_data["local_condition_entity"] = local_entity
                    
                    return await self._finish_station_settings()

        # Build schema with pre-fills
        schema_dict = {
            vol.Required(
                "local_condition_entity",
                description={"suggested_value": current_entity}
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="sensor", multiple=False)
            )
        }
        
        for condition in VALID_WEATHER_CONDITIONS:
            # Get existing codes for this condition
            existing_codes = inverted_mapping.get(condition, [])
            # Sort them numerically if possible for display
            try:
                existing_codes.sort(key=int)
            except ValueError:
                existing_codes.sort()
                
            schema_dict[vol.Optional(
                condition,
                description={"suggested_value": ", ".join(existing_codes)}
            )] = selector.TextSelector()

        schema = vol.Schema(schema_dict)
        return self.async_show_form(
            step_id="condition_mapping_custom",
            data_schema=schema,
            errors=errors,
            description_placeholders={"description": "custom_mapping_description"},
        )


async def async_migrate_entry(
    hass: HomeAssistant, entry: config_entries.ConfigEntry
) -> bool:
    """Convert existing station entries into grouped station subentries."""
    if entry.version >= MeteocatConfigFlow.VERSION:
        return True

    mode = entry.data.get(CONF_MODE)
    if mode not in (MODE_EXTERNAL, MODE_LOCAL):
        _LOGGER.error(
            "Cannot migrate Meteocat entry %s without a valid mode", entry.title
        )
        return False

    station_code = entry.data.get(CONF_STATION_CODE)
    municipality_code = entry.data.get(CONF_MUNICIPALITY_CODE)
    if mode == MODE_EXTERNAL and not station_code:
        _LOGGER.error(
            "Cannot migrate Meteocat entry %s without a station code", entry.title
        )
        return False
    if mode == MODE_LOCAL and not municipality_code:
        _LOGGER.error(
            "Cannot migrate Meteocat entry %s without a municipality code",
            entry.title,
        )
        return False

    service_title = (
        f"{entry.data.get(CONF_STATION_NAME, 'Station')} {station_code}"
        if mode == MODE_EXTERNAL
        else entry.data.get(CONF_MUNICIPALITY_NAME, "Municipality")
    )
    service_unique_id = (
        str(station_code)
        if mode == MODE_EXTERNAL
        else f"municipal_{municipality_code}"
    )
    service_data = {**entry.data, **(entry.options or {}), CONF_MODE: mode}
    service_title = station_subentry_title(service_title, service_data)
    service_subentry = config_entries.ConfigSubentry(
        data=MappingProxyType(service_data),
        subentry_id=entry.entry_id,
        subentry_type=SUBENTRY_TYPE_STATION,
        title=service_title,
        unique_id=service_unique_id,
    )

    hub_entry = next(
        (
            candidate
            for candidate in hass.config_entries.async_entries(DOMAIN)
            if candidate.entry_id != entry.entry_id
            and candidate.data.get(CONF_HUB_MODE) == mode
        ),
        None,
    )
    if hub_entry is None:
        hass.config_entries.async_update_entry(
            entry,
            data={CONF_HUB_MODE: mode, CONF_MODE: mode},
            options={},
            title=HUB_TITLES[mode],
            version=MeteocatConfigFlow.VERSION,
        )
        hass.config_entries.async_add_subentry(entry, service_subentry)
        return True

    if any(
        subentry.subentry_id == service_subentry.subentry_id
        or subentry.unique_id == service_unique_id
        for subentry in hub_entry.subentries.values()
    ):
        _LOGGER.error(
            "Cannot migrate duplicate station service %s into hub %s",
            service_title,
            hub_entry.title,
        )
        return False

    hass.config_entries.async_add_subentry(hub_entry, service_subentry)
    hass.config_entries.async_update_entry(
        entry,
        data={CONF_MIGRATED_TO_HUB: hub_entry.entry_id},
        options={},
        title=f"{service_title} (migrated)",
        version=MeteocatConfigFlow.VERSION,
    )
    hass.async_create_task(hass.config_entries.async_remove(entry.entry_id))
    return True
