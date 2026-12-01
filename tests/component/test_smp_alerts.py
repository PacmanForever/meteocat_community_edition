"""Tests for daily SMP alert updates."""
import asyncio
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.util import dt as dt_util

from custom_components.meteocat_community_edition.const import (
    CONF_API_KEY,
    CONF_COMARCA_CODE,
    CONF_ENABLE_SMP_ALERTS,
    CONF_MODE,
    MODE_LOCAL,
)
from custom_components.meteocat_community_edition.coordinator import (
    MeteocatCoordinator,
    filter_smp_warnings,
)
from custom_components.meteocat_community_edition.api import MeteocatAPI
from custom_components.meteocat_community_edition.api import MeteocatAPIError


@pytest.fixture
def coordinator():
    """Create a local-mode coordinator for SMP alert tests."""
    hass = MagicMock()
    hass.data = {}
    hass.bus = MagicMock()
    entry = MagicMock()
    entry.data = {
        CONF_API_KEY: "test-key",
        CONF_COMARCA_CODE: "31",
        CONF_ENABLE_SMP_ALERTS: True,
        CONF_MODE: MODE_LOCAL,
    }
    entry.options = {}
    entry.entry_id = "test-smp-entry"

    with patch(
        "custom_components.meteocat_community_edition.coordinator.async_get_clientsession"
    ):
        instance = MeteocatCoordinator(hass, entry)
    instance.api = MagicMock()
    instance.api.get_smp_open_episodes = AsyncMock(return_value=[])
    instance.station_rule_manager = MagicMock()
    instance.async_save_smp_state = AsyncMock()
    return instance


def test_filter_smp_warnings_keeps_only_current_comarca_warnings():
    """Only active, in-period warnings affecting the configured comarca remain."""
    now = datetime(2026, 11, 30, 7, tzinfo=timezone.utc)
    episodes = [
        {
            "estat": {"nom": "Obert"},
            "meteor": {"nom": "Vent"},
            "avisos": [
                {
                    "tipus": "Avís",
                    "estat": "Vigent",
                    "dataInici": "2026-11-30T06:00Z",
                    "dataFi": "2026-11-30T08:00Z",
                    "evolucions": [
                        {
                            "periodes": [
                                {
                                    "nom": "06-12",
                                    "afectacions": [
                                        {"idComarca": 31, "perill": 3},
                                        {"idComarca": 2, "perill": 2},
                                    ],
                                }
                            ]
                        }
                    ],
                },
                {
                    "tipus": "Preavís",
                    "estat": "Vigent",
                    "evolucions": [{"afectacions": [{"idComarca": 31}]}],
                },
                {
                    "tipus": "Avís",
                    "estat": "Vigent",
                    "dataInici": "2026-11-30T08:00Z",
                    "dataFi": "2026-11-30T09:00Z",
                    "evolucions": [{"afectacions": [{"idComarca": 31}]}],
                },
            ],
        },
        {
            "estat": {"nom": "Finalitzat"},
            "meteor": {"nom": "Neu"},
            "avisos": [{"tipus": "Avís", "estat": "Vigent"}],
        },
    ]

    result = filter_smp_warnings(episodes, "31", now)

    assert len(result) == 1
    assert result[0]["meteor"] == "Vent"
    affectations = result[0]["evolucions"][0]["periodes"][0]["afectacions"]
    assert affectations == [{"idComarca": 31, "perill": 3}]


