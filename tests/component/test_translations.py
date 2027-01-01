"""Test translation files for Meteocat."""
import json
import os
import pytest

# Ensure modules are loaded for conftest patches
try:
    import custom_components.meteocat_community_edition.coordinator
    import custom_components.meteocat_community_edition.config_flow
except ImportError:
    pass

def load_translation(lang):
    """Load translation file."""
    path = os.path.join(
        os.path.dirname(__file__),
        "..",
        "..",
        "custom_components",
        "meteocat_community_edition",
        "translations",
        f"{lang}.json",
    )
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_strings():
    """Load the canonical integration strings."""
    path = os.path.join(
        os.path.dirname(__file__),
        "..",
        "..",
        "custom_components",
        "meteocat_community_edition",
        "strings.json",
    )
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def test_add_station_button_translations():
    """Test the hub and station add-flow labels in all supported languages."""
    expected_labels = {
        "ca": "Afegir concentrador",
        "en": "Add hub",
        "es": "Añadir concentrador",
    }
    expected_entry_types = {
        "ca": "Estació",
        "en": "Station",
        "es": "Estación",
    }
    expected_all_hubs_configured = {
        "ca": "Tots els tipus de concentrador ja estan configurats.",
        "en": "All hub types are already configured.",
        "es": "Ya están configurados todos los tipos de concentrador.",
    }
    expected_hub_menu = {
        "ca": {
            "hub_external": "Estacions Meteocat",
            "hub_local": "Estacions locals",
        },
        "en": {
            "hub_external": "Meteocat stations",
            "hub_local": "Local stations",
        },
        "es": {
            "hub_external": "Estaciones Meteocat",
            "hub_local": "Estaciones locales",
        },
    }

    assert load_strings()["config"]["initiate_flow"]["user"] == expected_labels["en"]
    assert (
        load_strings()["config"]["step"]["user"]["menu_options"]
        == expected_hub_menu["en"]
    )
    assert (
        load_strings()["config"]["abort"]["all_hubs_configured"]
        == expected_all_hubs_configured["en"]
    )
    assert (
        load_strings()["config_subentries"]["station"]["initiate_flow"]["user"]
        == "Add station"
    )
    for language, expected_label in expected_labels.items():
        config_translation = load_translation(language)["config"]
        assert config_translation["initiate_flow"]["user"] == expected_label
        assert (
            config_translation["step"]["user"]["menu_options"]
            == expected_hub_menu[language]
        )
        assert (
            config_translation["abort"]["all_hubs_configured"]
            == expected_all_hubs_configured[language]
        )
        assert (
            load_translation(language)["config_subentries"]["station"]["entry_type"]
            == expected_entry_types[language]
        )
        assert (
            load_translation(language)["config_subentries"]["station"][
                "initiate_flow"
            ]["user"]
        )


def test_external_station_labels_use_meteocat_name():
    """User-facing Meteocat station labels use the Meteocat name."""
    expected_titles = {
        "ca": "Selecciona una estació Meteocat",
        "en": "Select Meteocat Station",
        "es": "Selecciona una estación Meteocat",
    }

    for language, expected_title in expected_titles.items():
        translation = load_translation(language)
        assert translation["config"]["step"]["station"]["title"] == expected_title
        assert (
            translation["config_subentries"]["station"]["step"]["station"]["title"]
            == expected_title
        )
        assert "Meteocat" in translation["config"]["step"]["mode"]["description"]


