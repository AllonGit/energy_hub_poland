"""Tests for config_flow validation functions."""

from custom_components.energy_hub_poland.config_flow import (
    EnergyHubPolandConfigFlow,
    validate_entity_id,
    validate_hour_format,
)
from custom_components.energy_hub_poland.const import (
    CONF_PROVIDER,
    PROVIDER_PGE,
    PROVIDER_TAURON,
)

# ============================================================
# validate_hour_format
# ============================================================


class TestValidateHourFormat:
    def test_single_range(self):
        assert validate_hour_format("6-13") is True

    def test_multiple_ranges(self):
        assert validate_hour_format("6-13,15-22") is True

    def test_three_ranges(self):
        assert validate_hour_format("6-8,10-14,16-22") is True

    def test_empty_string_is_valid(self):
        assert validate_hour_format("") is True

    def test_letters_invalid(self):
        assert validate_hour_format("abc") is False

    def test_missing_end(self):
        assert validate_hour_format("6-") is False

    def test_missing_start(self):
        assert validate_hour_format("-13") is False

    def test_double_comma(self):
        assert validate_hour_format("6-13,,15-22") is False

    def test_trailing_comma(self):
        assert validate_hour_format("6-13,") is False

    def test_overlapping_ranges(self):
        assert validate_hour_format("6-13,12-15") is False

    def test_two_digit_hours(self):
        assert validate_hour_format("08-11,15-22") is True

    def test_single_digit_hours(self):
        assert validate_hour_format("8-9") is True

    def test_spaces_not_allowed(self):
        # regex doesn't allow spaces
        assert validate_hour_format("6-13, 15-22") is False


# ============================================================
# validate_entity_id
# ============================================================


class TestValidateEntityId:
    def test_valid_sensor(self):
        assert validate_entity_id("sensor.energy_total") is True

    def test_empty_is_valid(self):
        assert validate_entity_id("") is True

    def test_binary_sensor_invalid(self):
        assert validate_entity_id("binary_sensor.api") is False

    def test_no_domain(self):
        assert validate_entity_id("energy") is False

    def test_sensor_dot_something(self):
        assert validate_entity_id("sensor.x") is True

    def test_other_domain(self):
        assert validate_entity_id("switch.lamp") is False


# ============================================================
# _get_default_hours
# ============================================================


class TestDefaultPeakHours:
    def _hours(self, provider, *, summer):
        flow = EnergyHubPolandConfigFlow()
        flow.config_data = {CONF_PROVIDER: provider}
        return flow._get_default_hours(summer=summer)

    def test_pge_has_separate_summer_hours(self):
        # PGE Dystrybucja tariff, sections 2.2.6 (G12) and 2.2.8 (G12w)
        assert self._hours(PROVIDER_PGE, summer=True) == "6-15,17-22"
        assert self._hours(PROVIDER_PGE, summer=False) == "6-13,15-22"

    def test_provider_without_summer_hours_uses_common_default(self):
        assert self._hours(PROVIDER_TAURON, summer=True) == "6-13,15-22"
