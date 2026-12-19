"""Tests for station threshold rules and their configured actions."""
import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType, InvalidData
from pytest_homeassistant_custom_component.common import MockConfigEntry
import voluptuous as vol

from custom_components.meteocat_community_edition.const import (
    CONF_API_KEY,
    CONF_ENABLE_FORECAST_DAILY,
    CONF_ENABLE_FORECAST_HOURLY,
    CONF_MODE,
    CONF_SENSOR_HUMIDITY,
    CONF_SENSOR_TEMPERATURE,
    CONF_STATION_RULES,
    CONF_UPDATE_TIME_1,
    DOMAIN,
    MODE_EXTERNAL,
    MODE_LOCAL,
)
from custom_components.meteocat_community_edition.coordinator import (
    MeteocatCoordinator,
)
from custom_components.meteocat_community_edition.station_rules import (
    StationRuleManager,
    condition_matches,
    external_measurement_value,
    validate_script_actions,
)
from custom_components.meteocat_community_edition.config_flow import (
    MeteocatOptionsFlow,
)


@pytest.mark.parametrize(
    ("value", "operator", "threshold", "expected"),
    [
        (26, ">", 25, True),
        (25, ">", 25, False),
        (25, ">=", 25, True),
        (-1, "<", 0, True),
        (0, "<=", 0, True),
    ],
)
def test_condition_matches(value, operator, threshold, expected):
    assert condition_matches(value, operator, threshold) is expected


def test_condition_matches_rejects_unsupported_operator():
    with pytest.raises(ValueError, match="Unsupported station rule operator"):
        condition_matches(1, "!=", 0)


def test_external_measurement_value_uses_sensor_semantics():
    measurements = [
        {
            "variables": [
                {"codi": 32, "lectures": [{"valor": 24.1}, {"valor": "25.2"}]},
                {
                    "codi": 35,
                    "lectures": [
                        {"valor": 0.4},
                        {"valor": None},
                        {"valor": "0.3"},
                    ],
                },
            ]
        }
    ]

    assert external_measurement_value(measurements, "32") == 25.2
    assert external_measurement_value(measurements, "35") == 0.7
    assert external_measurement_value(measurements, "34") is None
    assert external_measurement_value(None, "32") is None


@pytest.mark.parametrize(
    "measurements",
    [
        None,
        [],
        [None],
        [{}],
        [{"variables": None}],
        [{"variables": [None]}],
        [{"variables": [{"codi": 32, "lectures": None}]}],
        [{"variables": [{"codi": 32, "lectures": []}]}],
        [{"variables": [{"codi": 32, "lectures": [None]}]}],
    ],
)
def test_external_measurement_value_ignores_malformed_data(measurements):
    """Malformed station payloads do not satisfy a rule."""
    assert external_measurement_value(measurements, "32") is None


@pytest.mark.parametrize("value", [True, "invalid", float("inf"), float("nan")])
def test_external_measurement_value_rejects_non_numeric_latest_values(value):
    measurements = [
        {
            "variables": [
                {"codi": 32, "lectures": [{"valor": value}]},
            ]
        }
    ]

    assert external_measurement_value(measurements, "32") is None


def test_validate_script_actions_supports_legacy_home_assistant_schema(monkeypatch):
    def legacy_script_schema(actions):
        if any("action" in action for action in actions):
            raise vol.Invalid("Unable to determine action")
        return actions

    monkeypatch.setattr(
        "custom_components.meteocat_community_edition.station_rules.cv.SCRIPT_SCHEMA",
        legacy_script_schema,
    )

    assert validate_script_actions(
        [{"action": "test.record_action", "data": {"value": "executed"}}]
    ) == [{"service": "test.record_action", "data": {"value": "executed"}}]


def test_validate_script_actions_reraises_unchanged_invalid_actions(monkeypatch):
    def reject_all_actions(actions):
        raise vol.Invalid("unsupported action")

    monkeypatch.setattr(
        "custom_components.meteocat_community_edition.station_rules.cv.SCRIPT_SCHEMA",
        reject_all_actions,
    )
    actions = [{"invalid": "action"}]

    with pytest.raises(vol.Invalid, match="unsupported action"):
        validate_script_actions(actions)


