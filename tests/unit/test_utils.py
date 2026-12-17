"""Tests for utility functions."""
import sys
import os
from unittest.mock import patch
import math
import pytest

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from custom_components.meteocat_community_edition.utils import (
    calculate_dew_point,
    calculate_utci,
    convert_state_value,
    get_utci_category_key,
    get_utci_icon,
)


def test_calculate_dew_point():
    """Test Magnus dew point calculation and boundary conditions."""
    assert calculate_dew_point(20, 50) == pytest.approx(9.26, abs=0.02)
    assert calculate_dew_point(20, 100) == pytest.approx(20)
    assert calculate_dew_point(25, 0) is None
    assert calculate_dew_point(25, 101) is None
    assert calculate_dew_point(float("nan"), 50) is None


@pytest.mark.parametrize(
    ("value", "source_unit", "target_unit", "expected"),
    [
        ("68", "°F", "°C", 20),
        ("10", "m/s", "km/h", 36),
        ("101325", "Pa", "hPa", 1013.25),
    ],
)
def test_convert_state_value_converts_supported_units(
    value, source_unit, target_unit, expected
):
    """Configured weather inputs are normalized to their declared native units."""
    from types import SimpleNamespace

    state = SimpleNamespace(
        state=value,
        attributes={"unit_of_measurement": source_unit},
    )

    assert convert_state_value(state, target_unit) == pytest.approx(expected)


def test_convert_state_value_returns_none_for_incompatible_units():
    """Invalid source units do not produce plausible but incorrectly labelled data."""
    from types import SimpleNamespace

    state = SimpleNamespace(
        state="20",
        attributes={"unit_of_measurement": "widgets"},
    )

    assert convert_state_value(state, "°C") is None


@pytest.mark.parametrize("value", ["nan", "inf", "-inf"])
def test_convert_state_value_rejects_non_finite_values(value):
    """Non-finite entity states must not propagate into weather attributes."""
    from types import SimpleNamespace

    state = SimpleNamespace(state=value, attributes={})

    assert convert_state_value(state, "°C") is None


def test_calculate_utci():
    """Test UTCI calculation."""
    # Test case 0: Specific expert verification point (Bröde et al. 2012)
    # T=9, RH=70%, V=3.31 km/h (~0.92m/s)
    # Previous AAT result: ~7.0
    # Standard Bröde result: ~9.35 (PyThermalComfort)
    # Note: User provided table suggests 7.6, which matches RH=0. 
    # We stick to the official polynomial which yields ~9.4 with humidity effect.
    result_expert = calculate_utci(9.0, 70, 3.31)
    assert 9.2 <= result_expert <= 9.5

    # Test case 1: Normal conditions
    # T=20, H=50, V=10 km/h (2.77 m/s)
    # UTCI should be lower than T due to wind
    result = calculate_utci(20, 50, 10)
    assert 15 < result < 20 
    
    # Test case 2: Zero wind (clamped to 0.5 m/s)
    # T=20, H=50, V=0
    result_calm = calculate_utci(20, 50, 0)
    assert 19 < result_calm < 22
    
    # Verify wind cooling effect
    # With wind (10km/h) should be cooler than no wind
    assert result < result_calm

def test_calculate_utci_exception():
    """Test UTCI calculation exception handling."""
    # Force an exception (OverflowError for instance)
    with patch("custom_components.meteocat_community_edition.utils.math.exp", side_effect=OverflowError):
        # Should return temperature input on error
        assert calculate_utci(20, 50, 10) == 20


@pytest.mark.parametrize(
    "values",
    [
        (float("nan"), 50, 5),
        (20, float("inf"), 5),
        (20, 50, float("-inf")),
    ],
)
def test_calculate_utci_rejects_non_finite_values(values):
    """Invalid environmental readings must not produce plausible UTCI values."""
    assert calculate_utci(*values) is None

def test_get_utci_category_key_ranges():
    """Test all UTCI category ranges."""
    assert get_utci_category_key(50) == "stress_extreme_heat"      # > 46
    assert get_utci_category_key(46.1) == "stress_extreme_heat"
    
    assert get_utci_category_key(46) == "stress_very_strong_heat"  # > 38 and <= 46
    assert get_utci_category_key(39) == "stress_very_strong_heat"
    assert get_utci_category_key(38.1) == "stress_very_strong_heat"
    
    assert get_utci_category_key(38) == "stress_strong_heat"       # > 32 and <= 38
    assert get_utci_category_key(33) == "stress_strong_heat"
    
    assert get_utci_category_key(32) == "stress_moderate_heat"     # > 26 and <= 32
    assert get_utci_category_key(27) == "stress_moderate_heat"
    
    assert get_utci_category_key(26) == "comfort_no_stress"        # >= 9 and <= 26
    assert get_utci_category_key(9) == "comfort_no_stress"
    
    assert get_utci_category_key(8.9) == "stress_moderate_cold"    # >= 0 and < 9
    assert get_utci_category_key(0) == "stress_moderate_cold"
    
    assert get_utci_category_key(-0.1) == "stress_strong_cold"     # >= -13 and < 0
    assert get_utci_category_key(-13) == "stress_strong_cold"
    
    assert get_utci_category_key(-13.1) == "stress_very_strong_cold" # >= -27 and < -13
    assert get_utci_category_key(-27) == "stress_very_strong_cold"
    
    assert get_utci_category_key(-27.1) == "stress_extreme_cold"   # < -27
    assert get_utci_category_key(-30) == "stress_extreme_cold"

def test_get_utci_icon_coverage():
    """Test icon generation for coverage if logic exists."""
    # Assuming get_utci_icon mirrors logic or has ranges
    assert get_utci_icon(30) is not None
