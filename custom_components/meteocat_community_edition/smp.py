"""Helpers for filtering Meteocat SMP warnings."""
from __future__ import annotations

import unicodedata
from datetime import datetime
from typing import Any

from homeassistant.util import dt as dt_util

SMP_METEOR_NAMES = {
    "rain_accumulation": "acumulacio de pluja",
    "rain_intensity": "intensitat de pluja",
    "wind": "vent",
    "heat": "calor",
    "cold": "fred",
    "sea_state": "estat de la mar",
    "snow": "neu",
    "night_heat": "calor nocturna",
    "violent_weather": "temps violent",
}


def normalize_smp_meteor(meteor: Any) -> str:
    """Normalize an SMP meteor name for comparisons."""
    return "".join(
        character
        for character in unicodedata.normalize("NFD", str(meteor).casefold())
        if unicodedata.category(character) != "Mn"
    )


def _contains_comarca(value: Any, comarca_code: str) -> bool:
    """Return whether an SMP payload contains an affected comarca."""
    if isinstance(value, dict):
        if "idComarca" in value and str(value["idComarca"]) == comarca_code:
            return True
        return any(_contains_comarca(item, comarca_code) for item in value.values())
    if isinstance(value, list):
        return any(_contains_comarca(item, comarca_code) for item in value)
    return False


def _filter_to_comarca(value: Any, comarca_code: str) -> Any:
    """Remove SMP affectations belonging to other comarques."""
    if isinstance(value, dict):
        if "idComarca" in value and str(value["idComarca"]) != comarca_code:
            return None
        filtered = {
            key: _filter_to_comarca(item, comarca_code)
            for key, item in value.items()
        }
        return {
            key: item
            for key, item in filtered.items()
            if item is not None
        }
    if isinstance(value, list):
        return [
            item
            for item in (
                _filter_to_comarca(item, comarca_code) for item in value
            )
            if item is not None
        ]
    return value


def _is_current_smp_warning(warning: dict[str, Any], now: datetime) -> bool:
    """Check that an SMP warning is valid now, excluding pre-alerts."""
    if str(warning.get("tipus", "")).casefold() == "preavís":
        return False
    if str(warning.get("estat", "")).casefold() != "vigent":
        return False

    start = dt_util.parse_datetime(warning.get("dataInici", ""))
    end = dt_util.parse_datetime(warning.get("dataFi", ""))
    if start and dt_util.as_utc(start) > dt_util.as_utc(now):
        return False
    if end and dt_util.as_utc(end) < dt_util.as_utc(now):
        return False
    return True


def filter_smp_warnings(
    episodes: list[dict[str, Any]], comarca_code: str, now: datetime
) -> list[dict[str, Any]]:
    """Return current SMP warnings affecting one comarca."""
    filtered_warnings: list[dict[str, Any]] = []
    for episode in episodes:
        episode_status = episode.get("estat", {})
        if not isinstance(episode_status, dict) or str(
            episode_status.get("nom", "")
        ).casefold() != "obert":
            continue

        meteor = episode.get("meteor", {})
        meteor_name = meteor.get("nom", "") if isinstance(meteor, dict) else ""
        warnings = episode.get("avisos", [])
        if not isinstance(warnings, list):
            continue

        for warning in warnings:
            if not isinstance(warning, dict) or not _is_current_smp_warning(
                warning, now
            ):
                continue
            if not _contains_comarca(warning, comarca_code):
                continue
            filtered_warning = _filter_to_comarca(warning, comarca_code)
            if isinstance(filtered_warning, dict):
                filtered_warnings.append(
                    {"meteor": meteor_name, **filtered_warning}
                )
    return filtered_warnings