def test_station_rule_manager_skips_invalid_configured_rules(hass, monkeypatch):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_MODE: MODE_EXTERNAL},
        options={
            CONF_STATION_RULES: [
                None,
                {
                    "id": "invalid-threshold",
                    "parameter": "32",
                    "operator": ">",
                    "threshold": "nan",
                    "actions": [{"action": "homeassistant.update_entity"}],
                },
                {
                    "id": "invalid-actions",
                    "parameter": "32",
                    "operator": ">",
                    "threshold": 25,
                    "actions": [{"action": "homeassistant.update_entity"}],
                },
            ]
        },
    )
    entry.add_to_hass(hass)
    monkeypatch.setattr(
        "custom_components.meteocat_community_edition.station_rules.validate_script_actions",
        Mock(side_effect=vol.Invalid("invalid action schema")),
    )

    manager = StationRuleManager(hass, entry)

    assert manager._rules == []


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("language", "labels"),
    [
        (
            "ca",
            (
                "Afegir una automatització",
                "Editar una automatització",
                "Eliminar una automatització",
            ),
        ),
        (
            "en",
            (
                "Add an automation",
                "Edit an automation",
                "Remove an automation",
            ),
        ),
        (
            "es",
            (
                "Añadir una automatización",
                "Editar una automatización",
                "Eliminar una automatización",
            ),
        ),
    ],
)
async def test_station_automation_menu_labels(hass, language, labels):
    """Localize the automation management choices."""
    hass.config.language = language
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_LOCAL,
            CONF_SENSOR_TEMPERATURE: "sensor.temperature",
        },
        options={
            CONF_STATION_RULES: [
                {
                    "id": "existing",
                    "parameter": CONF_SENSOR_TEMPERATURE,
                    "operator": ">",
                    "threshold": 10,
                    "actions": [{"action": "homeassistant.update_entity"}],
                }
            ]
        },
    )
    entry.add_to_hass(hass)
    flow = MeteocatOptionsFlow(entry)
    flow.hass = hass

    result = await flow.async_step_station_rules()
    selector = next(
        selector
        for marker, selector in result["data_schema"].schema.items()
        if str(marker) == "rule_action"
    )
    menu_labels = [option["label"] for option in selector.config["options"]]
    assert labels[:3] == tuple(menu_labels[:3])

    await flow.async_step_station_rules(
        {"rule_action": "add", "rule_id": "existing"}
    )
    result = await flow.async_step_station_rule()
    assert "form_action" not in {
        str(marker) for marker in result["data_schema"].schema
    }


@pytest.mark.asyncio
async def test_station_rule_form_reports_invalid_fields(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_EXTERNAL,
        },
        options={},
    )
    entry.add_to_hass(hass)
    entry.runtime_data = SimpleNamespace(
        data={"measurements": [{"variables": [{"codi": 32}]}]}
    )
    flow = MeteocatOptionsFlow(entry)
    flow.hass = hass

    result = await flow.async_step_station_rules({"rule_action": "add"})
    assert result["step_id"] == "station_rule"

    result = await flow.async_step_station_rule(
        {
            "parameter": "32",
            "operator": "!=",
            "threshold": float("inf"),
            "cooldown_hours": -1,
            "actions": [],
        }
    )

    assert result["errors"] == {
        "operator": "invalid_station_rule",
        "threshold": "invalid_station_rule",
        "cooldown_hours": "invalid_station_rule",
        "actions": "station_rule_actions_required",
    }


@pytest.mark.asyncio
async def test_station_rule_add_requires_available_parameters(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_LOCAL,
        },
        options={},
    )
    entry.add_to_hass(hass)
    flow = MeteocatOptionsFlow(entry)
    flow.hass = hass

    result = await flow.async_step_station_rules({"rule_action": "add"})

    assert result["errors"] == {"base": "no_station_rule_parameters"}


@pytest.mark.asyncio
async def test_station_rules_rejects_unknown_action(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "test-key", CONF_MODE: MODE_LOCAL},
        options={},
    )
    entry.add_to_hass(hass)
    flow = MeteocatOptionsFlow(entry)
    flow.hass = hass

    result = await flow.async_step_station_rules({"rule_action": "unknown"})

    assert result["errors"] == {"base": "invalid_station_rule"}


