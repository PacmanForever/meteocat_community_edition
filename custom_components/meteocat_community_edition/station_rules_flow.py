"""Options-flow helpers for station automation rules."""
from __future__ import annotations

import math
from typing import Any
from uuid import uuid4

import voluptuous as vol
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_MODE,
    CONF_SENSOR_APPARENT_TEMPERATURE,
    CONF_SENSOR_CLOUD_COVERAGE,
    CONF_SENSOR_DEW_POINT,
    CONF_SENSOR_HUMIDITY,
    CONF_SENSOR_OZONE,
    CONF_SENSOR_PRESSURE,
    CONF_SENSOR_RAIN_INTENSITY,
    CONF_SENSOR_TEMPERATURE,
    CONF_SENSOR_UV_INDEX,
    CONF_SENSOR_VISIBILITY,
    CONF_SENSOR_WIND_BEARING,
    CONF_SENSOR_WIND_GUST,
    CONF_SENSOR_WIND_SPEED,
    CONF_STATION_RULES,
    MODE_EXTERNAL,
    MODE_LOCAL,
    XEMA_VARIABLES,
)
from .station_rules import validate_script_actions

_STATION_PARAMETER_LABELS = {
    "ca": {
        "temperature": "Temperatura",
        "humidity": "Humitat relativa",
        "pressure": "Pressió atmosfèrica",
        "precipitation": "Precipitació diària",
        "wind_speed": "Velocitat del vent",
        "wind_direction": "Direcció del vent",
        "solar_radiation": "Radiació solar",
        "rain_intensity": "Intensitat de pluja",
        "wind_bearing": "Direcció del vent",
        "wind_gust": "Ràfega de vent",
        "visibility": "Visibilitat",
        "uv_index": "Índex UV",
        "ozone": "Ozó",
        "cloud_coverage": "Cobertura de núvols",
        "dew_point": "Punt de rosada",
        "apparent_temperature": "Temperatura aparent",
    },
    "en": {
        "temperature": "Temperature",
        "humidity": "Relative humidity",
        "pressure": "Atmospheric pressure",
        "precipitation": "Daily precipitation",
        "wind_speed": "Wind speed",
        "wind_direction": "Wind direction",
        "solar_radiation": "Solar radiation",
        "rain_intensity": "Rain intensity",
        "wind_bearing": "Wind direction",
        "wind_gust": "Wind gust",
        "visibility": "Visibility",
        "uv_index": "UV index",
        "ozone": "Ozone",
        "cloud_coverage": "Cloud coverage",
        "dew_point": "Dew point",
        "apparent_temperature": "Apparent temperature",
    },
    "es": {
        "temperature": "Temperatura",
        "humidity": "Humedad relativa",
        "pressure": "Presión atmosférica",
        "precipitation": "Precipitación diaria",
        "wind_speed": "Velocidad del viento",
        "wind_direction": "Dirección del viento",
        "solar_radiation": "Radiación solar",
        "rain_intensity": "Intensidad de lluvia",
        "wind_bearing": "Dirección del viento",
        "wind_gust": "Ráfaga de viento",
        "visibility": "Visibilidad",
        "uv_index": "Índice UV",
        "ozone": "Ozono",
        "cloud_coverage": "Cobertura de nubes",
        "dew_point": "Punto de rocío",
        "apparent_temperature": "Temperatura aparente",
    },
}
_STATION_OPERATOR_LABELS = {
    "ca": {">": "Més gran que", ">=": "Com a mínim", "<": "Menys que", "<=": "Com a màxim"},
    "en": {">": "Greater than", ">=": "At least", "<": "Less than", "<=": "At most"},
    "es": {">": "Mayor que", ">=": "Como mínimo", "<": "Menor que", "<=": "Como máximo"},
}
_STATION_RULE_ACTION_LABELS = {
    "ca": {
        "add": "Afegir una automatització",
        "edit": "Editar una automatització",
        "remove": "Eliminar una automatització",
        "done": "Desar i acabar",
    },
    "en": {
        "add": "Add an automation",
        "edit": "Edit an automation",
        "remove": "Remove an automation",
        "done": "Save and finish",
    },
    "es": {
        "add": "Añadir una automatización",
        "edit": "Editar una automatización",
        "remove": "Eliminar una automatización",
        "done": "Guardar y terminar",
    },
}

