# Meteocat (Community Edition)

[![hacs][hacsbadge]][hacs]
[![Version](https://img.shields.io/github/v/tag/PacmanForever/meteocat_community_edition?label=version)](https://github.com/PacmanForever/meteocat_community_edition/tags)
[![License](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
![Coverage](https://img.shields.io/badge/coverage-95%25-brightgreen)

[![Unit Tests](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/tests_unit.yml/badge.svg?branch=main)](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/tests_unit.yml)
[![Component Tests](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/tests_component.yml/badge.svg?branch=main)](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/tests_component.yml)
[![Validate HACS](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/validate_hacs.yml/badge.svg?branch=main)](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/validate_hacs.yml)
[![Validate Hassfest](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/validate_hassfest.yml/badge.svg?branch=main)](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/validate_hassfest.yml)
[![Home Assistant tested](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2FPacmanForever%2Fmeteocat_community_edition%2Fmain%2Fdocs%2Fhome_assistant_compatibility.json&query=%24.tested_version&suffix=%20tested&label=home%20assistant&color=blue)](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/daily_compatibility.yml)
[![Daily HA compatibility](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/daily_compatibility.yml/badge.svg?branch=main)](https://github.com/PacmanForever/meteocat_community_edition/actions/workflows/daily_compatibility.yml)


**Languages**: [Català](README.md) | **English** | [Español](README.es.md)

**Community-created** and **unofficial** integration for Home Assistant of the Meteorological Service of Catalonia (Meteocat).

> 📢 **Community Integration**
>
> This is a **community-created**, **free** and **open-source** integration. It is not affiliated with, sponsored by, or approved by the Meteorological Service of Catalonia.
>
> ✅ **Legal and Official API Usage**: Uses the [**official Meteocat API**](https://apidocs.meteocat.gencat.cat/) in a completely legal manner, following its terms of use.
>
> 🎯 **Purpose**: Simplify Home Assistant integration without needing to understand the internal workings of the API. It has no commercial purpose and seeks no economic benefit.

> [!IMPORTANT]
> **Registration required at the Meteocat API** to obtain an API key:
> - 🆓 **Citizen plan** (free)
> - 💼 **Business plan** (paid)
>
> Register at: https://apidocs.meteocat.gencat.cat/

## Features

- 🌡️ **Updated weather data** from Meteocat stations
- 📊 **Hourly forecasts** (72 hours) and **daily forecasts** (8 days)
- 📈 **API quota sensors** to monitor usage
- 🖼️ **Active alerts**: Animated transparent SVG image with one icon for each active warning
- 🏢 **Multiple stations** configurable
- 🏙️ **Local Station Mode** to combine local data with official forecasts
- 🌍 Translations in **Catalan**, **Spanish**, and **English**

## Installation

### Marketplace (formerly HACS)

1. In Home Assistant 2026.11 or newer, go to **Settings** > **Marketplace**.
2. Search the catalog for **Meteocat** and select **Install**.
3. Complete the setup flow that opens. If you close it, go to **Settings** > **Devices & services** > **Add integration** and search for **Meteocat**.

On Home Assistant 2026.10 and older, search for **Meteocat** in HACS.

### Manual

1. Download the `custom_components/meteocat_community_edition` folder
2. Copy it to `<config>/custom_components/meteocat_community_edition`
3. Restart Home Assistant

## Configuration

### Screenshots

The following screens use synthetic demo data.

![Selecting the Meteocat or local station hub in the setup flow](docs/images/setup-mode.png)

*Choose between Meteocat station measurements and local measurements with Meteocat forecasts.*

![Update schedule and forecast options with the API quota warning](docs/images/setup-update-schedule.png)

*Configure update times and enable daily and hourly forecasts.*

![Home Assistant weather card showing the current condition and five-day forecast](docs/images/weather-forecast.png)

*View current conditions and the daily forecast.*

### New in the configuration flow

- **Weather condition mapping step**: In local mode, after selecting sensors, a screen appears to define how the weather condition (icon) of the Weather entity is mapped.
    - You can choose between:
        - **Automatic (Meteocat)**: The condition value is taken directly from the official Meteocat forecast.
        - **Custom**: You can manually define a mapping between your local sensor values and the conditions supported by Home Assistant (example: `{ "0": "clear-night", "1": "sunny", "2": "cloudy", "3": "rainy" }`).
    - This screen is fully translated to Catalan, Spanish, and English.

- **Mapping example**: An example mapping is provided on the screen to make configuration easier.

### Station threshold automations

Each station can have automations that monitor a parameter threshold and run one or more Home Assistant actions when the trigger condition is met. When opening station options, choose **Configure station** or **Manage automations**. These are separate flows, and each saves and closes independently. Reopen station options to use the other one.

1. Open the station options and choose **Manage automations**.
2. Select **Add an automation**, choose a parameter, a comparison (`>`, `>=`, `<`, or `<=`), and a threshold.
3. Set **Minimum interval between runs (hours)**. `0` disables the interval, while a positive value limits how often the automation can run after its first trigger.
4. Configure one or more actions with Home Assistant's action selector, then save the automation.
5. Select **Save and finish** when you are done. The options flow closes after saving.

The trigger activates when its condition changes from **false to true**. For example, `temperature > 25` activates when the value changes from 25 or lower to above 25. The minimum interval suppresses repeated runs when the value oscillates around the threshold. During the interval, new crossings are ignored. After it expires, the condition must become false and cross to true again. Set the interval to `0` to run on every crossing. The first valid reading after Home Assistant starts or reloads only initializes the trigger. For local stations, triggers are evaluated when the selected sensor state changes. For Meteocat stations, they are evaluated after new measurements are successfully retrieved, not during forecast-only updates. Thresholds use the source's numeric value without unit conversion. Each automation requires at least one action, and no separate Home Assistant automation is needed.

## Entities

- **Update buttons**: The "Refresh Measurements" and "Refresh Forecast" buttons now always show an icon.
- **Calculated condition binary sensors**: Freezing (temperature ≤ 0 °C), Raining (rain intensity > 0), Windy (wind speed > 0), and Muggy (UTCI > 25 °C). Each is created only when its required inputs are available.
- **Device Diagnostics group**: Shows comarca, municipality, coordinates, configured update times, and whether daily/hourly forecasts are enabled. Daily/hourly forecast sensors appear with regular sensors; forecast data is exposed in the `forecast_ha` attribute when available.
- **Active alerts image**: Displays one animated icon with a yellow warning badge for each active warning, in a single row and without additional API requests.

### SMP warnings and icons

Each icon below links directly to its local Meteocons SVG. The image overlays the yellow warning badge <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/warning-badge.svg" width="24" alt="Yellow warning badge">.

| # | SMP warning type | Final icon | Meteocons SVG |
|---|---|---|---|
| 1 | Rain accumulation | <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/raindrop.svg" width="48" alt="Raindrop"> | `raindrop` |
| 2 | Rain intensity | <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/extreme-rain.svg" width="48" alt="Heavy rain"> | `extreme-rain` |
| 3 | Wind | <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/wind.svg" width="48" alt="Wind"> | `wind` |
| 4 | Heat | <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/thermometer-sun.svg" width="48" alt="Heat"> | `thermometer-sun` |
| 5 | Cold | <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/thermometer-snow.svg" width="48" alt="Cold"> | `thermometer-snow` |
| 6 | Sea state | <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/water-tide-high.svg" width="48" alt="Sea state"> | `water-tide-high` |
| 7 | Snow | <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/extreme-snow.svg" width="48" alt="Heavy snow"> | `extreme-snow` |
| 8 | Night heat | <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/thermometer-moon.svg" width="48" alt="Night heat"> | `thermometer-moon` |
| 9 | Severe weather | <img src="custom_components/meteocat_community_edition/alert_icons/meteocons/line/thunderstorms-extreme.svg" width="48" alt="Severe weather"> | `thunderstorms-extreme` |

## Advanced options

- **API URL**: When you set a test API URL, the integration uses that URL for all requests, never the real one unless configured.

## Translations

- All screens, including the new mapping step, are translated to Catalan, Spanish, and English.

## Versioning

- The current manifest version is `1.2.151` and matches the latest git tag.

## Tests

- The logic for the mapping screen, configuration, buttons, and API management is covered by automated tests.

### Get an API Key

1. Register at [https://apidocs.meteocat.gencat.cat/](https://apidocs.meteocat.gencat.cat/)
2. Follow the [registration process](https://apidocs.meteocat.gencat.cat/documentacio/proces-de-registre/)
3. You will receive a unique API key

### Add a station or municipality

#### Station Mode (with real-time data)

1. In Home Assistant, go to **Settings** → **Devices & Services**
2. Click **Add Integration**
3. Search for **Meteocat (Community Edition)**
4. Enter your **API key**
5. Select **"Meteocat stations"** and add a station.
6. Select the **region**
7. Select the **weather station**
8. Configure **update times** (default 06:00 and 14:00)

This will create:
- **Weather Entity** with current station data and forecasts
- **API Quota sensors**
- **Update time sensors** configured

#### Local Station Mode (Local measurements and Meteocat forecast)

> ⚠️ **Important:** This mode is designed **exclusively** for users who have a **local weather station** (Davis, Netatmo, Ecowitt, etc.) and want to complement it with **official hourly and daily forecasts** from Meteocat. If you do not have any local weather station in Home Assistant, use the **Station Mode** which will provide you with both monitoring data and forecasts.

1. In Home Assistant, go to **Settings** → **Devices & Services**
2. Click **Add Integration**
3. Search for **Meteocat (Community Edition)**
4. Enter your **API key**
5. Select **"municipal forecasts"**
6. Select the **region**
7. Select the **municipality**
8. Configure **update times** (default 06:00 and 14:00)

This will create:
- **Hourly forecast sensor** (72h in attributes)
- **Daily forecast sensor** (8 days in attributes)
- **API Quota sensors**
- **Update time sensors** configured

> **Note:** Local Station Mode is ideal if you have a local weather station and only want to add official Meteocat forecasts.

**You can configure multiple stations and municipalities** (with different API keys to increase limits).

### Advanced Options

To configure a custom endpoint or modify update times:

1. Go to **Settings** → **Devices & Services**
2. Find **Meteocat (Community Edition)**
3. Click the 3 dots → **Options**
4. Modify:
   - **API Base URL** (leave empty for production)
   - **Update times** (24h format: HH:MM)

### Weather Condition Mapping Configuration (Local Station Mode)

In **Local Station Mode**, you can customize how the **weather condition** (the icon shown in the weather card) of the `weather` entity is determined.

#### Available Mapping Types

1. **Automatic (Meteocat)** *(default)*
   - The condition is taken directly from the official Meteocat forecast
   - Requires no additional configuration
   - Always shows a valid condition based on official data

2. **Custom**
   - Define your own mapping between your local sensor values and Home Assistant conditions
   - Useful when you have sensors reporting numeric values (0, 1, 2...) representing conditions
   - Allows integrating custom sensors (ESPHome, etc.) with custom logic

#### How to Configure Custom Mapping

##### Initial Configuration (during creation)

When configuring a new local station:

1. Select **"Municipality Forecast"**
2. Select **county** (comarca) and **municipality**
3. On the **"Weather Condition Mapping Type"** screen, select **"Custom"**
4. **Select the sensor** containing the condition value (required)
5. **Configure the mapping** for each condition:
   - A form will appear with all weather conditions supported by Home Assistant (Sunny, Cloudy, Rainy, etc.).
   - For each condition, enter the value (or values) your sensor returns when that condition occurs.
   - If your sensor returns multiple values for the same condition, separate them with commas (example: `1, 2` or `sunny, clear`).
   - Fields can be left empty if your sensor does not support certain conditions.

> ℹ️ Available conditions correspond to [Home Assistant standard values](https://developers.home-assistant.io/docs/core/entity/weather/#weather-conditions).

##### Editing Existing Mapping

To modify the mapping of an already configured station:

1. Go to **Settings** → **Devices & Services**
2. Find your **Meteocat (Community Edition)** integration
3. Click the 3 dots → **Options**
4. Under **"Weather Condition Mapping Type"**, switch between **"Meteocat"** or **"Custom"**
5. If you select **"Custom"**, the mapping configuration screen will appear
6. Modify the **sensor** and/or **mapping** as needed

> **💡 Tip**: When editing an existing mapping, the workflow ends directly without going back to sensor selection, as everything is already configured.

#### Custom Mapping Format

On the configuration screen, a form with a field for each Home Assistant supported weather condition will appear.

- **Fields**: Each field corresponds to a condition (e.g., sunny, rainy, etc.).
- **Values**: Enter the numeric value (or text) your local sensor sends for that condition.
- **Multiple Values**: If your sensor sends different values for the same condition, separate them with commas (e.g., `1, 2`).
- **Empty Values**: Leave the field empty if your sensor does not support that condition.

**Configuration Example**:
If your sensor returns `0` for "Clear (night)" and `1` for "Sunny":
- **clear-night** field: `0`
- **sunny** field: `1`
- **partlycloudy** field: `2`
- **cloudy** field: `3`
- **rainy** field: `4`
- ...

#### Behavior When Condition Cannot Be Determined

If the sensor value has no correspondence in the mapping, or if there is an error:

- **The weather card shows**: "unknown" with a generic icon (black and white)
- **This is correct behavior** and indicates that the mapping configuration needs review
- **No colored icon is shown** to avoid displaying incorrect information

#### Switching Between Mapping Types

You can freely switch between **"Meteocat"** and **"Custom"** at any time:

- **From Meteocat to Custom**: The mapping configuration screen appears
- **From Custom to Meteocat**: Custom mapping data is removed and behavior reverts to default

## Entities

### Meteocat Station Mode (Meteocat measurements and forecast)

For each configured station, these entities are created:

#### Weather Entity
- `weather.{station}_{code}`: Main entity with current data and forecasts
- Example: `weather.Barcelona_ym`

#### Precipitation Sensor
- **Daily precipitation**: Accumulated daily precipitation (mm) (If available at the station)
- Entity ID: `sensor.{station}_{code}_precipitation`

#### UTCI Sensor (Heat Index)
- **UTCI Temperature**: Calculates thermal sensation based on temp, humidity, and wind (if available on station).
- Entity ID: `sensor.{station}_{code}_utci_index`
- **Thermal Stress**: Text and icon indicating the heat/cold stress level based on UTCI.
- Entity ID: `sensor.{station}_{code}_utci_literal`

#### Beaufort Sensors (New v1.2.82)
- **Beaufort Index**: Number (0-17) indicating wind force.
- Entity ID: `sensor.{station}_{code}_beaufort_index`
- **Beaufort Description**: Descriptive text of the wind force.
- Entity ID: `sensor.{station}_{code}_beaufort_description`
- *Note: Only appears if the station has wind data.*

#### Quota Sensors
- **Available Requests Forecast**: Remaining requests for Forecast plan
- **Available Requests XEMA**: Remaining requests for XEMA plan
- Entity IDs: `sensor.{station}_{code}_quota_disponible_{plan}`
- Example: `sensor.Barcelona_ym_quota_disponible_prediccio`
- Attributes: total limit, used requests, reset date
- **API quota summary**: `sensor.{station}_{code}_quota_summary`; its `plans` attribute lists every API plan and its quota values.

#### Status Sensor
- **Last update successful**: Indicates if the last data update was successful.
- Entity ID: `binary_sensor.{station}_{code}_update_state`
- State: OFF (OK) / ON (Problem)

#### Calculated Condition Binary Sensors
- `binary_sensor.{station}_{code}_freezing`: ON when temperature is ≤ 0 °C (if available).
- `binary_sensor.{station}_{code}_windy`: ON when wind speed is > 0 (if available).
- `binary_sensor.{station}_{code}_muggy`: ON when UTCI is > 25 °C (if temperature, humidity, and wind are available).

#### Timestamp Sensors (Measurements - Hourly)
- **Last update**: Timestamp of the last successful measurement update
- **Next update**: Timestamp of the next scheduled measurement update
- Entity IDs: `sensor.{station}_{code}_last_update`, `sensor.{station}_{code}_next_update`

#### Timestamp Sensors (Forecast - Scheduled)
- **Last forecast update**: Timestamp of the last successful forecast update
- **Next forecast update**: Timestamp of the next scheduled forecast update
- Entity IDs: `sensor.{station}_{code}_last_forecast_update`, `sensor.{station}_{code}_next_forecast_update`

#### Update Time Sensors
- **Update time 1**: Shows the first configured time (read-only)
- **Update time 2**: Shows the second configured time (read-only)
- Entity IDs: `sensor.{station}_{code}_update_time_1`, `sensor.{station}_{code}_update_time_2`
- Format: HH:MM (24h)

#### Refresh Button
- **Refresh data**: Forces an immediate update of all data
- Entity ID: `button.{station}_{code}_refresh`
- Example: `button.Barcelona_ym_refresh`

> **Note:** All entities are grouped under a single device named "{Station} {Code}" (e.g., "Barcelona YM")
>
> The device's **Diagnostics** group contains configured update times, daily/hourly forecast enabled status, and available location data. Meteocat station precipitation is accumulated rather than instantaneous intensity, so a separate "Raining" binary sensor is not provided.

### Local Station Mode (Local measurements and Meteocat forecast)

This mode is designed for users who have their own weather station (Netatmo, Ecowitt, ESPHome, etc.) integrated into Home Assistant.

It allows creating a `weather` entity that combines:
1. **Current Data**: From your local sensors (Temperature, Humidity, Pressure, Wind, Rain Intensity).
2. **Forecast**: Official Meteocat forecast for your municipality.

#### Local weather condition: base mapping and calculated overrides

The local `weather` condition is resolved in this order:

1. **Calculated overrides** from local sensors.
2. **Base local condition** from the configured `local_condition_entity` and its mapping.
3. **Hourly Meteocat forecast**.
4. **Daily Meteocat forecast**.

Calculated overrides are only evaluated when the required sensors are configured and available. When a calculated rule matches, it **takes precedence** over the base local condition. When no calculated rule is active, the integration keeps the base local condition; if that base condition cannot be resolved, it falls back to Meteocat forecast data.

| Condition | Calculated only if... | Required sensors | Rule | Priority | Notes |
|-----------|------------------------|------------------|------|----------|-------|
| `clear-night` | The final resolved condition is `sunny` and the sun is below the horizon | Station or municipality coordinates | `sunny` + night | Final derived state | You do not need to map `clear-night` explicitly if `sunny` already resolves correctly |
| `lightning-rainy` | Rain intensity is available | Rain intensity (mm/h) | `>= 50` | 2 | In this iteration it is inferred from very intense rain, not from actual lightning detection |
| `pouring` | Rain intensity is available | Rain intensity (mm/h) | `10-49` | 3 | Takes precedence over `rainy`, `windy` and `fog` |
| `rainy` | Rain intensity is available | Rain intensity (mm/h) | `1-9` | 4 | If it is raining, it takes precedence over `windy` and `fog` |
| `windy` | It is not raining and gust data is available | Rain intensity (mm/h), Maximum wind gust (km/h) | Rain `= 0` and gust `> 20 (Beaufort scale 4)` | 5 | The threshold unit is `km/h` |
| `fog` | It is not raining and humidity, temperature and dew point are available | Rain intensity (mm/h), Humidity (%), Temperature (°C), Dew point (°C) | Rain `= 0`, humidity `>= 95` and `abs(temperature - dew point) < 1` | 6 | Only calculated when all required sensors exist |
| `hail` | Not calculated in this iteration | - | - | Reserved priority 1 | It is not inferred without a reliable dedicated sensor |

> **Important**: if you do not configure **Rain Intensity (mm/h)**, the `rainy`, `pouring`, `lightning-rainy` and `windy` calculated conditions will not be derived automatically.

> **Important**: `Clear night` is derived automatically when the final resolved condition is `Sunny` and it is already night. A separate `clear-night` mapping is not required if `sunny` already resolves correctly.

#### Calculated Condition Binary Sensors
- `binary_sensor.{municipality}_freezing`: ON when the configured temperature is ≤ 0 °C.
- `binary_sensor.{municipality}_raining`: ON when the configured rain intensity is > 0.
- `binary_sensor.{municipality}_windy`: ON when the configured wind speed is > 0.
- `binary_sensor.{municipality}_muggy`: ON when UTCI calculated from temperature, humidity, and wind is > 25 °C.
- Each entity is created only when its required local source sensors are configured.

For each configured municipality, these entities are created:

#### Weather Entity
- `weather.{municipality}`: Main entity. Shows current state (from your sensors) and forecast (from Meteocat).

#### UTCI Sensor
- **Name**: {Municipality} UTCI Temperature
- **Entity ID**: `sensor.{municipality}_utci_index`
- State: Calculated thermal sensation (if required sensors are configured)

#### UTCI Literal Sensor
- **Name**: {Municipality} Thermal Stress
- **Entity ID**: `sensor.{municipality}_utci_literal`
- State: Description of thermal stress and corresponding icon
#### Beaufort Sensors (Local)
- **Beaufort Index**: Number (0-17) calculated from your local wind sensor.
- Entity ID: `sensor.{municipality}_beaufort_index`
- **Beaufort Description**: Descriptive text.
- Entity ID: `sensor.{municipality}_beaufort_description`
- *Note: Requires configuring a local wind sensor.*
#### Hourly Forecast Sensor
- **Name**: {Municipality} Hourly forecast
- **Entity ID**: `sensor.{municipality}_previsio_horaria`
- State: Number of available forecast hours (e.g., "72 hours")
- Attributes: Complete hourly forecast data (72h)

#### Daily Forecast Sensor
- **Name**: {Municipality} Daily forecast
- **Entity ID**: `sensor.{municipality}_previsio_diaria`
- State: Number of available forecast days (e.g., "8 days")
- Attributes: Complete daily forecast data (8 days)

#### Quota Sensors
- **Available Requests Forecast**: Remaining requests for Forecast plan
- Entity IDs: `sensor.{municipality}_quota_disponible_{plan}`
- Example: `sensor.Barcelona_quota_disponible_prediccio`
- Attributes: total limit, used requests, reset date
- **API quota summary**: `sensor.{municipality}_quota_summary`; its `plans` attribute lists every API plan and its quota values.

#### Status Sensor
- **Last update successful**: Indicates if the last data update was successful.
- Entity ID: `binary_sensor.{municipality}_update_state`
- State: OFF (OK) / ON (Problem)

#### Timestamp Sensors
- **Last update**: Timestamp of the last successful forecast update
- **Next update**: Timestamp of the next scheduled forecast update
- Entity IDs: `sensor.{municipality}_last_update`, `sensor.{municipality}_next_update`

#### Update Time Sensors
- **Update time 1**: Shows the first configured time (read-only)
- **Update time 2**: Shows the second configured time (read-only)
- Entity IDs: `sensor.{municipality}_update_time_1`, `sensor.{municipality}_update_time_2`
- Format: HH:MM (24h)

#### Refresh Button
- **Refresh data**: Forces an immediate update of all data
- Entity ID: `button.{municipality}_refresh`
- Example: `button.Barcelona_refresh`

> **Note:** All entities are grouped under a single device named "{Municipality}" (e.g., "Barcelona")
>
> The device's **Diagnostics** group contains configured update times, daily/hourly forecast status, and available location data. Forecast sensors appear with regular sensors, and their data is exposed in the `forecast_ha` attribute when available.

### UTCI Temperature Values (Thermal Stress)

The "Thermal Stress" sensor shows a text and an icon depending on the UTCI temperature value:

| UTCI Range (ºC) | Status | Icon |
|-----------|-------|-------|
| > 46 | Extreme heat stress | `thermometer-alert` |
| 38 to 46 | Very strong heat stress | `thermometer-alert` |
| 32 to 38 | Strong heat stress | `thermometer-alert` |
| 26 to 32 | Moderate heat stress | `thermometer-alert` |
| 9 to 26 | Comfort (No stress) | `check-circle-outline` |
| 0 to 9 | Moderate cold stress | `snowflake-alert` |
| -13 to 0 | Strong cold stress | `snowflake-alert` |
| -27 to -13 | Very strong cold stress | `snowflake-alert` |
| < -27 | Extreme cold stress | `snowflake-alert` |

### Beaufort Scale (Wind)

The integration also provides the Beaufort scale (0-17) and its description.

| Index | Description | km/h (approx) |
|-------|------------|--------------|
| 0 | Calm | < 1 |
| 1 | Light air | 1 - 5 |
| 2 | Light breeze | 6 - 11 |
| 3 | Gentle breeze | 12 - 19 |
| 4 | Moderate breeze | 20 - 28 |
| 5 | Fresh breeze | 29 - 38 |
| 6 | Strong breeze | 39 - 49 |
| 7 | High wind | 50 - 61 |
| 8 | Gale | 62 - 74 |
| 9 | Strong gale | 75 - 88 |
| 10 | Storm | 89 - 102 |
| 11 | Violent storm | 103 - 117 |
| 12+ | Hurricane | > 117 |

## Data Updates

### 📊 Scheduled Update System

The integration is **optimized to save API quota** and ensure you reach the end of the month without issues, while keeping station data up to date.

#### System Behavior

Data is updated as follows:

1. **Meteocat Station Data**: Updated **every hour** (at minute 0).
2. **Forecasts and Quotes**: Updated **ONLY** at scheduled times (by default at **06:00** and **14:00**).
3. **Manually**: When you press the "Refresh data" button (updates everything).

#### Quota Consumption per Update

**Meteocat Station Mode**:
- **Every hour**: 1 call (measurements + quotes)
- **At forecast times**: 3 additional calls (forecast + hourly + quotes)
- **Daily average**: ~30 calls (24 hours × 1 + 2 forecasts × 3)

**Local Station Mode**:
- **At forecast times**: 3 calls (forecast + hourly + quotes)
- **Daily average**: ~6 calls (2 scheduled × 3)

#### Monthly Calculation (30 days)

| Mode | Calls/day | Calls/month | Remaining quota* | Available manual updates |
|------|-----------|-------------|------------------|-------------------------|
| **Meteocat Station** | ~30 | ~900 | ~100 | ~3/day (100÷30) |
| **Local Station** | ~6 | ~180 | ~820 | ~27/day (820÷30) |

\* Assuming 1000 calls/month quota (standard Predicció plan)

#### Persistent Forecast Cache

Forecasts are stored on disk and can be reused after a Home Assistant restart if they match the configured municipality and are no more than 24 hours old. If no usable forecast is available or it is older than 24 hours, the API is queried again during the first update after startup. This applies to both **Meteocat Station Mode** and **Local Station Mode**; in Meteocat Station Mode, station measurements are still refreshed at startup.

The cache does not change the scheduled forecast update times. It is deleted when the corresponding integration entry is removed.

#### Customize Update Times

You can modify the update times through:

**Settings** → **Devices & Services** → (integration's 3 dots) → **Options**

- **Update time 1**: First time of day (24h format: HH:MM)
- **Update time 2**: Second time of day (24h format: HH:MM)

Configuration examples:
- **Default**: 06:00 and 14:00
- **Night owl**: 10:00 and 22:00
- **Early bird**: 05:00 and 12:00

⚠️ **Recommendation**: Keep 2 daily updates. With 3 or more daily updates, you may exhaust the quota before month end.

#### Manual Update Button

Each entry creates a **"Refresh data"** button that allows you to force an immediate update when needed:

- Does not affect scheduled updates
- Consumes API quota (5 calls in Meteocat Station mode, 4 in Local Station mode)
- Useful to get fresh data before an event or trip

## Events

Each integration entry fires an **event** (`meteocat_community_edition_data_updated`) every time data is updated, whether it's a scheduled automatic update or manual (via button).

This event contains the following information:

- **`mode`**: Internal mode value (`external` for Meteocat stations, `local` for local stations)
- **`station_code`**: Station code (only in Station Mode)
- **`municipality_code`**: Municipality code (if available)
- **`timestamp`**: Exact moment of the update (ISO 8601)

### Using events in automations

You can create automations that trigger when new data is available:

```yaml
automation:
  - alias: "Notify when Meteocat updates"
    trigger:
      - platform: event
        event_type: meteocat_community_edition_data_updated
        event_data:
          mode: external
          station_code: YM
    action:
      - service: notify.mobile_app
        data:
          message: "New weather data available from Barcelona station!"

  - alias: "Refresh dashboard with new forecasts"
    trigger:
      - platform: event
        event_type: meteocat_community_edition_data_updated
        event_data:
          mode: local
          municipality_code: "080759"
    action:
      - service: script.refresh_weather_dashboard
        data: {}
```

You can also listen for the event without filters to act on any update:

```yaml
automation:
  - alias: "Log Meteocat updates"
    trigger:
      - platform: event
        event_type: meteocat_community_edition_data_updated
    action:
      - service: logbook.log
        data:
          name: Meteocat
          message: >
            Data update completed: 
            Mode={{ trigger.event.data.mode }}, 
            Timestamp={{ trigger.event.data.timestamp }}
```

## Forecast Sensors Detail

Both in **Meteocat Station Mode** and **Local Station Mode**, additional sensors are created with raw forecast data. This is useful if you want to create custom cards or advanced automations.

### Available sensors

Local Station Mode creates these sensors:

- **`sensor.{municipality}_hourly_forecast`**: Forecast for the next 72 hours
- **`sensor.{municipality}_daily_forecast`**: Forecast for the next 8 days
- **`sensor.{municipality}_quota_{plan}`**: API consumption (Forecast)
- **`binary_sensor.{municipality}_update_state`**: Update state (OFF=OK, ON=Error)
- **`sensor.{municipality}_last_update`**: Last update timestamp
- **`sensor.{municipality}_next_update`**: Next scheduled update
- **`button.{municipality}_refresh`**: Button to manually refresh

### Accessing forecast data

Sensors store complete forecasts in their **attributes**:

#### Hourly forecast (`sensor.{municipality}_hourly_forecast`)

The sensor state shows the number of available hours (e.g., "72 hours").

Available attributes:
```yaml
# Access all hourly forecast data
{{ state_attr('sensor.barcelona_hourly_forecast', 'forecast') }}

# Structure contains:
# - dies: array of days with forecasts
#   - data: date of the day (e.g., "2025-11-24")
#   - variables: dictionary with weather variables
#     - temp: temperature (hourly values)
#     - hr: relative humidity
#     - ws: wind speed
#     - wd: wind direction
#     - ppcp: precipitation
#     - etc.

# Example: access today's temperatures
{{ state_attr('sensor.barcelona_hourly_forecast', 'forecast').dies[0].variables.temp.valors }}
```

#### Daily forecast (`sensor.{municipality}_daily_forecast`)

The sensor state shows the number of available days (e.g., "8 days").

Available attributes:
```yaml
# Access all daily forecast data
{{ state_attr('sensor.barcelona_daily_forecast', 'forecast') }}

# Structure contains:
# - dies: array of days with forecasts
#   - data: date of the day (e.g., "2025-11-24")
#   - variables:
#     - tmax: maximum temperature
#     - tmin: minimum temperature
#     - ppcp: total precipitation
#     - etc.

# Example: tomorrow's maximum temperature
{{ state_attr('sensor.barcelona_daily_forecast', 'forecast').dies[1].variables.tmax.valor }}

# Example: tomorrow's minimum temperature
{{ state_attr('sensor.barcelona_daily_forecast', 'forecast').dies[1].variables.tmin.valor }}
```



### Create custom cards

Use this data to create cards on your dashboard:

```yaml
type: vertical-stack
cards:
  - type: markdown
    content: |
      ## Hourly forecast - {{ state_attr('sensor.barcelona_hourly_forecast', 'forecast').nom }}
      
      **Available:** {{ states('sensor.barcelona_hourly_forecast') }}
      
      {% set forecast = state_attr('sensor.barcelona_hourly_forecast', 'forecast') %}
      {% if forecast and forecast.dies %}
        {% for dia in forecast.dies[:2] %}
        ### {{ dia.data }}
        Temperature: {{ dia.variables.temp.valors[:6] | join(', ') }}°C
        {% endfor %}
      {% endif %}

  - type: markdown
    content: |
      ## Daily forecast - Next days
      
      **Available:** {{ states('sensor.barcelona_daily_forecast') }}
      
      {% set forecast = state_attr('sensor.barcelona_daily_forecast', 'forecast') %}
      {% if forecast and forecast.dies %}
        {% for dia in forecast.dies[:5] %}
        **{{ dia.data }}**: {{ dia.variables.tmin.valor }}°C - {{ dia.variables.tmax.valor }}°C
        {% endfor %}
      {% endif %}
```

### Custom template sensors

You can create template sensors to extract specific data:

```yaml
template:
  - sensor:
      - name: "Current Temperature Barcelona"
        unit_of_measurement: "°C"
        state: >
          {% set forecast = state_attr('sensor.Barcelona_previsio_horaria', 'forecast') %}
          {% if forecast and forecast.dies %}
            {{ forecast.dies[0].variables.temp.valors[now().hour] }}
          {% else %}
            unknown
          {% endif %}
      
      - name: "Tomorrow's Maximum Temperature"
        unit_of_measurement: "°C"
        state: >
          {% set forecast = state_attr('sensor.Barcelona_previsio_diaria', 'forecast') %}
          {% if forecast and forecast.dies | length > 1 %}
            {{ forecast.dies[1].variables.tmax.valor }}
          {% else %}
            unknown
          {% endif %}
      
      - name: "Rain Expected Today"
        unit_of_measurement: "mm"
        state: >
          {% set forecast = state_attr('sensor.Barcelona_previsio_diaria', 'forecast') %}
          {% if forecast and forecast.dies %}
            {{ forecast.dies[0].variables.ppcp.valor | default(0) }}
          {% else %}
            0
          {% endif %}
```

### Automations with forecasts

Create automations based on future forecasts:

```yaml
automation:
  - alias: "High temperature alert tomorrow"
    trigger:
      - platform: time
        at: "20:00:00"
    condition:
      - condition: template
        value_template: >
          {% set forecast = state_attr('sensor.Barcelona_previsio_diaria', 'forecast') %}
          {{ forecast.dies[1].variables.tmax.valor | float > 30 }}
    action:
      - service: notify.mobile_app
        data:
          message: "Tomorrow will be over 30°C!"
```

### Explore the data

Use Home Assistant's **Developer Tools → Template** to explore the complete data structure:

```yaml
# View complete hourly forecast structure
{{ state_attr('sensor.Barcelona_previsio_horaria', 'forecast') }}

# View complete daily forecast structure
{{ state_attr('sensor.Barcelona_previsio_diaria', 'forecast') }}
```

> **Tip:** The data structures follow exactly the Meteocat API format. Check the [official API documentation](https://apidocs.meteocat.gencat.cat/) to know all available fields.

## Limitations

### API Quotas

The Meteocat API has request limits depending on your subscribed plan. Check the [official Meteocat documentation](https://apidocs.meteocat.gencat.cat/documentacio/consums/) for updated limits for each plan.

Each integration entry creates **quota sensors** showing available requests for relevant plans (Forecast and XEMA), filtering out unused ones (Reference, XDDE).

This integration is optimized to minimize usage:
- Only 2 automatic updates per day (6:00 AM and 2:00 PM)
- Quotas are checked **after** other APIs to count correctly
- Quota sensors allow you to monitor usage in real-time

#### 💡 **Multiple API Keys to maximize usage**

Since the **domestic plan** allows few queries per month, the system allows creating **multiple stations with different API keys** to **maximize API limitations**.

**Advantages:**
- Each station uses its own independent quota
- You can monitor usage of each API key separately
- Ideal for users with multiple stations or high data needs

**How to do it:**
1. Register multiple accounts on the Meteocat API (each account has its own independent quota)
2. Add each station with a different API key
3. Use quota sensors to monitor usage of each account

**Tip**: If you need more requests, you can create multiple entries with different API keys.

### Other limitations

- Municipality forecasts depend on availability in the Meteocat API
- In **Meteocat Station Mode**, a municipality is associated only when the station name identifies it or the comarca has exactly one municipality. If the match is ambiguous, municipal forecasts are not available for that station.
- Requires Internet connection

## Troubleshooting

### "cannot_connect" error
- Verify that the API key is correct
- Check Internet connection
- Make sure you haven't exceeded quota limits

### Forecasts not showing
- Check whether the station's municipality can be identified unambiguously
- Wait for the next scheduled update

### Quotas exhausted
- Add the station with a different API key
- Wait for quota reset (checkable in quota sensors)

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a branch for your feature
3. Commit your changes
4. Submit a Pull Request

## License

This project is licensed under GPL-3.0 - see [LICENSE](LICENSE) for details.

## Credits

- [Meteorological Service of Catalonia](https://www.meteo.cat/) for providing the API
- Home Assistant community
- [Meteocons](https://github.com/basmilius/meteocons) by Bas Milius for the animated weather icons. Many thanks for the artwork. MIT license: [see the license file](custom_components/meteocat_community_edition/alert_icons/meteocons/LICENSE).

## Disclaimer

This is an **unofficial** integration created by the community to facilitate the use of Meteocat's public API in Home Assistant.

- ❌ **NOT** affiliated with, sponsored by, or approved by the Meteorological Service of Catalonia
- ✅ **DOES** use the official Meteocat API legally and respecting its terms of use
- 💰 **Free**: Open-source project with no commercial purpose
- 🎯 **Purpose**: Simplify integration with Home Assistant without the need to program direct API calls

To use this integration, you must register at https://apidocs.meteocat.gencat.cat/ and obtain your own API key according to the conditions established by Meteocat.

### License and Warranties

This software is distributed under the **GPL-3.0 license** (GNU General Public License v3.0):

- ✅ **Free software**: You can use, modify and redistribute this code
- 📖 **Open source**: All source code is publicly available
- 🔄 **Copyleft**: Modifications must maintain the same GPL-3.0 license
- ⚠️ **No warranties**: This software is provided "AS IS", without warranty of any kind, express or implied, including but not limited to the warranties of merchantability, fitness for a particular purpose and non-infringement. In no event shall the authors be liable for any claim, damages or other liability.

See the [LICENSE](LICENSE) file for the complete license.

---

[hacs]: https://github.com/hacs/integration
[hacsbadge]: https://img.shields.io/badge/HACS-Custom-orange.svg