@pytest.mark.asyncio
async def test_alert_refresh_updates_quotes_without_refreshing_forecasts(coordinator):
    """The alert refresh updates quotas but does not refresh forecast data."""
    coordinator.api.get_smp_open_episodes.return_value = []
    quotes = {
        "plans": [
            {"nom": "Predicció_100", "consultesRestants": 99},
            {"nom": "Quota", "consultesRestants": 49},
        ]
    }
    coordinator.api.get_quotes = AsyncMock(return_value=quotes)
    with patch.object(coordinator, "async_set_updated_data") as set_updated_data:
        await coordinator.async_refresh_alerts()

    coordinator.api.get_smp_open_episodes.assert_awaited_once_with()
    coordinator.api.get_municipal_forecast.assert_not_called()
    coordinator.api.get_hourly_forecast.assert_not_called()
    coordinator.api.get_quotes.assert_awaited_once_with()
    updated_data = set_updated_data.call_args.args[0]
    assert updated_data["smp_alerts"] == []
    assert updated_data["smp_alerts_error"] is None
    assert updated_data["quotes"] == quotes
    assert updated_data["quotes_updated_at"] is not None
    assert updated_data["quotes_error"] is None
    assert coordinator.last_alert_update is not None
    coordinator.async_save_smp_state.assert_awaited_once_with([])

    coordinator.data = updated_data
    with patch.object(coordinator, "async_set_updated_data") as set_updated_data:
        await coordinator.async_refresh_alerts()
    second_update = set_updated_data.call_args.args[0]
    assert second_update["quotes"] == quotes


@pytest.mark.asyncio
async def test_startup_fetches_alerts_when_no_restored_state_exists(coordinator):
    """Startup queries SMP when there is no persisted alert result."""
    coordinator.api.get_smp_open_episodes.return_value = []
    coordinator.api.get_quotes = AsyncMock(return_value={"plans": []})
    with patch.object(coordinator, "async_set_updated_data") as set_updated_data:
        await coordinator.async_ensure_smp_alerts_initialized()

    coordinator.api.get_smp_open_episodes.assert_awaited_once_with()
    coordinator.api.get_quotes.assert_awaited_once_with()
    assert set_updated_data.call_args.args[0]["smp_alerts"] == []


@pytest.mark.asyncio
async def test_startup_reuses_restored_alert_state(coordinator):
    """Startup does not repeat the SMP request when restored alerts exist."""
    coordinator.data = {"smp_alerts": []}

    await coordinator.async_ensure_smp_alerts_initialized()

    coordinator.api.get_smp_open_episodes.assert_not_awaited()


@pytest.mark.asyncio
async def test_alert_refresh_keeps_alerts_when_quote_refresh_fails(
    coordinator, caplog
):
    """A quote API failure does not discard successfully refreshed alerts."""
    coordinator.api.get_smp_open_episodes.return_value = []
    coordinator.api.get_quotes = AsyncMock(
        side_effect=MeteocatAPIError("Quota request failed")
    )
    existing_quotes = {"plans": [{"remaining": 10}]}
    coordinator.data = {"quotes": existing_quotes}
    with patch.object(coordinator, "async_set_updated_data") as set_updated_data:
        await coordinator.async_refresh_alerts()

    updated_data = set_updated_data.call_args.args[0]
    assert updated_data["smp_alerts"] == []
    assert updated_data["quotes"] == existing_quotes
    assert "Error fetching quotes after SMP alert refresh" in caplog.text


@pytest.mark.asyncio
async def test_alert_refresh_failure_does_not_report_no_warnings(coordinator):
    """A failed alert query remains distinguishable from an empty result."""
    coordinator.api.get_smp_open_episodes.side_effect = MeteocatAPIError(
        "SMP request failed"
    )
    quotes = {
        "plans": [
            {"nom": "Predicció_100", "consultesRestants": 99},
            {"nom": "Quota", "consultesRestants": 49},
        ]
    }
    coordinator.api.get_quotes = AsyncMock(return_value=quotes)
    with patch.object(coordinator, "async_set_updated_data") as set_updated_data:
        await coordinator.async_refresh_alerts()

    coordinator.api.get_quotes.assert_awaited_once_with()
    updated_data = set_updated_data.call_args.args[0]
    assert "smp_alerts" not in updated_data
    assert updated_data["smp_alerts_error"] == "SMP request failed"
    assert updated_data["quotes"] == quotes