@pytest.mark.asyncio
async def test_station_rule_remove_rejects_unknown_rule_id(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_LOCAL,
            CONF_SENSOR_TEMPERATURE: "sensor.temperature",
        },
        options={
            CONF_STATION_RULES: [
                {
                    "id": "existing",
                    "parameter": CONF_SENSOR_TEMPERATURE,
                    "operator": ">",
                    "threshold": 25,
                    "actions": [{"action": "homeassistant.update_entity"}],
                }
            ]
        },
    )
    entry.add_to_hass(hass)
    flow = MeteocatOptionsFlow(entry)
    flow.hass = hass

    result = await flow.async_step_station_rules(
        {"rule_action": "remove", "rule_id": "missing"}
    )

    assert result["errors"] == {"rule_id": "select_station_rule"}
    assert flow.updated_options[CONF_STATION_RULES][0]["id"] == "existing"


@pytest.mark.asyncio
async def test_station_rule_form_rejects_malformed_input_and_state(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_LOCAL,
            CONF_SENSOR_TEMPERATURE: [],
            CONF_SENSOR_HUMIDITY: ["sensor.humidity"],
        },
        options={CONF_STATION_RULES: "invalid"},
    )
    entry.add_to_hass(hass)
    flow = MeteocatOptionsFlow(entry)
    flow.hass = hass

    assert flow._station_rule_parameters() == [
        {"value": CONF_SENSOR_HUMIDITY, "label": "Relative humidity"}
    ]

    result = await flow.async_step_station_rules()
    assert result["step_id"] == "station_rules"

    result = await flow.async_step_station_rule(
        {
            "parameter": "unknown",
            "operator": "!=",
            "threshold": "not-a-number",
            "actions": [{"not_action": "invalid"}],
        }
    )

    assert result["errors"] == {
        "parameter": "invalid_station_rule",
        "operator": "invalid_station_rule",
        "threshold": "invalid_station_rule",
        "actions": "invalid_station_rule",
    }


@pytest.mark.asyncio
async def test_station_rule_edit_and_remove_existing_rule(hass):
    existing_rule = {
        "id": "existing",
        "parameter": CONF_SENSOR_TEMPERATURE,
        "operator": ">",
        "threshold": None,
        "actions": [{"action": "homeassistant.update_entity"}],
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_LOCAL,
            CONF_SENSOR_TEMPERATURE: "sensor.temperature",
        },
        options={CONF_STATION_RULES: [existing_rule]},
    )
    entry.add_to_hass(hass)
    flow = MeteocatOptionsFlow(entry)
    flow.hass = hass

    result = await flow.async_step_station_rules()
    assert result["step_id"] == "station_rules"
    rule_selector = next(
        selector
        for marker, selector in result["data_schema"].schema.items()
        if str(marker) == "rule_id"
    )
    assert rule_selector.config["mode"] == "dropdown"
    assert rule_selector.config["options"][0]["label"].endswith("None")

    result = await flow.async_step_station_rules(
        {"rule_action": "edit", "rule_id": "existing"}
    )
    assert result["step_id"] == "station_rule"

    result = await flow.async_step_station_rule(
        {
            "parameter": CONF_SENSOR_TEMPERATURE,
            "operator": "<",
            "threshold": 10,
            "enabled": False,
            "actions": [{"action": "homeassistant.update_entity"}],
        }
    )
    assert result["step_id"] == "station_rules"
    assert flow.updated_options[CONF_STATION_RULES][0]["threshold"] == 10
    assert flow.updated_options[CONF_STATION_RULES][0]["id"] == "existing"
    assert flow.updated_options[CONF_STATION_RULES][0]["cooldown_hours"] == 0
    assert flow.updated_options[CONF_STATION_RULES][0]["enabled"] is False

    result = await flow.async_step_station_rules(
        {"rule_action": "remove", "rule_id": "existing"}
    )
    assert result["step_id"] == "station_rule_remove_confirmation"
    assert result["menu_options"] == [
        "station_rule_remove",
        "station_rule_keep",
    ]
    assert flow.updated_options[CONF_STATION_RULES][0]["id"] == "existing"

    result = await flow.async_step_station_rule_keep()
    assert result["step_id"] == "station_rules"
    assert flow.updated_options[CONF_STATION_RULES][0]["id"] == "existing"

    result = await flow.async_step_station_rules(
        {"rule_action": "remove", "rule_id": "existing"}
    )
    assert result["step_id"] == "station_rule_remove_confirmation"

    result = await flow.async_step_station_rule_remove()
    assert result["step_id"] == "station_rules"
    assert flow.updated_options[CONF_STATION_RULES] == []


