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
    # Get the absolute path to the custom_components directory
    test_dir = os.path.dirname(__file__)
    project_root = os.path.dirname(os.path.dirname(test_dir))
    component_dir = os.path.join(project_root, "custom_components", "meteocat_community_edition")
    
    path = os.path.join(component_dir, "translations", f"{lang}.json")
    
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def test_options_flow_description_content():
    """Test that options flow description is correct and does not contain 'advanced options'."""
    
    # Catalan
    ca = load_translation("ca")
    desc_ca = ca["options"]["step"]["station_settings"]["description"]
    assert desc_ca == "ATENCIÓ: Com més hores d'actualització, prediccions i avisos activis, més quota consumiràs i potser no arribes a final de mes.\n\nIndica a quines hores vols que s'actualitzi:"
    assert "opcions avançades" not in desc_ca
    
    # Spanish
    es = load_translation("es")
    desc_es = es["options"]["step"]["station_settings"]["description"]
    assert desc_es == "Indica a qué horas quieres que se actualice.\n\nATENCIÓN: Cuantas más horas de actualización y más tipos de predicción actives, más cuota se consumirá. Si el consumo es demasiado alto, es posible que la cuota mensual no llegue a final de mes. Los avisos SMP realizan una consulta adicional diaria a las 07:00 si se activan."
    assert "opciones avanzadas" not in desc_es
    
    # English
    en = load_translation("en")
    desc_en = en["options"]["step"]["station_settings"]["description"]
    assert desc_en == "Indicate at what times you want it to update:\n\nATTENTION: The more update times and forecast types you enable, the more quota will be consumed. If consumption is too high, your monthly quota may run out before the end of the month. SMP alerts make one additional request daily at 07:00 when enabled."
    assert "advanced options" not in desc_en


def test_options_flow_title_content():
    """Test that options flow title is correct for external station configuration."""
    
    # Catalan
    ca = load_translation("ca")
    title_ca = ca["options"]["step"]["station_settings"]["title"]
    assert title_ca == "Actualitzacions automàtiques de prediccions"
    
    # Spanish
    es = load_translation("es")
    title_es = es["options"]["step"]["station_settings"]["title"]
    assert title_es == "Actualizaciones automáticas de predicciones"
    
    # English
    en = load_translation("en")
    title_en = en["options"]["step"]["station_settings"]["title"]
    assert title_en == "Automatic Forecast Updates"


def test_update_times_title_and_description():
    """Test that update_times step has correct title and empty description."""
    
    # Catalan
    ca = load_translation("ca")
    title_ca = ca["config"]["step"]["update_times"]["title"]
    desc_ca = ca["config"]["step"]["update_times"]["description"]
    assert title_ca == "Actualitzacions automàtiques de prediccions"
    assert desc_ca == "ATENCIÓ: Com més hores d'actualització, prediccions i avisos activis, més quota consumiràs i potser no arribes a final de mes.\n\nIndica a quines hores vols que s'actualitzi:"
    
    # Spanish
    es = load_translation("es")
    title_es = es["config"]["step"]["update_times"]["title"]
    desc_es = es["config"]["step"]["update_times"]["description"]
    assert title_es == "Actualizaciones automáticas de predicciones"
    assert desc_es == "Indica a qué horas quieres que se actualice.\n\nATENCIÓN: Cuantas más horas de actualización y más tipos de predicción actives, más cuota se consumirá. Si el consumo es demasiado alto, es posible que la cuota mensual no llegue a final de mes. Los avisos SMP realizan una consulta adicional diaria a las 07:00 si se activan."
    
    # English
    en = load_translation("en")
    title_en = en["config"]["step"]["update_times"]["title"]
    desc_en = en["config"]["step"]["update_times"]["description"]
    assert title_en == "Automatic Forecast Updates"
    assert desc_en == "Indicate at what times you want it to update:\n\nATTENTION: The more update times and forecast types you enable, the more quota will be consumed. If consumption is too high, your monthly quota may run out before the end of the month. SMP alerts make one additional request daily at 07:00 when enabled."


def test_condition_mapping_custom_texts():
    """Test that condition mapping custom step has correct texts."""
    
    # Catalan
    ca = load_translation("ca")
    title_ca = ca["config"]["step"]["condition_mapping_custom"]["title"]
    desc_ca = ca["config"]["step"]["condition_mapping_custom"]["description"]
    entity_label_ca = ca["config"]["step"]["condition_mapping_custom"]["data"]["local_condition_entity"]
    # Check one of the condition fields instead of custom_condition_mapping
    condition_sunny_ca = ca["config"]["step"]["condition_mapping_custom"]["data"]["sunny"]
    
    assert title_ca == "Configura el mapeig de la condició climàtica"
    assert desc_ca == "Selecciona el sensor que té la condició climàtica numèrica i configura el mapeig que es farà servir. Pots especificar múltiples valors separats per comes.\n\nExemple: si el teu sensor local retorna 1 per assolellat, 2 per parcialment ennuvolat i 3 o 4 per plujós, omple: \nAssolellat: 1\nParcialment ennuvolat: 2\nPlujós: 3, 4"
    assert entity_label_ca == "Sensor que indica la condició climàtica"
    assert condition_sunny_ca == "Assolellat"
    
    # Spanish
    es = load_translation("es")
    title_es = es["config"]["step"]["condition_mapping_custom"]["title"]
    desc_es = es["config"]["step"]["condition_mapping_custom"]["description"]
    entity_label_es = es["config"]["step"]["condition_mapping_custom"]["data"]["local_condition_entity"]
    condition_sunny_es = es["config"]["step"]["condition_mapping_custom"]["data"]["sunny"]
    
    assert title_es == "Configuración del mapeo de la condición climática"
    assert desc_es == "Selecciona el sensor que indica el valor de la condición y configura el mapeo a utilizar. Puedes especificar múltiples valores separados por comas.\n\nEjemplo: si tu sensor local devuelve 1 para soleado, 2 para parcialmente nublado y 3 o 4 para lluvioso, rellena:\nSoleado: 1\nParcialmente nublado: 2\nLluvioso: 3, 4"
    assert entity_label_es == "Sensor que indica la condición"
    assert condition_sunny_es == "Soleado"
    
    # English
    en = load_translation("en")
    title_en = en["config"]["step"]["condition_mapping_custom"]["title"]
    desc_en = en["config"]["step"]["condition_mapping_custom"]["description"]
    entity_label_en = en["config"]["step"]["condition_mapping_custom"]["data"]["local_condition_entity"]
    condition_sunny_en = en["config"]["step"]["condition_mapping_custom"]["data"]["sunny"]
    
    assert title_en == "Configure Weather Condition Mapping"
    assert desc_en == "Select the sensor that contains the condition value and configure the mapping to use. You can enter multiple values separated by commas.\n\nExample: if your local sensor returns 1 for sunny, 2 for partly cloudy and 3 or 4 for rainy, fill in:\nSunny: 1\nPartly cloudy: 2\nRainy: 3, 4"
    assert entity_label_en == "Sensor that indicates the condition"
    assert condition_sunny_en == "Sunny"


def test_required_field_error_translation():
    """Test that required field error message exists in all languages."""
    
    # Catalan
    ca = load_translation("ca")
    required_ca = ca["config"]["error"]["required"]
    assert required_ca == "Aquest camp és obligatori"
    
    # Spanish
    es = load_translation("es")
    required_es = es["config"]["error"]["required"]
    assert required_es == "Este campo es obligatorio"
    
    # English
    en = load_translation("en")
    required_en = en["config"]["error"]["required"]
    assert required_en == "This field is required"
