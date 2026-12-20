"""Image platform for active SMP weather warnings."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET
from xml.sax.saxutils import quoteattr

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util, slugify

from .const import (
    ATTRIBUTION,
    CONF_MODE,
    CONF_MUNICIPALITY_CODE,
    CONF_MUNICIPALITY_NAME,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    DOMAIN,
    MANUFACTURER,
    MODE_EXTERNAL,
)
from .coordinator import MeteocatConfigEntry, MeteocatCoordinator
from .hub import station_entries_for_platform
from .smp import SMP_METEOR_NAMES, normalize_smp_meteor

PARALLEL_UPDATES = 0

_METEOR_KEY_BY_NAME = {
    meteor_name: meteor_key
    for meteor_key, meteor_name in SMP_METEOR_NAMES.items()
}
_ICON_BY_METEOR_KEY = {
    "rain_accumulation": "raindrop",
    "rain_intensity": "extreme-rain",
    "wind": "wind",
    "heat": "thermometer-sun",
    "cold": "thermometer-snow",
    "sea_state": "water-tide-high",
    "snow": "extreme-snow",
    "night_heat": "thermometer-moon",
    "violent_weather": "thunderstorms-extreme",
}
_ICON_DIRECTORY = Path(__file__).parent / "alert_icons" / "meteocons" / "line"
_SVG_NAMESPACE = "http://www.w3.org/2000/svg"
_ICON_SIZE = 128
_ICON_GAP = 12
_WARNING_BADGE_SIZE = 36
_WARNING_BADGE_INSET = 16
_WARNING_BADGE_UP_OFFSET = 6
_EMPTY_SVG = (
    f'<svg xmlns="{_SVG_NAMESPACE}" width="1" height="1" '
    'viewBox="0 0 1 1"/>'
).encode()


@lru_cache(maxsize=len(_ICON_BY_METEOR_KEY) + 1)
def _icon_svg_parts(icon_name: str) -> tuple[str, str, str]:
    """Return a bundled icon's viewBox, root attributes, and inline markup."""
    icon_path = _ICON_DIRECTORY / f"{icon_name}.svg"
    icon_root = ET.fromstring(icon_path.read_bytes())
    view_box = icon_root.get("viewBox")
    if view_box is None:
        raise ValueError(f"Bundled Meteocons icon {icon_name!r} has no viewBox")

    root_attributes = " ".join(
        f"{name}={quoteattr(value)}"
        for name, value in icon_root.attrib.items()
        if name != "viewBox"
    )
    markup = "".join(
        ET.tostring(child, encoding="unicode")
        for child in icon_root
    )
    return view_box, root_attributes, markup


def _inline_icon_svg(
    icon_name: str,
    x: int,
    y: int,
    size: int,
    role: str,
) -> str:
    """Inline a Meteocons SVG so its SMIL animations remain active."""
    view_box, root_attributes, markup = _icon_svg_parts(icon_name)
    attributes = f" {root_attributes}" if root_attributes else ""
    return (
        f'<svg data-role="{role}" x="{x}" y="{y}" width="{size}" '
        f'height="{size}" viewBox={quoteattr(view_box)} '
        f'preserveAspectRatio="xMidYMid meet"{attributes}>'
        f"{markup}</svg>"
    )


def _active_icon_names(alerts: list[dict[str, Any]]) -> tuple[str, ...]:
    """Map active SMP warnings to their Meteocons icons."""
    icon_names = []
    for alert in alerts:
        meteor_key = _METEOR_KEY_BY_NAME.get(
            normalize_smp_meteor(alert.get("meteor", ""))
        )
        if meteor_key is not None:
            icon_name = _ICON_BY_METEOR_KEY.get(meteor_key)
            if icon_name is not None:
                icon_names.append(icon_name)
    return tuple(icon_names)