class StationRulesFlowMixin:
    """Provide station-rule option-flow steps to the options handler."""

    def _station_rule_parameters(
        self, selected_parameter: str | None = None
    ) -> list[dict[str, str]]:
        """Return the numeric parameters available for this station."""
        mode = self.updated_data.get(CONF_MODE, MODE_EXTERNAL)
        parameters: list[dict[str, str]] = []

        if mode == MODE_LOCAL:
            for key in (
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
            ):
                entity_id = self.updated_data.get(key)
                if isinstance(entity_id, list):
                    entity_id = entity_id[0] if entity_id else None
                if not isinstance(entity_id, str) or not entity_id:
                    continue
                parameter_name = key.removeprefix("sensor_")
                parameter_label = _STATION_PARAMETER_LABELS.get(
                    self._station_rule_language(), {}
                ).get(parameter_name, parameter_name.replace("_", " ").title())
                parameters.append(
                    {
                        "value": key,
                        "label": parameter_label,
                    }
                )
            return parameters

        station_entry = getattr(
            self, "_station_config_entry", self.config_entry
        )
        coordinator = getattr(station_entry, "runtime_data", None)

        measurements = (
            coordinator.data.get("measurements")
            if coordinator is not None and isinstance(coordinator.data, dict)
            else None
        )
        available_codes: set[str] = set()
        if isinstance(measurements, list) and measurements:
            station = measurements[0]
            variables = station.get("variables", []) if isinstance(station, dict) else []
            if isinstance(variables, list):
                supported_codes = {str(code) for code in XEMA_VARIABLES.values()}
                available_codes = {
                    str(variable["codi"])
                    for variable in variables
                    if isinstance(variable, dict)
                    and str(variable.get("codi")) in supported_codes
                }

        if selected_parameter and selected_parameter in {
            str(code) for code in XEMA_VARIABLES.values()
        }:
            available_codes.add(selected_parameter)

        translated_labels = _STATION_PARAMETER_LABELS.get(
            self._station_rule_language(), {}
        )
        names_by_code = {str(code): name for name, code in XEMA_VARIABLES.items()}
        for code in sorted(available_codes, key=int):
            variable_name = names_by_code.get(code, f"Variable {code}")
            parameter_label = translated_labels.get(
                variable_name, variable_name.replace("_", " ").title()
            )
            parameters.append(
                {
                    "value": code,
                    "label": parameter_label,
                }
            )
        return parameters

    def _station_rule_language(self) -> str:
        """Return a supported language code for selector labels."""
        language = getattr(getattr(self.hass, "config", None), "language", "en")
        return language.split("-")[0] if isinstance(language, str) else "en"

    def _station_rule_label(self, rule: dict[str, Any]) -> str:
        """Return a localized, readable summary for a configured rule."""
        parameter = rule.get("parameter")
        parameter_option = next(
            (
                option
                for option in self._station_rule_parameters(parameter)
                if option["value"] == parameter
            ),
            None,
        )
        parameter_label = (
            parameter_option["label"]
            if parameter_option is not None
            else str(parameter)
        )
        operator = rule.get("operator")
        operator_label = _STATION_OPERATOR_LABELS.get(
            self._station_rule_language(), {}
        ).get(operator, str(operator))
        threshold = rule.get("threshold")
        try:
            threshold_label = f"{float(threshold):g}"
        except (TypeError, ValueError, OverflowError):
            threshold_label = str(threshold)
        return f"{parameter_label} {operator_label} {threshold_label}"

    async def async_step_station_rules(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage threshold rules associated with this station."""
        errors: dict[str, str] = {}
        rules = self.updated_options.get(CONF_STATION_RULES, [])
        if not isinstance(rules, list):
            rules = []

        parameters = self._station_rule_parameters()
        if user_input is not None:
            operation = user_input.get("rule_action")
            if operation == "done":
                if result := await self._save_changes():
                    return result
                return self.async_create_entry(title="", data=None)
            if operation == "add":
                if not parameters:
                    errors["base"] = "no_station_rule_parameters"
                else:
                    self._station_rule_edit_id = None
                    return await self.async_step_station_rule()
            elif operation in ("edit", "remove"):
                rule_id = user_input.get("rule_id")
                selected_rule = next(
                    (
                        rule
                        for rule in rules
                        if isinstance(rule, dict) and rule.get("id") == rule_id
                    ),
                    None,
                )
                if selected_rule is None:
                    errors["rule_id"] = "select_station_rule"
                elif operation == "remove":
                    self._station_rule_remove_id = rule_id
                    return await self.async_step_station_rule_remove_confirmation()
                else:
                    self._station_rule_edit_id = rule_id
                    return await self.async_step_station_rule()
            else:
                errors["base"] = "invalid_station_rule"

        language = self._station_rule_language()
        labels = _STATION_RULE_ACTION_LABELS.get(language, {})
        operation_options = [
            {
                "value": "add",
                "label": labels.get("add", "Add an automation"),
            },
            {"value": "done", "label": labels.get("done", "Save and finish")},
        ]
        if rules:
            operation_options[1:1] = [
                {
                    "value": "edit",
                    "label": labels.get("edit", "Edit an automation"),
                },
                {
                    "value": "remove",
                    "label": labels.get("remove", "Remove an automation"),
                },
            ]

        schema: dict[Any, Any] = {
            vol.Required("rule_action", default="done"): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    mode=selector.SelectSelectorMode.LIST,
                    options=operation_options,
                )
            )
        }
        if rules:
            rule_options = [
                {
                    "value": rule["id"],
                    "label": self._station_rule_label(rule),
                }
                for rule in rules
                if isinstance(rule, dict) and isinstance(rule.get("id"), str)
            ]
            if rule_options:
                schema[vol.Optional("rule_id")] = selector.SelectSelector(
                selector.SelectSelectorConfig(
                    mode=selector.SelectSelectorMode.DROPDOWN,
                    options=rule_options,
                )
                )

        return self.async_show_form(
            step_id="station_rules",
            data_schema=vol.Schema(schema),
            errors=errors,
        )

    async def async_step_station_rule_remove_confirmation(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Ask the user to confirm removal of the selected rule."""
        rule_id = getattr(self, "_station_rule_remove_id", None)
        rules = self.updated_options.get(CONF_STATION_RULES, [])
        if not isinstance(rules, list) or not any(
            isinstance(rule, dict) and rule.get("id") == rule_id
            for rule in rules
        ):
            self._station_rule_remove_id = None
            return await self.async_step_station_rules(
                {"rule_action": "remove", "rule_id": rule_id}
            )

        return self.async_show_menu(
            step_id="station_rule_remove_confirmation",
            menu_options=["station_rule_remove", "station_rule_keep"],
        )

    async def async_step_station_rule_remove(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Remove the selected rule after confirmation."""
        rule_id = getattr(self, "_station_rule_remove_id", None)
        rules = self.updated_options.get(CONF_STATION_RULES, [])
        if not isinstance(rules, list) or not any(
            isinstance(rule, dict) and rule.get("id") == rule_id
            for rule in rules
        ):
            self._station_rule_remove_id = None
            return await self.async_step_station_rules(
                {"rule_action": "remove", "rule_id": rule_id}
            )

        self.updated_options[CONF_STATION_RULES] = [
            rule
            for rule in rules
            if not isinstance(rule, dict) or rule.get("id") != rule_id
        ]
        self._station_rule_remove_id = None
        return await self.async_step_station_rules()

    async def async_step_station_rule_keep(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Cancel rule removal and return to the rule list."""
        self._station_rule_remove_id = None
        return await self.async_step_station_rules()

    async def async_step_station_rule(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Add or edit one station threshold rule."""
        errors: dict[str, str] = {}
        rules = self.updated_options.get(CONF_STATION_RULES, [])
        if not isinstance(rules, list):
            rules = []

        rule_id = getattr(self, "_station_rule_edit_id", None)
        current_rule = next(
            (
                rule
                for rule in rules
                if isinstance(rule, dict) and rule.get("id") == rule_id
            ),
            {},
        )
        parameters = self._station_rule_parameters(
            current_rule.get("parameter")
        )
        parameter_values = {item["value"] for item in parameters}

        if user_input is not None:
            parameter = user_input.get("parameter")
            operator = user_input.get("operator")
            threshold = user_input.get("threshold")
            cooldown_hours = user_input.get(
                "cooldown_hours", current_rule.get("cooldown_hours", 0)
            )
            actions = user_input.get("actions")
            enabled = user_input.get(
                "enabled", current_rule.get("enabled", True)
            )
            try:
                numeric_threshold = (
                    math.nan if isinstance(threshold, bool) else float(threshold)
                )
            except (TypeError, ValueError, OverflowError):
                numeric_threshold = math.nan

            if parameter not in parameter_values:
                errors["parameter"] = "invalid_station_rule"
            if operator not in (">", ">=", "<", "<="):
                errors["operator"] = "invalid_station_rule"
            if not math.isfinite(numeric_threshold):
                errors["threshold"] = "invalid_station_rule"
            try:
                numeric_cooldown = (
                    math.nan
                    if isinstance(cooldown_hours, bool)
                    else float(cooldown_hours)
                )
            except (TypeError, ValueError, OverflowError):
                numeric_cooldown = math.nan
            if (
                not math.isfinite(numeric_cooldown)
                or numeric_cooldown < 0
                or not numeric_cooldown.is_integer()
            ):
                errors["cooldown_hours"] = "invalid_station_rule"
            if not isinstance(enabled, bool):
                errors["enabled"] = "invalid_station_rule"
            if not isinstance(actions, list) or not actions:
                errors["actions"] = "station_rule_actions_required"
            else:
                try:
                    validate_script_actions(actions)
                except vol.Invalid:
                    errors["actions"] = "invalid_station_rule"

            if not errors:
                new_rule = {
                    "id": rule_id or uuid4().hex,
                    "parameter": parameter,
                    "operator": operator,
                    "threshold": numeric_threshold,
                    "cooldown_hours": int(numeric_cooldown),
                    "enabled": enabled,
                    "actions": actions,
                }
                if rule_id:
                    updated_rules = [
                        new_rule
                        if isinstance(rule, dict) and rule.get("id") == rule_id
                        else rule
                        for rule in rules
                    ]
                else:
                    updated_rules = [*rules, new_rule]
                self.updated_options[CONF_STATION_RULES] = updated_rules
                return await self.async_step_station_rules()

        if not parameters:
            errors["base"] = "no_station_rule_parameters"

        language = self._station_rule_language()
        operator_labels = _STATION_OPERATOR_LABELS.get(language, {})
        selected_parameter = current_rule.get("parameter")
        schema: dict[Any, Any] = {
            vol.Required(
                "parameter",
                default=selected_parameter or (parameters[0]["value"] if parameters else None),
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(options=parameters)
            ),
            vol.Required(
                "operator", default=current_rule.get("operator", ">")
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    mode=selector.SelectSelectorMode.DROPDOWN,
                    options=[
                        {
                            "value": operator,
                            "label": operator_labels.get(operator, operator),
                        }
                        for operator in (">", ">=", "<", "<=")
                    ]
                )
            ),
            vol.Required(
                "threshold",
                default=current_rule.get("threshold", 0),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    mode=selector.NumberSelectorMode.BOX,
                    step=0.1,
                )
            ),
            vol.Required(
                "cooldown_hours",
                default=current_rule.get("cooldown_hours", 0),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    mode=selector.NumberSelectorMode.BOX,
                    min=0,
                    step=1,
                )
            ),
            vol.Required(
                "enabled", default=current_rule.get("enabled", True)
            ): bool,
            vol.Required(
                "actions", default=current_rule.get("actions", [])
            ): selector.ActionSelector(),
        }
        return self.async_show_form(
            step_id="station_rule",
            data_schema=vol.Schema(schema),
            errors=errors,
        )