def test_station_subentry_flow_is_translated_for_all_steps():
    """The station service's setup and reconfiguration screens are localized."""
    expected_steps = {
        "user",
        "comarca",
        "station",
        "municipality",
        "update_times",
        "local_sensors",
        "condition_mapping_type",
        "condition_mapping_custom",
        "init",
        "station_settings",
        "station_rules",
        "station_rule_remove_confirmation",
        "station_rule",
    }

    for translations in (
        load_strings(),
        *(load_translation(language) for language in ("ca", "en", "es")),
    ):
        station_flow = translations["config_subentries"]["station"]
        assert expected_steps <= set(station_flow["step"])
        menu_step = station_flow["step"]["init"]
        assert menu_step["description"] == ""
        assert set(menu_step["menu_options"]) == {
            "station_settings",
            "station_rules",
        }
        assert all(menu_step["menu_options"].values())
        assert station_flow["step"]["station_rules"]["description"] == ""
        removal_confirmation = station_flow["step"][
            "station_rule_remove_confirmation"
        ]
        assert removal_confirmation["title"]
        assert set(removal_confirmation["menu_options"]) == {
            "station_rule_remove",
            "station_rule_keep",
        }
        assert all(removal_confirmation["menu_options"].values())
        station_settings = station_flow["step"]["station_settings"]
        assert station_settings["title"]
        assert station_settings["description"]
        assert set(station_settings["data"]) == {
            "update_time_1",
            "update_time_2",
            "update_time_3",
            "enable_forecast_daily",
            "enable_forecast_hourly",
            "enable_smp_alerts",
        }
        user_fields = station_flow["step"]["user"]["data"]
        assert set(user_fields) == {"api_key"}
        assert all(user_fields.values())
        assert station_flow["error"]["cannot_connect"]
        assert station_flow["abort"]["already_configured"]


def test_options_flow_description_content():
    """Test that options flow description is correct and does not contain 'advanced options'."""
    
    # Catalan
    ca = load_translation("ca")
    desc_ca = ca["config"]["step"]["update_times"]["description"]
    assert desc_ca == "ATENCIÓ: Com més hores d'actualització, prediccions i avisos activis, més quota consumiràs i potser no arribes a final de mes.\n\nIndica a quines hores vols que s'actualitzi:"
    assert "opcions avançades" not in desc_ca
    
    # Spanish
    es = load_translation("es")
    desc_es = es["config"]["step"]["update_times"]["description"]
    assert desc_es == "Indica a qué horas quieres que se actualice.\n\nATENCIÓN: Cuantas más horas de actualización y más tipos de predicción actives, más cuota se consumirá. Si el consumo es demasiado alto, es posible que la cuota mensual no llegue a final de mes. Los avisos SMP realizan una consulta adicional diaria a las 07:00 si se activan."
    assert "opciones avanzadas" not in desc_es
    
    # English
    en = load_translation("en")
    desc_en = en["config"]["step"]["update_times"]["description"]
    assert desc_en == "Indicate at what times you want it to update:\n\nATTENTION: The more update times and forecast types you enable, the more quota will be consumed. If consumption is too high, your monthly quota may run out before the end of the month. SMP alerts make one additional request daily at 07:00 when enabled."
    assert "advanced options" not in desc_en

def test_options_flow_sensors_labels():
    """Test that options flow sensors step has correct labels."""
    from custom_components.meteocat_community_edition.const import (
        CONF_SENSOR_OZONE,
        CONF_SENSOR_TEMPERATURE,
    )

    ozone_labels = {
        "ca": "Ozó (DU)",
        "en": "Ozone (DU)",
        "es": "Ozono (DU)",
    }
    
    for lang in ("ca", "es", "en"):
        data = load_translation(lang)
        for flow_name in ("config", "options"):
            sensors_data = data[flow_name]["step"]["local_sensors"]["data"]
            assert sensors_data[CONF_SENSOR_TEMPERATURE]
            assert sensors_data[CONF_SENSOR_OZONE] == ozone_labels[lang]


def test_smp_alert_label_says_only_at_0700_in_all_languages():
    """Test the SMP alert label explains its daily query time."""
    expected_labels = {
        "ca": "Vull els avisos de situació de perill (només a les 07:00)",
        "en": "I want weather hazard alerts (only at 07:00)",
        "es": "Quiero los avisos de situación de peligro (solo a las 07:00)",
    }

    for language, expected_label in expected_labels.items():
        translation = load_translation(language)
        assert (
            translation["config"]["step"]["update_times"]["data"][
                "enable_smp_alerts"
            ]
            == expected_label
        )
        assert (
            translation["options"]["step"]["station_settings"]["data"][
                "enable_smp_alerts"
            ]
            == expected_label
        )

    strings = load_strings()
    assert (
        strings["config"]["step"]["update_times"]["data"]["enable_smp_alerts"]
        == expected_labels["en"]
    )
    assert (
        strings["options"]["step"]["station_settings"]["data"][
            "enable_smp_alerts"
        ]
        == expected_labels["en"]
    )


