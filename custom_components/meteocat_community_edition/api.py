"""API Client for Meteocat."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
import json
import logging
from typing import Any

import aiohttp

from .const import (
    API_TIMEOUT,
    DEFAULT_API_BASE_URL,
    ENDPOINT_COMARQUES,
    ENDPOINT_FORECAST_HOURLY,
    ENDPOINT_FORECAST_MUNICIPAL,
    ENDPOINT_MUNICIPALITIES,
    ENDPOINT_QUOTES,
    ENDPOINT_XEMA_MEASUREMENTS,
    ENDPOINT_XEMA_STATIONS,
)

_LOGGER = logging.getLogger(__name__)

# Retry configuration
MAX_RETRIES = 3
RETRY_BACKOFF_FACTOR = 2  # Exponential backoff: 1s, 2s, 4s


class MeteocatAPIError(Exception):
    """Base exception for Meteocat API errors."""

    def __init__(
        self,
        message: str,
        *,
        retryable: bool = False,
        status_code: int | None = None,
    ) -> None:
        """Initialize an API error with retry metadata."""
        super().__init__(message)
        self.retryable = retryable
        self.status_code = status_code


class MeteocatAuthError(MeteocatAPIError):
    """Exception for authentication errors (401, 403)."""


class MeteocatAPI:
    """Class to interact with Meteocat API."""

    def __init__(
        self,
        api_key: str,
        session: aiohttp.ClientSession,
        base_url: str = DEFAULT_API_BASE_URL,
    ) -> None:
        """Initialize the API client."""
        self.api_key = api_key
        self.session = session
        self.base_url = base_url.rstrip("/")

    async def _request(
        self,
        method: str,
        endpoint: str,
        params: dict[str, Any] | None = None,
        retry_count: int = 0,
    ) -> dict[str, Any] | list[dict[str, Any]]:
        """Make a request to the Meteocat API with retry logic."""
        url = f"{self.base_url}{endpoint}"
        headers = {"x-api-key": self.api_key}
        
        _LOGGER.debug(
            "API request: %s %s (attempt %d/%d)",
            method,
            endpoint,
            retry_count + 1,
            MAX_RETRIES,
        )

        try:
            async with asyncio.timeout(API_TIMEOUT):
                async with self.session.request(
                    method, url, headers=headers, params=params
                ) as response:
                    _LOGGER.debug("API Response status: %s for %s", response.status, url)
                    
                    # Handle authentication errors (don't retry)
                    if response.status in (401, 403):
                        _LOGGER.error(
                            "Authentication error %s for %s - API key may be invalid or expired. "
                            "Key length: %d, URL: %s",
                            response.status,
                            endpoint,
                            len(self.api_key),
                            url
                        )
                        raise MeteocatAuthError(
                            f"Authentication failed with status {response.status}. "
                            "Please check your API key."
                        )
                    
                    # Handle rate limiting (429) - retry with backoff
                    if response.status == 429:
                        if retry_count < MAX_RETRIES:
                            retry_after_header = response.headers.get("Retry-After")
                            retry_after = RETRY_BACKOFF_FACTOR**retry_count
                            if retry_after_header:
                                try:
                                    retry_after = max(0, int(retry_after_header))
                                except ValueError:
                                    try:
                                        retry_at = parsedate_to_datetime(
                                            retry_after_header
                                        )
                                        if retry_at.tzinfo is None:
                                            retry_at = retry_at.replace(
                                                tzinfo=timezone.utc
                                            )
                                        retry_after = max(
                                            0,
                                            int(
                                                (
                                                    retry_at
                                                    - datetime.now(timezone.utc)
                                                ).total_seconds()
                                            ),
                                        )
                                    except (TypeError, ValueError, OverflowError):
                                        retry_after = RETRY_BACKOFF_FACTOR**retry_count
                            _LOGGER.warning(
                                "Rate limited (429) for %s. Retrying after %d seconds (attempt %d/%d)",
                                endpoint, retry_after, retry_count + 1, MAX_RETRIES
                            )
                            await asyncio.sleep(retry_after)
                            return await self._request(method, endpoint, params, retry_count + 1)
                        raise MeteocatAPIError(
                            f"Rate limit exceeded for {endpoint} after {MAX_RETRIES} retries",
                            retryable=True,
                            status_code=429,
                        )
                    
                    response.raise_for_status()
                    
                    # Read raw bytes and decode with proper encoding handling
                    raw_data = await response.read()
                    try:
                        # Try strict UTF-8 decoding first
                        text = raw_data.decode('utf-8')
                    except UnicodeDecodeError:
                        # Fallback: try ISO-8859-1 (Latin-1) which is common for Catalan text
                        try:
                            text = raw_data.decode('iso-8859-1')
                            _LOGGER.warning("Decoded response from %s as ISO-8859-1", url)
                        except UnicodeDecodeError:
                            # Last resort: replace invalid UTF-8 sequences
                            _LOGGER.warning("Invalid UTF-8 in response from %s, using replacement characters", url)
                            text = raw_data.decode('utf-8', errors='replace')
                    
                    return json.loads(text)
                    
        except MeteocatAuthError:
            # Re-raise auth errors without retry
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            status_code = (
                err.status if isinstance(err, aiohttp.ClientResponseError) else None
            )
            if status_code is not None and status_code < 500:
                raise MeteocatAPIError(
                    f"HTTP {status_code} returned by Meteocat API for {endpoint}",
                    status_code=status_code,
                ) from err

            # Retry on network errors with exponential backoff
            if retry_count < MAX_RETRIES:
                backoff_time = RETRY_BACKOFF_FACTOR ** retry_count
                _LOGGER.warning(
                    "Request failed for %s: %s. Retrying in %d seconds (attempt %d/%d)",
                    endpoint, err, backoff_time, retry_count + 1, MAX_RETRIES
                )
                await asyncio.sleep(backoff_time)
                return await self._request(method, endpoint, params, retry_count + 1)
            
            # Max retries exceeded
            error_msg = f"Timeout connecting to Meteocat API" if isinstance(err, asyncio.TimeoutError) else f"Error connecting to Meteocat API: {err}"
            _LOGGER.error("%s after %d retries", error_msg, MAX_RETRIES)
            raise MeteocatAPIError(
                error_msg,
                retryable=True,
                status_code=status_code,
            ) from err

    async def get_comarques(self) -> list[dict[str, Any]]:
        """Get list of comarques (counties)."""
        _LOGGER.debug("Fetching comarques list")
        return await self._request("GET", ENDPOINT_COMARQUES)

    async def get_stations(self) -> list[dict[str, Any]]:
        """Get list of all weather stations."""
        _LOGGER.debug("Fetching stations list")
        return await self._request("GET", ENDPOINT_XEMA_STATIONS)

    async def get_stations_by_comarca(self, comarca_code: str) -> list[dict[str, Any]]:
        """Get weather stations filtered by comarca."""
        all_stations = await self.get_stations()
        # Filter stations by comarca code
        return [
            station
            for station in all_stations
            if station.get("comarca", {}).get("codi") == comarca_code
        ]

    async def get_station_measurements(
        self, station_code: str
    ) -> dict[str, Any]:
        """Get current measurements for a station."""
        _LOGGER.debug("Fetching measurements for station %s", station_code)
        # API requires date: /xema/v1/estacions/mesurades/{codi}/{any}/{mes}/{dia}
        now = datetime.now()
        endpoint = f"/xema/v1/estacions/mesurades/{station_code}/{now.year}/{now.month:02d}/{now.day:02d}"
        return await self._request("GET", endpoint)

    async def get_municipalities(self) -> list[dict[str, Any]]:
        """Get list of municipalities."""
        _LOGGER.debug("Fetching municipalities list")
        return await self._request("GET", ENDPOINT_MUNICIPALITIES)

    async def get_municipal_forecast(
        self, municipality_code: str
    ) -> dict[str, Any]:
        """Get municipal forecast (daily 8 days)."""
        _LOGGER.debug("Fetching municipal forecast for %s", municipality_code)
        endpoint = f"{ENDPOINT_FORECAST_MUNICIPAL}/{municipality_code}"
        return await self._request("GET", endpoint)

    async def get_hourly_forecast(
        self, municipality_code: str
    ) -> dict[str, Any]:
        """Get hourly forecast (72 hours)."""
        _LOGGER.debug("Fetching hourly forecast for %s", municipality_code)
        endpoint = f"{ENDPOINT_FORECAST_HOURLY}/{municipality_code}"
        return await self._request("GET", endpoint)

    async def get_quotes(self) -> dict[str, Any]:
        """Get API quota usage information."""
        _LOGGER.debug("Fetching API quota information")
        return await self._request("GET", ENDPOINT_QUOTES)

    async def find_municipality_for_station(
        self, station: dict[str, Any]
    ) -> str | None:
        """Find a municipality code from a station's name and comarca."""
        try:
            municipalities = await self.get_municipalities()

            station_name = station.get("nom", "")
            station_name = station_name.strip().lower() if isinstance(station_name, str) else ""
            if station_name:
                name_matches = [
                    municipality
                    for municipality in municipalities
                    if isinstance(municipality.get("nom"), str)
                    and municipality["nom"].strip()
                    and (
                        municipality["nom"].strip().lower() in station_name
                        or station_name in municipality["nom"].strip().lower()
                    )
                ]
                if len(name_matches) == 1:
                    return name_matches[0].get("codi")
            
            # Use comarca only when it uniquely identifies a municipality.
            comarca_code = station.get("comarca", {}).get("codi")
            comarca_matches = [
                municipality
                for municipality in municipalities
                if municipality.get("comarca", {}).get("codi") == comarca_code
            ]
            if len(comarca_matches) == 1:
                return comarca_matches[0].get("codi")
            
            _LOGGER.warning(
                "Could not uniquely find municipality for station %s",
                station.get("codi"),
            )
            return None
            
        except MeteocatAPIError as err:
            _LOGGER.error("Error finding municipality for station: %s", err)
            return None