@pytest.mark.asyncio
async def test_alert_refresh_preserves_data_updated_during_request(coordinator):
    """Alert refresh merges into the latest coordinator data after its API call."""
    request_started = asyncio.Event()
    release_request = asyncio.Event()

    async def get_smp_open_episodes():
        request_started.set()
        await release_request.wait()
        return []

    coordinator.api.get_smp_open_episodes = AsyncMock(
        side_effect=get_smp_open_episodes
    )
    coordinator.api.get_quotes = AsyncMock(return_value={"plans": []})
    coordinator.data = {"forecast": {"revision": "before-alert-request"}}
    coordinator.async_set_updated_data = lambda data: setattr(
        coordinator, "data", data
    )

    refresh = asyncio.create_task(coordinator.async_refresh_alerts())
    await request_started.wait()
    coordinator.data = {"forecast": {"revision": "updated-during-request"}}
    release_request.set()
    await refresh

    assert coordinator.data["forecast"] == {
        "revision": "updated-during-request"
    }
    assert coordinator.data["smp_alerts"] == []


@pytest.mark.asyncio
async def test_smp_state_restores_last_alert_timestamp(coordinator):
    """Cached current SMP alerts and timestamp survive a coordinator restart."""
    now = datetime(2026, 11, 30, 7, tzinfo=timezone.utc)
    episodes = [
        {
            "estat": {"nom": "Obert"},
            "meteor": {"nom": "Vent"},
            "avisos": [
                {
                    "tipus": "Avís",
                    "estat": "Vigent",
                    "dataInici": "2026-11-30T06:00Z",
                    "dataFi": "2026-11-30T08:00Z",
                    "evolucions": [
                        {"afectacions": [{"idComarca": 31, "perill": 3}]}
                    ],
                }
            ],
        }
    ]
    coordinator._smp_state_store = MagicMock()
    coordinator._smp_state_store.async_load = AsyncMock(
        return_value={
            "last_alert_update": "2026-11-30T07:00:00+00:00",
            "comarca_code": "31",
            "episodes": episodes,
        }
    )
    coordinator.data = {"forecast": {"cached": True}}

    with patch(
        "custom_components.meteocat_community_edition.coordinator.dt_util.utcnow",
        return_value=now,
    ):
        await coordinator.async_load_smp_state()

    assert coordinator.last_alert_update == datetime(
        2026, 11, 30, 7, tzinfo=timezone.utc
    )
    assert coordinator.data["forecast"] == {"cached": True}
    assert coordinator.data["smp_alerts"][0]["meteor"] == "Vent"
    assert coordinator.data["smp_alerts_updated_at"] == "2026-11-30T07:00:00+00:00"


@pytest.mark.asyncio
async def test_smp_alert_refresh_survives_coordinator_restart(hass):
    """Persist a successful alert refresh and restore it through HA storage."""
    now = dt_util.utcnow()
    episodes = [
        {
            "estat": {"nom": "Obert"},
            "meteor": {"nom": "Vent"},
            "avisos": [
                {
                    "tipus": "Avís",
                    "estat": "Vigent",
                    "dataInici": (now - timedelta(hours=1)).isoformat(),
                    "dataFi": (now + timedelta(hours=1)).isoformat(),
                    "evolucions": [
                        {
                            "periodes": [
                                {
                                    "nom": "06-12",
                                    "afectacions": [
                                        {"idComarca": 31, "perill": 3}
                                    ],
                                }
                            ]
                        }
                    ],
                }
            ],
        }
    ]
    entry = MagicMock()
    entry.data = {
        CONF_API_KEY: "test-key",
        CONF_COMARCA_CODE: "31",
        CONF_ENABLE_SMP_ALERTS: True,
        CONF_MODE: MODE_LOCAL,
    }
    entry.options = {}
    entry.entry_id = "persistent-smp-entry"

    with patch(
        "custom_components.meteocat_community_edition.coordinator.async_get_clientsession"
    ):
        coordinator = MeteocatCoordinator(hass, entry)
    coordinator.api.get_smp_open_episodes = AsyncMock(return_value=episodes)
    coordinator.api.get_quotes = AsyncMock(return_value={"plans": []})
    with patch.object(coordinator, "async_set_updated_data"):
        await coordinator.async_refresh_alerts()

    with patch(
        "custom_components.meteocat_community_edition.coordinator.async_get_clientsession"
    ):
        restarted_coordinator = MeteocatCoordinator(hass, entry)
    await restarted_coordinator.async_load_smp_state()

    assert restarted_coordinator.data["smp_alerts"][0]["meteor"] == "Vent"
    assert restarted_coordinator.data["smp_alerts_updated_at"] == (
        coordinator.last_alert_update.isoformat()
    )

    restarted_coordinator.api.get_quotes = AsyncMock(return_value={"plans": []})
    restarted_coordinator._fire_events = MagicMock()
    refreshed_data = await restarted_coordinator._async_update_data()

    assert refreshed_data["smp_alerts"][0]["meteor"] == "Vent"