def _render_alerts_svg(alerts: list[dict[str, Any]]) -> bytes:
    """Render one transparent, animated SVG containing active warning icons."""
    icon_names = _active_icon_names(alerts)
    if not icon_names:
        return _EMPTY_SVG

    width = len(icon_names) * _ICON_SIZE + (len(icon_names) + 1) * _ICON_GAP
    height = _ICON_SIZE + 2 * _ICON_GAP
    images = []

    for index, icon_name in enumerate(icon_names):
        x = _ICON_GAP + index * (_ICON_SIZE + _ICON_GAP)
        images.append(
            _inline_icon_svg(
                icon_name,
                x,
                _ICON_GAP,
                _ICON_SIZE,
                "weather",
            )
        )
        images.append(
            _inline_icon_svg(
                "warning-badge",
                x + _ICON_SIZE - _WARNING_BADGE_SIZE - _WARNING_BADGE_INSET,
                _ICON_GAP
                + _ICON_SIZE
                - _WARNING_BADGE_SIZE
                - _WARNING_BADGE_INSET
                - _WARNING_BADGE_UP_OFFSET,
                _WARNING_BADGE_SIZE,
                "warning",
            )
        )

    return (
        f'<svg xmlns="{_SVG_NAMESPACE}" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">{"".join(images)}</svg>'
    ).encode()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MeteocatConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up an active-alert image for each station service."""
    for station_entry, subentry_id in station_entries_for_platform(entry):
        mode = station_entry.data.get(CONF_MODE, MODE_EXTERNAL)
        if mode == MODE_EXTERNAL:
            station_code = station_entry.data.get(CONF_STATION_CODE, "")
            entity_name = station_entry.data.get(
                CONF_STATION_NAME, f"Station {station_code}"
            )
        else:
            municipality_code = station_entry.data.get(CONF_MUNICIPALITY_CODE, "")
            entity_name = station_entry.data.get(
                CONF_MUNICIPALITY_NAME, f"Municipality {municipality_code}"
            )

        coordinator: MeteocatCoordinator = station_entry.runtime_data
        image_entity = MeteocatSmpAlertsImage(
            hass,
            coordinator,
            station_entry,
            entity_name,
            mode,
        )

        if subentry_id is None:
            async_add_entities([image_entity])
        else:
            async_add_entities(
                [image_entity],
                config_subentry_id=subentry_id,
            )


class MeteocatSmpAlertsImage(
    CoordinatorEntity[MeteocatCoordinator], ImageEntity
):
    """Image showing one animated icon for each active SMP warning."""

    _attr_attribution = ATTRIBUTION
    _attr_content_type = "image/svg+xml"
    _attr_has_entity_name = True
    _attr_translation_key = "active_alerts"

    def __init__(
        self,
        hass: HomeAssistant,
        coordinator: MeteocatCoordinator,
        entry: MeteocatConfigEntry,
        entity_name: str,
        mode: str,
    ) -> None:
        """Initialize the active SMP warnings image."""
        ImageEntity.__init__(self, hass)
        CoordinatorEntity.__init__(self, coordinator)
        self._attr_unique_id = f"{entry.entry_id}_smp_active_alerts_image"
        self.entity_id = f"image.{slugify(entity_name)}_active_alerts"
        self._attr_image_last_updated = dt_util.utcnow()
        self._attr_device_info = {
            "identifiers": {(DOMAIN, entry.entry_id)},
            "name": entity_name,
            "manufacturer": MANUFACTURER,
            "model": (
                "Estació Meteocat" if mode == MODE_EXTERNAL else "Predicció Municipi"
            ),
        }
        data = coordinator.data
        alerts = data.get("smp_alerts") if isinstance(data, dict) else None
        self._last_icon_names = (
            _active_icon_names(alerts) if isinstance(alerts, list) else None
        )

    @property
    def available(self) -> bool:
        """Return whether an SMP alerts query has produced usable data."""
        data = self.coordinator.data
        return isinstance(data, dict) and isinstance(data.get("smp_alerts"), list)

    def image(self) -> bytes:
        """Return the transparent SVG for the current active warnings."""
        data = self.coordinator.data
        alerts = data.get("smp_alerts", []) if isinstance(data, dict) else []
        if not isinstance(alerts, list):
            alerts = []
        return _render_alerts_svg(
            [alert for alert in alerts if isinstance(alert, dict)]
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Refresh the image URL only when its visible icons change."""
        data = self.coordinator.data
        alerts = data.get("smp_alerts") if isinstance(data, dict) else None
        icon_names = (
            _active_icon_names(alerts) if isinstance(alerts, list) else None
        )
        if icon_names != self._last_icon_names:
            self._last_icon_names = icon_names
            self._attr_image_last_updated = dt_util.utcnow()
            self.async_update_token()
        super()._handle_coordinator_update()