def test_refresh_forecast_button_uses_sentence_case_in_ca_and_es():
    """Keep translated forecast button names in sentence case."""
    expected_names = {
        "ca": "Actualitzar predicció",
        "es": "Actualizar predicción",
    }

    for language, expected_name in expected_names.items():
        translation = load_translation(language)
        assert translation["entity"]["button"]["refresh_forecast"]["name"] == expected_name


def test_refresh_quotes_button_translations():
    """The manual quotes button is translated in all supported languages."""
    expected_names = {
        "ca": "Actualitzar quotes",
        "en": "Refresh Quotes",
        "es": "Actualizar cuotas",
    }

    for language, expected_name in expected_names.items():
        assert (
            load_translation(language)["entity"]["button"]["refresh_quotes"][
                "name"
            ]
            == expected_name
        )

    assert (
        load_strings()["entity"]["button"]["refresh_quotes"]["name"]
        == expected_names["en"]
    )


def test_smp_alerts_configuration_sensor_translations():
    """Test the diagnostic alert configuration labels and states."""
    expected = {
        "ca": ("Avisos de perill", "Activats", "Desactivats"),
        "en": ("Hazard alerts", "Enabled", "Disabled"),
        "es": ("Avisos de peligro", "Activados", "Desactivados"),
    }

    for language, (name, enabled, disabled) in expected.items():
        translation = load_translation(language)["entity"]["binary_sensor"][
            "smp_alerts_config"
        ]
        assert translation["name"] == name
        assert translation["state"] == {
            "on": enabled,
            "off": disabled,
        }


def test_forecast_configuration_binary_sensor_translations():
    """Test forecast configuration binary sensor labels and states."""
    expected = {
        "ca": {
            "forecast_daily_config": ("Predicció diària", "Activada", "Desactivada"),
            "forecast_hourly_config": ("Predicció horària", "Activada", "Desactivada"),
        },
        "en": {
            "forecast_daily_config": ("Daily forecast", "Enabled", "Disabled"),
            "forecast_hourly_config": ("Hourly forecast", "Enabled", "Disabled"),
        },
        "es": {
            "forecast_daily_config": ("Predicción diaria", "Activada", "Desactivada"),
            "forecast_hourly_config": ("Predicción horaria", "Activada", "Desactivada"),
        },
    }

    for language, entities in expected.items():
        binary_sensors = load_translation(language)["entity"]["binary_sensor"]
        for key, (name, enabled, disabled) in entities.items():
            assert binary_sensors[key]["name"] == name
            assert binary_sensors[key]["state"] == {
                "on": enabled,
                "off": disabled,
            }


def test_smp_active_alert_sensor_names():
    """Test active SMP alert summary names are concise in all languages."""
    expected_names = {
        "ca": "Avisos actius",
        "en": "Active alerts",
        "es": "Avisos activos",
    }

    for language, expected_name in expected_names.items():
        assert (
            load_translation(language)["entity"]["binary_sensor"]["smp_alert"][
                "name"
            ]
            == expected_name
        )

    assert (
        load_strings()["entity"]["binary_sensor"]["smp_alert"]["name"]
        == expected_names["en"]
    )


def test_smp_active_alert_image_translation():
    """The active-alert image is named in every supported language."""
    expected_names = {
        "ca": "Avisos actius",
        "en": "Active alerts",
        "es": "Avisos activos",
    }

    for language, expected_name in expected_names.items():
        assert (
            load_translation(language)["entity"]["image"]["active_alerts"]["name"]
            == expected_name
        )

    assert (
        load_strings()["entity"]["image"]["active_alerts"]["name"]
        == expected_names["en"]
    )