@pytest.mark.asyncio
async def test_station_rule_form_without_parameters_reports_error(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "test-key", CONF_MODE: MODE_LOCAL},
        options={},
    )
    entry.add_to_hass(hass)
    flow = MeteocatOptionsFlow(entry)
    flow.hass = hass

    result = await flow.async_step_station_rule()

    assert result["errors"] == {"base": "no_station_rule_parameters"}


@pytest.mark.asyncio
async def test_external_rules_fire_only_when_condition_crosses_up(hass: HomeAssistant):
    calls: list[str] = []
    completed_actions: asyncio.Queue[str] = asyncio.Queue()

    async def record_action(call):
        calls.append(call.data["value"])
        completed_actions.put_nowait(call.data["value"])

    hass.services.async_register("test", "record_action", record_action)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "test-key", CONF_MODE: MODE_EXTERNAL},
        options={
            CONF_STATION_RULES: [
                {
                    "id": "hot",
                    "parameter": "32",
                    "operator": ">",
                    "threshold": 25,
                    "actions": [
                        {
                            "action": "test.record_action",
                            "data": {"value": "temperature threshold"},
                        }
                    ],
                }
            ]
        },
    )
    entry.add_to_hass(hass)
    manager = StationRuleManager(hass, entry)

    def update_temperature(value):
        manager.process_external_measurements(
            [{"variables": [{"codi": 32, "lectures": [{"valor": value}]}]}]
        )

    update_temperature(27)
    update_temperature(30)
    await hass.async_block_till_done()
    assert calls == []

    update_temperature(24)
    update_temperature(26)
    update_temperature(28)
    await hass.async_block_till_done()
    await asyncio.wait_for(completed_actions.get(), timeout=5)
    assert calls == ["temperature threshold"]

    update_temperature(25)
    update_temperature(26)
    await hass.async_block_till_done()
    await asyncio.wait_for(completed_actions.get(), timeout=5)
    assert calls == ["temperature threshold", "temperature threshold"]


