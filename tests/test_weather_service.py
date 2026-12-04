"""
Unit Tests for Weather Service Layer
"""

import pytest
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from weather_service import OpenMeteoAndRainViewerProvider

def test_wmo_weathercode_interpretation():
    """Verify standard WMO codes map to clear text."""
    provider = OpenMeteoAndRainViewerProvider()
    assert provider._interpret_wmo_code(0) == "Clear sky"
    assert provider._interpret_wmo_code(3) == "Overcast"
    assert provider._interpret_wmo_code(61) == "Moderate Rain"
    assert provider._interpret_wmo_code(65) == "Heavy Rain"
    assert provider._interpret_wmo_code(95) == "Thunderstorm"

def test_validation_and_normalization():
    """Verify raw API structure normalizes to standard units."""
    provider = OpenMeteoAndRainViewerProvider()
    sample_raw = {
        "current": {
            "temperature_2m": 29.4,
            "relative_humidity_2m": 72.0,
            "precipitation": 3.8,
            "wind_speed_10m": 12.5,
            "wind_direction_10m": 190,
            "weather_code": 61,
            "time": "2026-11-04T10:00:00Z"
        },
        "hourly": {
            "precipitation_probability": [80, 75, 40]
        }
    }

    norm = provider._validate_and_normalize(sample_raw, 20.0059, 73.7898)
    assert norm["is_valid"] is True
    assert norm["temperature"] == 29.4
    assert norm["precipitation"] == 3.8
    assert norm["precipitation_probability"] == 80
    assert norm["condition_description"] == "Moderate Rain"

def test_safe_fallback():
    """Verify fallback structure when network fails."""
    provider = OpenMeteoAndRainViewerProvider()
    fallback = provider._build_safe_fallback(20.0, 73.0, "Connection timeout")
    assert fallback["is_valid"] is False
    assert fallback["precipitation"] == 0.0
    assert "timeout" in fallback["error"]

def test_current_hour_probability_matching():
    """Verify current-hour probability is matched by timestamp rather than always index 0."""
    provider = OpenMeteoAndRainViewerProvider()
    sample_raw = {
        "current": {
            "temperature_2m": 30.0,
            "relative_humidity_2m": 68.0,
            "precipitation": 2.8,
            "wind_speed_10m": 10.0,
            "wind_direction_10m": 180,
            "weather_code": 61,
            "time": "2026-11-25T14:15"
        },
        "hourly": {
            "time": ["2026-11-25T12:00", "2026-11-25T13:00", "2026-11-25T14:00"],
            "precipitation_probability": [10, 25, 82]
        }
    }
    norm = provider._validate_and_normalize(sample_raw, 20.0, 73.7)
    assert norm["precipitation_probability"] == 82

def test_upcoming_rain_lookahead_1_to_2_hours():
    """Verify lookahead captures >=70% rain arriving in +1h even when current hour is dry."""
    provider = OpenMeteoAndRainViewerProvider()
    sample_raw = {
        "current": {
            "temperature_2m": 29.0,
            "relative_humidity_2m": 65.0,
            "precipitation": 0.0,
            "wind_speed_10m": 8.0,
            "wind_direction_10m": 180,
            "weather_code": 2,
            "time": "2026-12-04T14:00"
        },
        "hourly": {
            "time": ["2026-12-04T14:00", "2026-12-04T15:00", "2026-12-04T16:00"],
            "precipitation_probability": [15, 85, 60],
            "precipitation": [0.0, 3.5, 1.2]
        }
    }
    norm = provider._validate_and_normalize(sample_raw, 20.0, 73.7)
    assert norm["precipitation_probability"] == 15
    assert norm["upcoming_precipitation_probability"] == 85
    assert norm["upcoming_precipitation_rate"] == 3.5
    assert norm["expected_rain_in_hours"] == 1