def test_smp_alert_sensor_states_are_activated_or_deactivated():
    """SMP alert sensors use ordinary localized on/off states."""
    alert_keys = (
        "smp_alert",
        "smp_alert_rain_accumulation",
        "smp_alert_rain_intensity",
        "smp_alert_wind",
        "smp_alert_heat",
        "smp_alert_cold",
        "smp_alert_sea_state",
        "smp_alert_snow",
        "smp_alert_night_heat",
        "smp_alert_violent_weather",
    )
    expected_states = {
        "ca": {"on": "Activat", "off": "Desactivat"},
        "en": {"on": "Active", "off": "Inactive"},
        "es": {"on": "Activado", "off": "Desactivado"},
    }

    for language, states in expected_states.items():
        binary_sensors = load_translation(language)["entity"]["binary_sensor"]
        for key in alert_keys:
            assert binary_sensors[key]["state"] == states

    binary_sensors = load_strings()["entity"]["binary_sensor"]
    for key in alert_keys:
        assert binary_sensors[key]["state"] == expected_states["en"]


def test_last_alerts_update_sensor_translations():
    """The alerts update timestamp has a localized sensor name."""
    expected_names = {
        "ca": "Última actualització avisos",
        "en": "Last alerts update",
        "es": "Última actualización de avisos",
    }

    for language, expected_name in expected_names.items():
        assert (
            load_translation(language)["entity"]["sensor"]["last_alerts_update"][
                "name"
            ]
            == expected_name
        )

    assert (
        load_strings()["entity"]["sensor"]["last_alerts_update"]["name"]
        == expected_names["en"]
    )


def test_esi_sensor_translations():
    """The numeric and literal ESI sensors are translated in all languages."""
    expected_names = {
        "ca": (
            "Índex Europeu de Neu",
            "Índex Europeu de Neu (Denominació)",
        ),
        "en": (
            "European Snow Index",
            "European Snow Index (Description)",
        ),
        "es": (
            "Índice Europeo de Nieve",
            "Índice Europeo de Nieve (Denominación)",
        ),
    }
    expected_states = {
        "ca": {"snow": "Neu", "mixed": "Aiguaneu", "rain": "Pluja"},
        "en": {"snow": "Snow", "mixed": "Sleet", "rain": "Rain"},
        "es": {"snow": "Nieve", "mixed": "Aguanieve", "rain": "Lluvia"},
    }

    for language, (numeric_name, literal_name) in expected_names.items():
        sensors = load_translation(language)["entity"]["sensor"]
        assert sensors["esi_index"]["name"] == numeric_name
        assert sensors["esi_description"]["name"] == literal_name
        assert sensors["esi_description"]["state"] == expected_states[language]

    strings = load_strings()["entity"]["sensor"]
    assert strings["esi_index"]["name"] == expected_names["en"][0]
    assert strings["esi_description"]["name"] == expected_names["en"][1]
    assert strings["esi_description"]["state"] == expected_states["en"]


def test_last_quotes_update_sensor_translations():
    """The quota update timestamp has a localized sensor name."""
    expected_names = {
        "ca": "Última actualització quotes",
        "en": "Last quotes update",
        "es": "Última actualización de cuotas",
    }

    for language, expected_name in expected_names.items():
        assert (
            load_translation(language)["entity"]["sensor"]["last_quotes_update"][
                "name"
            ]
            == expected_name
        )

    assert (
        load_strings()["entity"]["sensor"]["last_quotes_update"]["name"]
        == expected_names["en"]
    )


def test_update_state_binary_sensor_translations():
    """The update status binary sensor has a localized name without success wording."""
    expected_names = {
        "ca": "Última actualització",
        "en": "Last update",
        "es": "Última actualización",
    }

    for language, expected_name in expected_names.items():
        assert (
            load_translation(language)["entity"]["binary_sensor"]["update_state"][
                "name"
            ]
            == expected_name
        )

    assert (
        load_strings()["entity"]["binary_sensor"]["update_state"]["name"]
        == expected_names["en"]
    )


