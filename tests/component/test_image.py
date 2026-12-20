"""Tests for the active SMP alerts image platform."""
from __future__ import annotations

import base64
from unittest.mock import MagicMock, patch
from xml.etree import ElementTree as ET

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.meteocat_community_edition.const import (
    CONF_MODE,
    CONF_STATION_CODE,
    CONF_STATION_NAME,
    DOMAIN,
    MODE_EXTERNAL,
)
from custom_components.meteocat_community_edition.image import (
    MeteocatSmpAlertsImage,
    async_setup_entry,
)

_SVG_NAMESPACE = "http://www.w3.org/2000/svg"


def _create_image(
    hass: HomeAssistant, alerts: list[dict[str, str]] | None
) -> MeteocatSmpAlertsImage:
    """Create an active alerts image with coordinator data."""
    coordinator = MagicMock()
    coordinator.data = {"smp_alerts": alerts} if alerts is not None else {}
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "X4",
            CONF_STATION_NAME: "Test Station",
        },
    )
    return MeteocatSmpAlertsImage(
        hass,
        coordinator,
        entry,
        "Test Station",
        MODE_EXTERNAL,
    )


def _embedded_icon_ids(svg: bytes, role: str = "weather") -> list[str]:
    """Extract the first group ID from each embedded icon."""
    root = ET.fromstring(svg)
    icon_ids = []
    for image in root.findall(f"{{{_SVG_NAMESPACE}}}image"):
        if image.attrib["data-role"] != role:
            continue
        data_uri = image.attrib["href"]
        encoded_svg = data_uri.removeprefix("data:image/svg+xml;base64,")
        icon_root = ET.fromstring(base64.b64decode(encoded_svg))
        icon_ids.append(
            next(
                node.attrib["id"]
                for node in icon_root.iter()
                if node.tag.endswith("g") and "id" in node.attrib
            )
        )
    return icon_ids