def test_external_rule_cooldown_suppresses_repeated_crossings(
    hass: HomeAssistant, monkeypatch
):
    """A rule cannot run again until its configured cooldown has elapsed."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "test-key", CONF_MODE: MODE_EXTERNAL},
        options={
            CONF_STATION_RULES: [
                {
                    "id": "hot",
                    "parameter": "32",
                    "operator": ">",
                    "threshold": 25,
                    "cooldown_hours": 2,
                    "actions": [{"action": "homeassistant.update_entity"}],
                }
            ]
        },
    )
    entry.add_to_hass(hass)
    manager = StationRuleManager(hass, entry)
    schedule_actions = Mock()
    manager._schedule_actions = schedule_actions
    clock = [datetime(2026, 1, 1, tzinfo=timezone.utc)]
    monkeypatch.setattr(
        "custom_components.meteocat_community_edition.station_rules.dt_util.utcnow",
        lambda: clock[0],
    )

    def update_temperature(value):
        manager.process_external_measurements(
            [{"variables": [{"codi": 32, "lectures": [{"valor": value}]}]}]
        )

    update_temperature(24)
    update_temperature(26)
    update_temperature(24)
    update_temperature(26)
    assert schedule_actions.call_count == 1

    clock[0] += timedelta(hours=2)
    update_temperature(24)
    update_temperature(26)
    assert schedule_actions.call_count == 2


@pytest.mark.asyncio
async def test_disabled_external_rule_never_runs(hass: HomeAssistant):
    calls: list[str] = []

    async def record_action(call):
        calls.append(call.data["value"])

    hass.services.async_register("test", "record_action", record_action)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "test-key", CONF_MODE: MODE_EXTERNAL},
        options={
            CONF_STATION_RULES: [
                {
                    "id": "disabled",
                    "parameter": "32",
                    "operator": ">",
                    "threshold": 25,
                    "enabled": False,
                    "actions": [
                        {
                            "action": "test.record_action",
                            "data": {"value": "should not run"},
                        }
                    ],
                }
            ]
        },
    )
    entry.add_to_hass(hass)
    manager = StationRuleManager(hass, entry)
    manager.process_external_measurements(
        [{"variables": [{"codi": 32, "lectures": [{"valor": 20}]}]}]
    )
    manager.process_external_measurements(
        [{"variables": [{"codi": 32, "lectures": [{"valor": 30}]}]}]
    )
    await hass.async_block_till_done()

    assert calls == []
    assert manager._rules == []


@pytest.mark.asyncio
async def test_coordinator_evaluates_only_successful_measurement_refreshes(
    hass: HomeAssistant,
):
    calls: list[int] = []
    completed_actions: asyncio.Queue[int] = asyncio.Queue()

    async def record_action(call):
        calls.append(call.data["value"])
        completed_actions.put_nowait(call.data["value"])

    hass.services.async_register("test", "record_temperature", record_action)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_EXTERNAL,
            "station_code": "YM",
            "_station_data": {"codi": "YM"},
        },
        options={
            CONF_STATION_RULES: [
                {
                    "id": "hot",
                    "parameter": "32",
                    "operator": ">",
                    "threshold": 25,
                    "actions": [
                        {
                            "action": "test.record_temperature",
                            "data": {"value": 1},
                        }
                    ],
                }
            ]
        },
    )
    entry.add_to_hass(hass)
    coordinator = MeteocatCoordinator(hass, entry)
    coordinator.enable_forecast_daily = False
    coordinator.enable_forecast_hourly = False
    readings = iter((27, 24, 26))

    async def get_measurements(_station_code):
        value = next(readings)
        return [
            {
                "codi": "YM",
                "variables": [
                    {"codi": 32, "lectures": [{"valor": value}]}
                ],
            }
        ]

    coordinator.api.get_station_measurements = get_measurements
    coordinator.api.get_quotes = AsyncMock(return_value={})
    coordinator.api.find_municipality_for_station = AsyncMock(return_value=None)

    try:
        coordinator._force_measurements = True
        data = await coordinator._async_update_data()
        coordinator.data = data
        await hass.async_block_till_done()
        assert calls == []

        coordinator._force_forecast = True
        data = await coordinator._async_update_data()
        coordinator.data = data
        await hass.async_block_till_done()
        assert calls == []

        for expected_calls in (0, 1):
            coordinator._force_measurements = True
            data = await coordinator._async_update_data()
            coordinator.data = data
            await hass.async_block_till_done()
            if expected_calls:
                await asyncio.wait_for(completed_actions.get(), timeout=5)
            assert len(calls) == expected_calls
    finally:
        await coordinator.async_shutdown()

    assert calls == [1]


@pytest.mark.asyncio
async def test_local_rules_ignore_initial_and_unavailable_values(hass: HomeAssistant):
    entity_id = "sensor.local_temperature"
    hass.states.async_set(entity_id, "-2")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_LOCAL,
            CONF_SENSOR_TEMPERATURE: entity_id,
        },
        options={
            CONF_STATION_RULES: [
                {
                    "id": "freezing",
                    "parameter": CONF_SENSOR_TEMPERATURE,
                    "operator": "<",
                    "threshold": 0,
                    "actions": [{"action": "homeassistant.update_entity"}],
                }
            ]
        },
    )
    entry.add_to_hass(hass)
    manager = StationRuleManager(hass, entry)
    schedule_actions = Mock()
    manager._schedule_actions = schedule_actions
    manager.async_setup()

    hass.states.async_set(entity_id, "-3")
    hass.states.async_set(entity_id, "unknown")
    hass.states.async_set(entity_id, "-2")
    hass.states.async_set(entity_id, "2")
    await hass.async_block_till_done()
    assert schedule_actions.call_count == 0

    hass.states.async_set(entity_id, "-1")
    await hass.async_block_till_done()
    assert schedule_actions.call_count == 1

    manager.async_unload()


@pytest.mark.asyncio
async def test_rule_runs_configured_home_assistant_actions(hass: HomeAssistant):
    calls: list[str] = []

    async def record_action(call):
        calls.append(call.data["value"])

    hass.services.async_register("test", "record_action", record_action)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_API_KEY: "test-key", CONF_MODE: MODE_EXTERNAL},
    )
    entry.add_to_hass(hass)
    manager = StationRuleManager(hass, entry)

    await manager._async_run_actions(
        {
            "id": "test-action",
            "actions": [
                {
                    "action": "test.record_action",
                    "data": {"value": "executed"},
                }
            ],
        }
    )

    assert calls == ["executed"]


@pytest.mark.asyncio
async def test_external_options_flow_saves_station_rule(hass: HomeAssistant):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_EXTERNAL,
            "station_code": "YM",
            "municipality_code": "081131",
        },
        options={},
    )
    entry.add_to_hass(hass)
    entry.runtime_data = type(
        "CoordinatorStub",
        (),
        {
            "data": {
                "measurements": [
                    {
                        "variables": [
                            {"codi": 32, "lectures": [{"valor": 20}]},
                            {"codi": 35, "lectures": [{"valor": 1}]},
                        ]
                    }
                ]
            }
        },
    )()

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "station_rules"},
    )
    assert result["step_id"] == "station_rules"
    station_rules_schema = result["data_schema"].schema
    action_selector = next(
        selector
        for marker, selector in station_rules_schema.items()
        if str(marker) == "rule_action"
    )
    assert action_selector.config["mode"] == "list"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"rule_action": "add"}
    )
    assert result["step_id"] == "station_rule"
    rule_schema = result["data_schema"].schema
    enabled_key = next(
        marker for marker in rule_schema if str(marker) == "enabled"
    )
    assert rule_schema[enabled_key] is bool
    parameter_selector = next(
        selector
        for marker, selector in rule_schema.items()
        if str(marker) == "parameter"
    )
    parameter_labels = {
        option["label"] for option in parameter_selector.config["options"]
    }
    assert parameter_labels == {"Temperature", "Daily precipitation"}
    operator_selector = next(
        selector
        for marker, selector in rule_schema.items()
        if str(marker) == "operator"
    )
    assert operator_selector.config["mode"] == "dropdown"
    with pytest.raises(InvalidData):
        await hass.config_entries.options.async_configure(
            result["flow_id"],
            user_input={
                "parameter": "34",
                "operator": ">",
                "threshold": 25,
                "actions": [
                    {
                        "action": "homeassistant.update_entity",
                        "target": {"entity_id": "sensor.test"},
                    }
                ],
            },
        )

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "parameter": "32",
            "operator": ">",
            "threshold": 25,
            "cooldown_hours": 3,
            "enabled": False,
            "actions": [
                {
                    "action": "homeassistant.update_entity",
                    "target": {"entity_id": "sensor.test"},
                }
            ],
        },
    )
    assert result["step_id"] == "station_rules"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"rule_action": "done"}
    )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    rule = entry.options[CONF_STATION_RULES][0]
    assert rule["parameter"] == "32"
    assert rule["operator"] == ">"
    assert rule["threshold"] == 25
    assert rule["cooldown_hours"] == 3
    assert rule["enabled"] is False
    assert rule["actions"][0]["action"] == "homeassistant.update_entity"


@pytest.mark.asyncio
async def test_local_options_flow_saves_rule_for_configured_sensor(
    hass: HomeAssistant,
):
    hass.states.async_set(
        "sensor.outdoor_temperature",
        "20",
        {
            "friendly_name": "Davis Vue temperature",
            "unit_of_measurement": "°F",
        },
    )
    hass.states.async_set(
        "sensor.outdoor_humidity",
        "50",
        {
            "friendly_name": "Davis Vue humidity",
            "unit_of_measurement": "%",
        },
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_API_KEY: "test-key",
            CONF_MODE: MODE_LOCAL,
            "municipality_code": "081131",
            CONF_SENSOR_TEMPERATURE: "sensor.outdoor_temperature",
            CONF_SENSOR_HUMIDITY: "sensor.outdoor_humidity",
            "mapping_type": "meteocat",
        },
        options={},
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"next_step_id": "station_rules"}
    )
    assert result["step_id"] == "station_rules"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"rule_action": "add"}
    )
    assert result["step_id"] == "station_rule"
    rule_schema = result["data_schema"].schema
    parameter_selector = next(
        selector
        for marker, selector in rule_schema.items()
        if str(marker) == "parameter"
    )
    parameter_labels = {
        option["label"] for option in parameter_selector.config["options"]
    }
    assert parameter_labels == {"Temperature", "Relative humidity"}
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            "parameter": CONF_SENSOR_TEMPERATURE,
            "operator": "<",
            "threshold": 0,
            "actions": [
                {
                    "action": "homeassistant.update_entity",
                    "target": {"entity_id": "sensor.test"},
                }
            ],
        },
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], user_input={"rule_action": "done"}
    )

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_STATION_RULES][0]["parameter"] == (
        CONF_SENSOR_TEMPERATURE
    )