def test_alert_scheduler_targets_next_local_seven_am(coordinator):
    """The alert scheduler runs once daily at 07:00 local time."""
    local_now = dt_util.as_local(
        datetime(2026, 11, 30, 12, tzinfo=timezone.utc)
    ).replace(hour=6, minute=30, second=0, microsecond=0)
    expected_local = local_now.replace(hour=7, minute=0, second=0, microsecond=0)

    with (
        patch(
            "custom_components.meteocat_community_edition.coordinator.dt_util.now",
            return_value=local_now,
        ),
        patch(
            "custom_components.meteocat_community_edition.coordinator.async_track_point_in_utc_time"
        ) as track_time,
    ):
        coordinator._schedule_next_alert_update()

    assert track_time.call_count == 1
    assert track_time.call_args.args[2] == dt_util.as_utc(expected_local)


@pytest.mark.asyncio
async def test_alert_updates_are_disabled_without_opt_in(coordinator):
    """No alert polling or false no-warning state is produced when disabled."""
    coordinator.enable_smp_alerts = False

    with patch(
        "custom_components.meteocat_community_edition.coordinator.async_track_point_in_utc_time"
    ) as track_time:
        coordinator._schedule_next_alert_update()

    assert coordinator.next_alert_update is None
    track_time.assert_not_called()
    await coordinator.async_refresh_alerts()
    coordinator.api.get_smp_open_episodes.assert_not_called()


@pytest.mark.asyncio
async def test_manual_alert_refresh_can_run_without_daily_opt_in(coordinator):
    """An explicit manual request works even when daily alert polling is disabled."""
    coordinator.enable_smp_alerts = False
    coordinator.api.get_smp_open_episodes = AsyncMock(return_value=[])
    quotes = {"plans": [{"nom": "Predicció", "consultesRestants": 99}]}
    coordinator.api.get_quotes = AsyncMock(return_value=quotes)
    coordinator.async_set_updated_data = MagicMock()

    await coordinator.async_refresh_alerts(force=True)

    coordinator.api.get_smp_open_episodes.assert_awaited_once_with()
    coordinator.api.get_quotes.assert_awaited_once_with()
    updated_data = coordinator.async_set_updated_data.call_args.args[0]
    assert updated_data["smp_alerts"] == []
    assert updated_data["quotes"] == quotes


@pytest.mark.asyncio
async def test_smp_api_method_uses_open_episodes_endpoint():
    """The SMP client uses the documented current open-episodes endpoint."""
    session = MagicMock()
    api = MeteocatAPI("test-key", session)

    with patch.object(api, "_request", new_callable=AsyncMock, return_value=[]) as request:
        assert await api.get_smp_open_episodes() == []

    request.assert_awaited_once_with(
        "GET",
        "/pronostic/v1/smp/episodis-oberts",
        max_retries=0,
    )


@pytest.mark.asyncio
async def test_smp_api_method_rejects_non_episode_response():
    """Malformed response shapes are surfaced as API errors."""
    api = MeteocatAPI("test-key", MagicMock())

    with (
        patch.object(
            api, "_request", new_callable=AsyncMock, return_value={"avisos": []}
        ),
        pytest.raises(MeteocatAPIError, match="Invalid response"),
    ):
        await api.get_smp_open_episodes()