async def test_setup_adds_image_entity_for_station(hass: HomeAssistant):
    """Set up one named image entity for each station service."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_MODE: MODE_EXTERNAL,
            CONF_STATION_CODE: "X4",
            CONF_STATION_NAME: "Test Station",
        },
    )
    coordinator = MagicMock()
    coordinator.data = {"smp_alerts": []}
    entry.runtime_data = coordinator
    added_entities = []

    def add_entities(entities):
        added_entities.extend(entities)

    await async_setup_entry(hass, entry, add_entities)

    assert len(added_entities) == 1
    image = added_entities[0]
    assert isinstance(image, MeteocatSmpAlertsImage)
    assert image.entity_id == "image.test_station_active_alerts"
    assert image.unique_id == f"{entry.entry_id}_smp_active_alerts_image"
    assert image._attr_translation_key == "active_alerts"
    assert image.content_type == "image/svg+xml"


def test_image_is_unavailable_without_an_alert_result(hass: HomeAssistant):
    """Do not present an empty image as a successful alerts result."""
    image = _create_image(hass, None)

    assert not image.available

    image.coordinator.data = {"smp_alerts": []}
    assert image.available


def test_image_is_empty_and_transparent_without_active_alerts(
    hass: HomeAssistant,
):
    """No active warnings produce a transparent SVG with no icon elements."""
    image = _create_image(hass, [])

    root = ET.fromstring(image.image())

    assert root.attrib["viewBox"] == "0 0 1 1"
    assert not root.findall(f"{{{_SVG_NAMESPACE}}}image")
    assert not root.findall(f"{{{_SVG_NAMESPACE}}}rect")
    assert root.get("fill") is None


def test_image_contains_animated_icon_for_each_active_alert(
    hass: HomeAssistant,
):
    """The SVG includes an animated icon for each supported active warning."""
    alerts = [
        {"meteor": "Acumulació de pluja"},
        {"meteor": "Vent"},
        {"meteor": "Vent"},
        {"meteor": "Neu"},
    ]
    image = _create_image(hass, alerts)
    svg = image.image()
    root = ET.fromstring(svg)
    images = root.findall(f"{{{_SVG_NAMESPACE}}}image")
    weather_images = [
        image for image in images if image.attrib["data-role"] == "weather"
    ]
    warning_images = [
        image for image in images if image.attrib["data-role"] == "warning"
    ]
    embedded_svgs = [
        base64.b64decode(
            image.attrib["href"].removeprefix("data:image/svg+xml;base64,")
        )
        for image in weather_images
    ]
    embedded_badges = [
        base64.b64decode(
            image.attrib["href"].removeprefix("data:image/svg+xml;base64,")
        )
        for image in warning_images
    ]

    assert len(embedded_svgs) == len(alerts)
    assert len(embedded_badges) == len(alerts)
    assert root.attrib["height"] == "152"
    assert all(
        image.attrib["y"] == "12"
        for image in weather_images
    )
    assert all(
        warning.attrib["x"]
        == str(int(weather.attrib["x"]) + 128 - 36 - 16)
        and warning.attrib["y"] == str(int(weather.attrib["y"]) + 128 - 36 - 16 - 6)
        for weather, warning in zip(weather_images, warning_images, strict=True)
    )
    assert root.attrib["viewBox"] == "0 0 572 152"
    assert _embedded_icon_ids(svg) == [
        "raindrop",
        "wind",
        "wind",
        "extreme-snow",
    ]
    assert _embedded_icon_ids(svg, "warning") == ["Alert"] * len(alerts)
    warning_root = ET.fromstring(embedded_badges[0])
    warning_colors = {
        node.attrib["id"]: node.attrib["fill"]
        for node in warning_root.iter()
        if node.tag.endswith("path")
    }
    assert warning_colors == {
        "Exclamation": "#FFD740",
        "ExclamationMark": "#202939",
    }
    assert all(
        any(
            node.tag.rsplit("}", 1)[-1].startswith("animate")
            for node in ET.fromstring(embedded_svg).iter()
        )
        for embedded_svg in embedded_svgs
    )
    assert all(
        any(
            node.tag.rsplit("}", 1)[-1].startswith("animate")
            for node in ET.fromstring(embedded_badge).iter()
        )
        for embedded_badge in embedded_badges
    )
    assert root.get("fill") is None


def test_image_maps_every_supported_smp_meteor(hass: HomeAssistant):
    """Render a distinct Meteocons icon for every supported SMP warning type."""
    alerts = [
        {"meteor": "Acumulació de pluja"},
        {"meteor": "Intensitat de pluja"},
        {"meteor": "Vent"},
        {"meteor": "Calor"},
        {"meteor": "Fred"},
        {"meteor": "Estat de la mar"},
        {"meteor": "Neu"},
        {"meteor": "Calor nocturna"},
        {"meteor": "Temps violent"},
    ]

    image = _create_image(hass, alerts)

    assert _embedded_icon_ids(image.image()) == [
        "raindrop",
        "extreme-rain",
        "wind",
        "thermometer-sun",
        "thermometer-snow",
        "water-tide-high",
        "extreme-snow",
        "thermometer-moon",
        "thunderstorms-extreme",
    ]


def test_image_refreshes_its_url_only_when_alert_icons_change(
    hass: HomeAssistant,
):
    """Rotate the image token when the displayed alert icons change."""
    image = _create_image(hass, [{"meteor": "Vent"}])
    initial_token = image.access_tokens[-1]

    with patch.object(image, "async_write_ha_state") as write_state:
        image.coordinator.data = {
            "smp_alerts": [{"meteor": "Vent"}],
            "forecast": {"revision": 1},
        }
        image._handle_coordinator_update()
        assert image.access_tokens[-1] == initial_token

        image.coordinator.data = {"smp_alerts": [{"meteor": "Neu"}]}
        image._handle_coordinator_update()

    assert image.access_tokens[-1] != initial_token
    assert image._attr_image_last_updated is not None
    assert write_state.call_count == 2