def test_station_rule_translations_cover_every_options_field():
    """Ensure every language describes the station automation flow consistently."""
    strings = load_strings()["options"]
    expected_steps = {
        "init",
        "station_settings",
        "station_rules",
        "station_rule_remove_confirmation",
        "station_rule",
    }

    expected_titles = {
        "ca": (
            "Automatitzacions de l’estació",
            "Configura una automatització de l’estació",
            "Automatització",
        ),
        "en": (
            "Station automations",
            "Configure a station automation",
            "Automation",
        ),
        "es": (
            "Automatizaciones de la estación",
            "Configurar una automatización de la estación",
            "Automatización",
        ),
    }
    expected_enabled_labels = {
        "ca": "Activada",
        "en": "Enabled",
        "es": "Activada",
    }
    expected_menu_options = {
        "ca": {
            "station_settings": "Configurar l’estació",
            "station_rules": "Gestionar automatitzacions  ⚡",
        },
        "en": {
            "station_settings": "Configure station",
            "station_rules": "Manage automations  ⚡",
        },
        "es": {
            "station_settings": "Configurar la estación",
            "station_rules": "Gestionar automatizaciones  ⚡",
        },
    }
    expected_remove_menu_options = {
        "ca": {
            "station_rule_remove": "Eliminar automatització",
            "station_rule_keep": "Conservar automatització",
        },
        "en": {
            "station_rule_remove": "Remove automation",
            "station_rule_keep": "Keep automation",
        },
        "es": {
            "station_rule_remove": "Eliminar automatización",
            "station_rule_keep": "Conservar automatización",
        },
    }
    automation_terms = {
        "ca": ("automatitzacions", "accions"),
        "en": ("automations", "actions"),
        "es": ("automatizaciones", "acciones"),
    }

    for language in ("ca", "en", "es"):
        options = load_translation(language)["options"]
        assert expected_steps <= set(options["step"])
        assert set(strings["error"]) == set(options["error"])
        for step_id in expected_steps:
            translated_step = options["step"][step_id]
            assert translated_step["title"]
            if step_id == "init":
                assert translated_step["menu_options"] == expected_menu_options[
                    language
                ]
                continue
            if step_id == "station_rule_remove_confirmation":
                assert translated_step["menu_options"] == (
                    expected_remove_menu_options[language]
                )
                continue
            expected_data = set(strings["step"][step_id]["data"])
            assert expected_data == set(translated_step["data"])
            assert all(translated_step["data"].values())
        collection_title, item_title, item_label = expected_titles[language]
        assert options["step"]["station_rules"]["title"] == collection_title
        assert options["step"]["station_rule"]["title"] == item_title
        assert (
            options["step"]["station_rules"]["data"]["rule_id"] == item_label
        )
        assert (
            options["step"]["station_rule"]["data"]["enabled"]
            == expected_enabled_labels[language]
        )
        description = options["step"]["station_rules"]["description"].lower()
        assert all(term in description for term in automation_terms[language])

    assert (
        load_translation("ca")["options"]["step"]["station_rule"]["data"][
            "parameter"
        ]
        == "Paràmetre de l’estació"
    )


def test_binary_sensor_names_are_affirmative_phrases_in_all_languages():
    """Make binary sensor names read naturally with their on/off state."""
    expected_names = {
        "ca": {
            "freezing": "Està glaçant",
            "raining": "Està plovent",
            "windy": "Fa vent",
            "muggy": "Fa xafogor",
        },
        "en": {
            "freezing": "It is freezing",
            "raining": "It is raining",
            "windy": "It is windy",
            "muggy": "It is muggy",
        },
        "es": {
            "freezing": "Está helando",
            "raining": "Está lloviendo",
            "windy": "Hace viento",
            "muggy": "Hace bochorno",
        },
    }

    for language, names in expected_names.items():
        binary_sensors = load_translation(language)["entity"]["binary_sensor"]
        for key, name in names.items():
            assert binary_sensors[key]["name"] == name
            assert binary_sensors[key]["state"] == {
                "on": "Sí" if language in ("ca", "es") else "Yes",
                "off": "No",
            }


def test_quota_summary_translations_exist_in_all_languages():
    """Keep the quota summary entity and its states translated everywhere."""
    expected_states = {"available", "partially_exhausted", "exhausted"}

    for language in ("ca", "en", "es"):
        translation = load_translation(language)
        summary = translation["entity"]["sensor"]["quota_summary"]
        assert summary["name"]
        assert set(summary["state"]) == expected_states
        assert all(summary["state"].values())
