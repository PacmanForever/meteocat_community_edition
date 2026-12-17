"""Pure validation and mapping helpers for the Meteocat config flow."""
from __future__ import annotations

import re
from typing import Any

from homeassistant.components.weather import (
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_CLEAR_NIGHT,
    ATTR_CONDITION_EXCEPTIONAL,
    ATTR_CONDITION_FOG,
    ATTR_CONDITION_HAIL,
    ATTR_CONDITION_LIGHTNING,
    ATTR_CONDITION_LIGHTNING_RAINY,
    ATTR_CONDITION_PARTLYCLOUDY,
    ATTR_CONDITION_POURING,
    ATTR_CONDITION_RAINY,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SNOWY_RAINY,
    ATTR_CONDITION_SUNNY,
    ATTR_CONDITION_WINDY,
    ATTR_CONDITION_WINDY_VARIANT,
)

VALID_WEATHER_CONDITIONS = [
    ATTR_CONDITION_CLEAR_NIGHT,
    ATTR_CONDITION_SUNNY,
    ATTR_CONDITION_PARTLYCLOUDY,
    ATTR_CONDITION_CLOUDY,
    ATTR_CONDITION_RAINY,
    ATTR_CONDITION_POURING,
    ATTR_CONDITION_LIGHTNING,
    ATTR_CONDITION_LIGHTNING_RAINY,
    ATTR_CONDITION_HAIL,
    ATTR_CONDITION_SNOWY,
    ATTR_CONDITION_SNOWY_RAINY,
    ATTR_CONDITION_FOG,
    ATTR_CONDITION_WINDY,
    ATTR_CONDITION_WINDY_VARIANT,
    ATTR_CONDITION_EXCEPTIONAL,
]

_TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")


def is_valid_time_format(time_str: str) -> bool:
    """Validate time format HH:MM."""
    return bool(_TIME_PATTERN.match(time_str)) if time_str else False


def validate_update_times(time1: str, time2: str, time3: str) -> dict[str, str]:
    """Validate update times format and uniqueness."""
    errors = {}

    if not time1 or not time1.strip():
        errors["update_time_1"] = "required"
    elif not _TIME_PATTERN.match(time1):
        errors["update_time_1"] = "invalid_time_format"

    if time2 and time2.strip() and not _TIME_PATTERN.match(time2):
        errors["update_time_2"] = "invalid_time_format"

    if time3 and time3.strip() and not _TIME_PATTERN.match(time3):
        errors["update_time_3"] = "invalid_time_format"

    times = []
    if not errors.get("update_time_1"):
        times.append(time1)
    if time2 and time2.strip() and not errors.get("update_time_2"):
        times.append(time2)
    if time3 and time3.strip() and not errors.get("update_time_3"):
        times.append(time3)

    if len(times) != len(set(times)):
        errors["base"] = "times_must_differ"

    return errors


def process_custom_mapping_form(user_input: dict[str, Any]) -> dict[str, str]:
    """Process the custom mapping form input."""
    mapping = {}
    used_codes = set()

    for condition in VALID_WEATHER_CONDITIONS:
        codes_str = user_input.get(condition, "")
        if not codes_str:
            continue

        codes = [code.strip() for code in codes_str.split(",") if code.strip()]
        for code in codes:
            if code in used_codes:
                raise ValueError(f"Code {code} is assigned to multiple conditions")
            mapping[code] = condition
            used_codes.add(code)

    if not mapping:
        raise ValueError("Empty mapping")

    return mapping
