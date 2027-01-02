"""Tests for sensor logic (price sensors, cost sensors, energy delta)."""

from datetime import UTC, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.helpers.restore_state import RestoreEntity

from custom_components.energy_hub_poland import sensor as sensor_module
from custom_components.energy_hub_poland.const import (
    CONF_G12R_SETTINGS,
    CONF_OPERATION_MODE,
    CONF_PRICE_UNIT,
    DOMAIN,
    MODE_DYNAMIC,
    MODE_G12,
    MODE_G12W,
    SENSOR_TYPE_DAILY,
    SENSOR_TYPE_TOTAL_INCREASING,
    STATUS_CHEAP,
    STATUS_DYNAMIC_OPTIONS,
    STATUS_EXPENSIVE,
    STATUS_NORMAL,
    STATUS_TARIFF_OPTIONS,
    UNIT_KWH,
    UNIT_MWH,
    ZONE_OFFPEAK,
    ZONE_PEAK,
)

# Import sensor classes
from custom_components.energy_hub_poland.sensor import (
    AveragePriceSensor,
    BestUsageHourSensor,
    CurrentPriceSensor,
    EnergyConsumerEntity,
    LowestPriceHourSensor,
    MinMaxPriceSensor,
    MonthlyProjectionSensor,
    PriceStatusSensor,
    SavingsPotentialSensor,
    TariffCostSensor,
    async_setup_entry,
)
from tests.common import ENTRY_ID, SAMPLE_PRICES_TODAY

CET = timezone(timedelta(hours=1))
CEST = timezone(timedelta(hours=2))
OCT_1_2026 = datetime(2026, 10, 1, tzinfo=CEST)
OCT_15_2026 = datetime(2026, 10, 15, 12, 0, tzinfo=CEST)


def _make_entry(**data_overrides):
    return SimpleNamespace(
        entry_id=ENTRY_ID,
        data=data_overrides.get("data", {}),
        options=data_overrides.get("options", {}),
        title="Test",
    )


# ============================================================
# DynamicPriceEntity._scale_price
# ============================================================


class TestConvertPrice:
    def _make_entity(self, unit_type=UNIT_KWH):
        entry = _make_entry(data={CONF_PRICE_UNIT: unit_type})
        coord = MagicMock()
        entity = CurrentPriceSensor.__new__(CurrentPriceSensor)
        entity.coordinator = coord
        entity._config = {**entry.data, **entry.options}
        entity._price_unit = unit_type
        return entity

    def test_kwh_passthrough(self):
        entity = self._make_entity(UNIT_KWH)
        assert entity._convert_price(0.5432) == 0.5432

    def test_mwh_multiplied(self):
        entity = self._make_entity(UNIT_MWH)
        # 0.5432 * 1000 = 543.2 → rounded to 2 decimal places
        assert entity._convert_price(0.5432) == 543.2

    def test_none_returns_none(self):
        entity = self._make_entity(UNIT_KWH)
        assert entity._convert_price(None) is None


class TestCurrentG12rPriceSensor:
    def test_native_value_uses_g12r_offpeak_hours(self):
        sensor = CurrentPriceSensor.__new__(CurrentPriceSensor)
        sensor.coordinator = MagicMock()
        sensor._config = {
            CONF_G12R_SETTINGS: {"price_peak": 0.80, "price_offpeak": 0.50},
            "vat_rate": "0",
        }
        sensor._price_unit = UNIT_KWH
        sensor._tariff = "g12r"

        with patch(
            "custom_components.energy_hub_poland.sensor.dt_util.now",
            return_value=datetime(2025, 1, 15, 14, 0, tzinfo=CET),
        ):
            assert sensor.native_value == 0.5


class TestCurrentPriceSensor:
    def test_g12w_current_price_native_value(self):
        entry = _make_entry(
            data={
                CONF_PRICE_UNIT: UNIT_KWH,
                CONF_OPERATION_MODE: MODE_G12W,
                "g12w_settings": {
                    "price_peak": 0.80,
                    "price_offpeak": 0.50,
                    "hours_peak_winter": "8-14",
                },
            }
        )
        coord = MagicMock()
        coord.data = {}
        sensor = CurrentPriceSensor(coord, entry, "g12w")
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            # Saturday Jan 18, 2025 at 10:00 (offpeak)
            mock_dt.now.return_value = datetime(2025, 1, 18, 10, 0, 0, tzinfo=CET)
            assert sensor.native_value == 0.50


class TestPriceStatusSensor:
    def _make_sensor(self, prices, threshold=30):
        entry = _make_entry(data={CONF_PRICE_UNIT: UNIT_KWH})
        coord = MagicMock()
        coord.data = {"today": prices}

        sensor = PriceStatusSensor.__new__(PriceStatusSensor)
        sensor.coordinator = coord
        sensor._config = {**entry.data, **entry.options}
        sensor._price_unit = UNIT_KWH
        sensor._attr_translation_key = "price_status"
        sensor._attr_unique_id = "price_status_test"
        sensor._config["spike_threshold"] = threshold
        return sensor

    def test_status_expensive_when_price_far_above_average(self):
        sensor = self._make_sensor({0: 0.2, 1: 0.2, 2: 0.4})
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 2, 0, 0, tzinfo=CET)
            assert sensor.native_value == STATUS_EXPENSIVE

    def test_status_cheap_when_price_far_below_average(self):
        sensor = self._make_sensor({0: 0.05, 1: 0.05, 2: 0.40})
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 0, 0, 0, tzinfo=CET)
            assert sensor.native_value == STATUS_CHEAP

    def test_status_normal_when_within_threshold(self):
        sensor = self._make_sensor({0: 0.2, 1: 0.2, 2: 0.25})
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 2, 0, 0, tzinfo=CET)
            assert sensor.native_value == STATUS_NORMAL

    def test_uses_enum_device_class_for_state_options(self):
        coord = MagicMock()
        coord.data = {}
        entry_dyn = _make_entry(data={CONF_OPERATION_MODE: MODE_DYNAMIC})
        sensor_dyn = PriceStatusSensor(coord, entry_dyn)
        assert sensor_dyn._attr_device_class == SensorDeviceClass.ENUM
        assert sensor_dyn.options == STATUS_DYNAMIC_OPTIONS

        entry_g12 = _make_entry(data={CONF_OPERATION_MODE: MODE_G12})
        sensor_g12 = PriceStatusSensor(coord, entry_g12, "g12")
        assert sensor_g12._attr_device_class == SensorDeviceClass.ENUM
        assert sensor_g12.options == STATUS_TARIFF_OPTIONS

    def _make_tariff_sensor(self, tariff, settings, mode=None):
        entry = _make_entry(
            data={
                CONF_PRICE_UNIT: UNIT_KWH,
                CONF_OPERATION_MODE: mode or tariff,
                f"{tariff}_settings": settings,
            }
        )
        coord = MagicMock()
        coord.data = {}

        sensor = PriceStatusSensor.__new__(PriceStatusSensor)
        sensor.coordinator = coord
        sensor._config = {**entry.data, **entry.options}
        sensor._price_unit = UNIT_KWH
        sensor._tariff = tariff
        sensor._attr_translation_key = "price_status"
        sensor._attr_unique_id = f"price_status_{entry.entry_id}"
        return sensor

    def test_g12_status_peak_returns_peak(self):
        settings = {
            "hours_peak_winter": "8-14",
            "price_peak": 0.80,
            "price_offpeak": 0.50,
        }
        sensor = self._make_tariff_sensor("g12", settings)
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 10, 0, 0, tzinfo=CET)
            assert sensor.native_value == ZONE_PEAK

    def test_g12_status_offpeak_returns_offpeak(self):
        settings = {
            "hours_peak_winter": "8-14",
            "price_peak": 0.80,
            "price_offpeak": 0.50,
        }
        sensor = self._make_tariff_sensor("g12", settings)
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 22, 0, 0, tzinfo=CET)
            assert sensor.native_value == ZONE_OFFPEAK

    def test_g12w_status_weekend_returns_offpeak(self):
        settings = {
            "hours_peak_winter": "8-14",
            "price_peak": 0.80,
            "price_offpeak": 0.50,
        }
        sensor = self._make_tariff_sensor("g12w", settings)
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            # Saturday Jan 18, 2025 at 10:00
            mock_dt.now.return_value = datetime(2025, 1, 18, 10, 0, 0, tzinfo=CET)
            assert sensor.native_value == ZONE_OFFPEAK

    def test_g12w_status_holiday_returns_offpeak(self):
        settings = {
            "hours_peak_winter": "8-14",
            "price_peak": 0.80,
            "price_offpeak": 0.50,
        }
        sensor = self._make_tariff_sensor("g12w", settings)
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            # Nov 11, 2025 (Polish Independence Day) at 10:00
            mock_dt.now.return_value = datetime(2025, 11, 11, 10, 0, 0, tzinfo=CET)
            assert sensor.native_value == ZONE_OFFPEAK

    def test_g12w_status_weekday_peak_returns_peak(self):
        settings = {
            "hours_peak_winter": "8-14",
            "price_peak": 0.80,
            "price_offpeak": 0.50,
        }
        sensor = self._make_tariff_sensor("g12w", settings)
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            # Wednesday Jan 15, 2025 at 10:00
            mock_dt.now.return_value = datetime(2025, 1, 15, 10, 0, 0, tzinfo=CET)
            assert sensor.native_value == ZONE_PEAK

    def test_g12w_status_weekday_offpeak_returns_offpeak(self):
        settings = {
            "hours_peak_winter": "8-14",
            "price_peak": 0.80,
            "price_offpeak": 0.50,
        }
        sensor = self._make_tariff_sensor("g12w", settings)
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            # Wednesday Jan 15, 2025 at 22:00
            mock_dt.now.return_value = datetime(2025, 1, 15, 22, 0, 0, tzinfo=CET)
            assert sensor.native_value == ZONE_OFFPEAK

    def test_extra_state_attributes(self):
        sensor = self._make_tariff_sensor(
            "g12",
            {
                "hours_peak_winter": "8-14",
                "price_peak": 0.8,
                "price_offpeak": 0.5,
            },
        )
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 10, 0, 0, tzinfo=CET)
            assert sensor.extra_state_attributes == {"tariff": "g12", "zone": ZONE_PEAK}

    @pytest.mark.asyncio
    async def test_async_setup_entry_registers_price_status_for_g12_and_g12w(self):
        hass = MagicMock()
        coord = MagicMock()
        hass.data = {DOMAIN: {ENTRY_ID: coord}}

        for mode, tariff in [(MODE_G12, "g12"), (MODE_G12W, "g12w")]:
            entry = _make_entry(
                data={
                    CONF_OPERATION_MODE: mode,
                    f"{tariff}_settings": {
                        "price_peak": 0.8,
                        "price_offpeak": 0.5,
                        "hours_peak_winter": "8-14",
                    },
                }
            )
            added_entities = []

            def mock_add_entities(entities, update_before_add=True):
                added_entities.extend(entities)

            await async_setup_entry(hass, entry, mock_add_entities)
            status_sensors = [
                e for e in added_entities if isinstance(e, PriceStatusSensor)
            ]
            assert len(status_sensors) == 1
            assert status_sensors[0]._tariff == tariff


class TestBestUsageHourSensor:
    def _make_sensor(self, today_prices, tomorrow_prices=None):
        entry = _make_entry(data={CONF_PRICE_UNIT: UNIT_KWH})
        coord = MagicMock()
        coord.data = {"today": today_prices, "tomorrow": tomorrow_prices or {}}

        sensor = BestUsageHourSensor.__new__(BestUsageHourSensor)
        sensor.coordinator = coord
        sensor._config = {**entry.data, **entry.options}
        sensor._price_unit = UNIT_KWH
        sensor._attr_translation_key = "best_usage_hour"
        sensor._attr_unique_id = "best_usage_hour_test"
        return sensor

    def test_prefers_a_future_hour_today(self):
        sensor = self._make_sensor({0: 0.50, 1: 0.20, 2: 0.40})
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 0, 0, 0, tzinfo=CET)
            assert sensor.native_value == "01:00"

    def test_falls_back_to_tomorrow_when_today_is_empty(self):
        sensor = self._make_sensor({}, {0: 0.35, 1: 0.25})
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 23, 0, 0, tzinfo=CET)
            assert sensor.native_value == "01:00"

    def test_prefers_the_cheapest_future_hour_today(self):
        sensor = self._make_sensor({0: 0.50, 1: 0.20, 2: 0.40, 23: 0.10})
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 10, 0, 0, tzinfo=CET)
            assert sensor.native_value == "23:00"


class TestSavingsPotentialSensor:
    def _make_sensor(self, prices, current_hour=2):
        entry = _make_entry(data={CONF_PRICE_UNIT: UNIT_KWH})
        coord = MagicMock()
        coord.data = {"today": prices}

        sensor = SavingsPotentialSensor.__new__(SavingsPotentialSensor)
        sensor.coordinator = coord
        sensor._config = {**entry.data, **entry.options}
        sensor._price_unit = UNIT_KWH
        sensor._attr_translation_key = "savings_potential"
        sensor._attr_unique_id = "savings_potential_test"
        return sensor

    def test_returns_positive_savings_when_moving_to_cheapest_hour(self):
        sensor = self._make_sensor({0: 0.50, 1: 0.20, 2: 0.40})
        with patch("custom_components.energy_hub_poland.sensor.dt_util") as mock_dt:
            mock_dt.now.return_value = datetime(2025, 1, 15, 2, 0, 0, tzinfo=CET)
            assert sensor.native_value == 0.2

    def test_returns_none_when_prices_missing(self):
        sensor = self._make_sensor({})
        assert sensor.native_value is None


class TestTariffCostSensor:
    @pytest.mark.asyncio
    async def test_restores_own_state_even_when_other_tariffs_are_non_zero(self):
        entry = _make_entry(data={CONF_PRICE_UNIT: UNIT_KWH})
        coord = MagicMock()
        coord.data = {}
        coord.costs = {"dynamic": 12.34, "g11": 0.0}
        coord.async_set_updated_data = MagicMock()

        sensor = TariffCostSensor.__new__(TariffCostSensor)
        sensor.coordinator = coord
        sensor._config = {**entry.data, **entry.options}
        sensor._tariff = "g11"
        sensor._attr_translation_key = "cost_g11"
        sensor._attr_unique_id = "cost_g11_test"
        sensor.async_get_last_state = AsyncMock(
            return_value=SimpleNamespace(state="7.89", attributes={})
        )

        await sensor.async_added_to_hass()

        assert coord.costs["g11"] == 7.89
        coord.async_set_updated_data.assert_called_once_with(coord.data)

    @pytest.mark.parametrize("unit_type", [UNIT_KWH, UNIT_MWH])
    def test_unit_is_currency_not_price(self, unit_type):
        sensor = TariffCostSensor.__new__(TariffCostSensor)
        sensor._price_unit = unit_type
        # The stubbed SensorEntity has no device_class property; mirror HA's.
        sensor.device_class = sensor._attr_device_class

        assert sensor.device_class == SensorDeviceClass.MONETARY
        assert sensor.native_unit_of_measurement == "PLN"

    @pytest.mark.parametrize(
        ("unit_type", "expected"), [(UNIT_KWH, "PLN/kWh"), (UNIT_MWH, "PLN/MWh")]
    )
    def test_price_sensors_keep_price_unit(self, unit_type, expected):
        sensor = CurrentPriceSensor.__new__(CurrentPriceSensor)
        sensor._price_unit = unit_type
        sensor.device_class = sensor._attr_device_class

        assert sensor.native_unit_of_measurement == expected


# ============================================================
# AveragePriceSensor
# ============================================================


class TestAveragePriceSensor:
    def _make_sensor(self, day_data, day="today", unit_type=UNIT_KWH):
        entry = _make_entry(data={CONF_PRICE_UNIT: unit_type})
        coord = MagicMock()
        coord.data = {"today": day_data} if day == "today" else {"tomorrow": day_data}

        sensor = AveragePriceSensor.__new__(AveragePriceSensor)
        sensor.coordinator = coord
        sensor._config = {**entry.data, **entry.options}
        sensor._price_unit = unit_type
        sensor._day = day
        return sensor

    def test_average_of_prices(self):
        prices = {0: 0.10, 1: 0.20, 2: 0.30}
        sensor = self._make_sensor(prices)
        result = sensor.native_value
        # avg = 0.2, scale_price(0.2) = 0.2
        assert result == 0.2

    def test_full_day_average(self):
        sensor = self._make_sensor(dict(SAMPLE_PRICES_TODAY))
        result = sensor.native_value
        expected = sum(SAMPLE_PRICES_TODAY.values()) / 24
        assert result == round(expected, 4)

    def test_none_when_no_data(self):
        sensor = self._make_sensor(None)
        assert sensor.native_value is None

    def test_none_when_empty_prices(self):
        sensor = self._make_sensor({})
        assert sensor.native_value is None


# ============================================================
# CheapestHourSensor
# ============================================================


class TestLowestPriceHourSensor:
    def _make_sensor(self, day_data, day="today"):
        coord = MagicMock()
        coord.data = {day: day_data} if day_data is not None else {}

        sensor = LowestPriceHourSensor.__new__(LowestPriceHourSensor)
        sensor.coordinator = coord
        sensor._day = day
        return sensor

    def test_cheapest_hour(self):
        prices = {0: 0.50, 1: 0.30, 2: 0.40, 3: 0.35}
        sensor = self._make_sensor(prices)
        assert sensor.native_value == "01:00"

    def test_cheapest_hour_midnight(self):
        prices = {h: 0.50 + h * 0.01 for h in range(24)}
        sensor = self._make_sensor(prices)
        assert sensor.native_value == "00:00"

    def test_no_data_returns_none(self):
        coord = MagicMock()
        coord.data = None
        sensor = LowestPriceHourSensor.__new__(LowestPriceHourSensor)
        sensor.coordinator = coord
        sensor._day = "today"
        assert sensor.native_value is None

    def test_empty_prices_returns_none(self):
        sensor = self._make_sensor({})
        assert sensor.native_value is None


# ============================================================
# MinMaxPriceSensor
# ============================================================


class TestMinMaxPriceSensor:
    def _make_sensor(self, day_data, mode="min", day="today", unit_type=UNIT_KWH):
        entry = _make_entry(data={CONF_PRICE_UNIT: unit_type})
        coord = MagicMock()
        coord.data = {day: day_data}

        sensor = MinMaxPriceSensor.__new__(MinMaxPriceSensor)
        sensor.coordinator = coord
        sensor._config = {**entry.data, **entry.options}
        sensor._price_unit = unit_type
        sensor._day = day
        sensor._mode = mode
        return sensor

    def test_min_price(self):
        prices = {0: 0.50, 1: 0.30, 2: 0.40}
        sensor = self._make_sensor(prices, mode="min")
        assert sensor.native_value == 0.3

    def test_max_price(self):
        prices = {0: 0.50, 1: 0.30, 2: 0.40}
        sensor = self._make_sensor(prices, mode="max")
        assert sensor.native_value == 0.5

    def test_none_when_no_data(self):
        sensor = self._make_sensor(None, mode="min")
        assert sensor.native_value is None

    def test_none_when_empty(self):
        sensor = self._make_sensor({}, mode="min")
        assert sensor.native_value is None

    def test_attributes_single_hour(self):
        prices = {0: 0.50, 1: 0.30, 2: 0.40}
        sensor = self._make_sensor(prices, mode="min")
        attrs = sensor.extra_state_attributes
        assert attrs["hour"] == "01:00"
        assert "hours" not in attrs

    def test_attributes_multiple_hours(self):
        prices = {0: 0.30, 1: 0.30, 2: 0.40}
        sensor = self._make_sensor(prices, mode="min")
        attrs = sensor.extra_state_attributes
        assert "hours" in attrs
        assert "00:00" in attrs["hours"]
        assert "01:00" in attrs["hours"]

    def test_attributes_empty_data(self):
        sensor = self._make_sensor(None, mode="min")
        assert sensor.extra_state_attributes == {"prices": {}}


# ============================================================
# EnergyConsumerEntity._get_energy_delta
# ============================================================


class TestGetEnergyDelta:
    def _make_consumer(self, sensor_type=SENSOR_TYPE_TOTAL_INCREASING):
        entity = EnergyConsumerEntity.__new__(EnergyConsumerEntity)
        entity._sensor_type = sensor_type
        entity._last_energy_reading = None
        return entity

    def test_first_reading_returns_zero(self):
        entity = self._make_consumer()
        delta = entity._get_energy_delta(100.0)
        assert delta == 0.0
        assert entity._last_energy_reading == 100.0

    def test_total_increasing_normal_increment(self):
        entity = self._make_consumer(SENSOR_TYPE_TOTAL_INCREASING)
        entity._last_energy_reading = 100.0
        delta = entity._get_energy_delta(105.0)
        assert delta == 5.0
        assert entity._last_energy_reading == 105.0

    def test_total_increasing_decrease_ignored(self):
        entity = self._make_consumer(SENSOR_TYPE_TOTAL_INCREASING)
        entity._last_energy_reading = 100.0
        delta = entity._get_energy_delta(50.0)
        assert delta == 0.0
        assert entity._last_energy_reading == 50.0

    def test_total_increasing_same_value(self):
        entity = self._make_consumer(SENSOR_TYPE_TOTAL_INCREASING)
        entity._last_energy_reading = 100.0
        delta = entity._get_energy_delta(100.0)
        assert delta == 0.0

    def test_daily_normal_increment(self):
        entity = self._make_consumer(SENSOR_TYPE_DAILY)
        entity._last_energy_reading = 5.0
        delta = entity._get_energy_delta(8.0)
        assert delta == 3.0

    def test_daily_reset_uses_current_value(self):
        entity = self._make_consumer(SENSOR_TYPE_DAILY)
        entity._last_energy_reading = 10.0
        delta = entity._get_energy_delta(2.0)
        assert delta == 2.0
        assert entity._last_energy_reading == 2.0

    def test_daily_reset_to_zero(self):
        entity = self._make_consumer(SENSOR_TYPE_DAILY)
        entity._last_energy_reading = 10.0
        delta = entity._get_energy_delta(0.0)
        # current < last → energy_delta = current = 0.0
        assert delta == 0.0


# ============================================================
# TariffCostSensor.async_added_to_hass — state restoration
# ============================================================

ALL_TARIFFS = ("dynamic", "g11", "g12", "g12w", "g12r", "g12n", "g13")


class TestTariffCostSensorRestore:
    """Regression tests for cost-sensor state restoration.

    ``TariffCostSensor.async_added_to_hass`` calls ``async_get_last_state()``,
    which is provided by ``RestoreEntity``. If the class does not inherit it,
    every cost entity raises AttributeError while being added and ends up
    permanently ``unavailable``.
    """

    def _make_sensor(self, tariff="g11", costs=None):
        coord = MagicMock()
        coord.costs = costs if costs is not None else dict.fromkeys(ALL_TARIFFS, 0.0)
        coord.data = {"costs": coord.costs}

        sensor = TariffCostSensor.__new__(TariffCostSensor)
        sensor.coordinator = coord
        sensor._config = {}
        sensor._price_unit = UNIT_KWH
        sensor._tariff = tariff
        sensor._attr_translation_key = f"cost_{tariff}"
        sensor._attr_unique_id = f"cost_{tariff}_{ENTRY_ID}"
        return sensor

    def test_inherits_restore_entity(self):
        assert issubclass(TariffCostSensor, RestoreEntity)

    async def test_restores_previous_cost_into_coordinator(self):
        sensor = self._make_sensor("g11")
        sensor._mock_last_state = SimpleNamespace(state="12.34", attributes={})

        await sensor.async_added_to_hass()

        assert sensor.coordinator.costs["g11"] == 12.34
        sensor.coordinator.async_set_updated_data.assert_called_once()

    async def test_restores_last_reset_with_previous_cost(self):
        """The restored value's period start comes back with it (#50)."""
        sensor = self._make_sensor("g11")
        sensor._mock_last_state = SimpleNamespace(
            state="12.34", attributes={"last_reset": "2026-10-01T00:00:00+02:00"}
        )

        with patch.object(sensor_module.dt_util, "now", return_value=OCT_15_2026):
            await sensor.async_added_to_hass()

        expected = datetime(2026, 10, 1, tzinfo=timezone(timedelta(hours=2)))
        assert sensor.coordinator.costs["g11"] == 12.34
        assert sensor.coordinator.last_reset == expected
        assert sensor.coordinator.data["last_reset"] == expected

    async def test_ignores_restored_state_from_previous_month(self):
        """A stale state must not carry old costs or an old last_reset over."""
        sensor = self._make_sensor("g11")
        sensor.coordinator.last_reset = OCT_1_2026
        sensor._mock_last_state = SimpleNamespace(
            state="80.98", attributes={"last_reset": "2026-09-01T00:00:00+02:00"}
        )

        with patch.object(sensor_module.dt_util, "now", return_value=OCT_15_2026):
            await sensor.async_added_to_hass()

        assert sensor.coordinator.costs["g11"] == 0.0
        assert sensor.coordinator.last_reset == OCT_1_2026
        sensor.coordinator.async_set_updated_data.assert_not_called()

    async def test_month_check_uses_poland_time(self):
        """Sep 30 23:30 UTC is already October in Poland — same billing month."""
        sensor = self._make_sensor("g11")
        sensor._mock_last_state = SimpleNamespace(
            state="1.5", attributes={"last_reset": "2026-10-01T00:00:00+02:00"}
        )
        now = datetime(2026, 9, 30, 23, 30, tzinfo=UTC)

        with patch.object(sensor_module.dt_util, "now", return_value=now):
            await sensor.async_added_to_hass()

        assert sensor.coordinator.costs["g11"] == 1.5

    async def test_does_not_overwrite_already_accumulated_costs(self):
        costs = dict.fromkeys(ALL_TARIFFS, 0.0)
        costs["g11"] = 5.0
        sensor = self._make_sensor("g11", costs=costs)
        sensor._mock_last_state = SimpleNamespace(state="12.34", attributes={})

        await sensor.async_added_to_hass()

        assert sensor.coordinator.costs["g11"] == 5.0
        sensor.coordinator.async_set_updated_data.assert_not_called()

    async def test_ignores_unparsable_restored_state(self):
        sensor = self._make_sensor("g11")
        sensor._mock_last_state = SimpleNamespace(state="unavailable", attributes={})

        await sensor.async_added_to_hass()

        assert sensor.coordinator.costs["g11"] == 0.0
        sensor.coordinator.async_set_updated_data.assert_not_called()

    async def test_handles_no_previous_state(self):
        sensor = self._make_sensor("g11")

        await sensor.async_added_to_hass()

        assert sensor.coordinator.costs["g11"] == 0.0
        sensor.coordinator.async_set_updated_data.assert_not_called()


def test_monthly_projection_ranks_and_projects_costs():
    sensor = MonthlyProjectionSensor.__new__(MonthlyProjectionSensor)
    sensor._config = {"enabled_tariffs": ["g11", "g12", "dynamic"]}
    sensor.coordinator = MagicMock()
    sensor.coordinator.data = {
        "costs": {"g11": 60.0, "g12": 45.0, "dynamic": 90.0, "g13": 1.0}
    }

    with patch.object(sensor_module.dt_util, "now", return_value=OCT_15_2026):
        assert sensor.native_value == 93.0
        attrs = sensor.extra_state_attributes

    assert attrs["elapsed_days"] == 15
    assert attrs["month_days"] == 31
    assert attrs["ranking"][0]["tariff"] == "g12"
    assert attrs["projected_costs"]["g12"] == 93.0


@pytest.mark.parametrize("missing_day", ["today", "tomorrow"])
def test_dynamic_attributes_allow_missing_day(missing_day):
    sensor = CurrentPriceSensor.__new__(CurrentPriceSensor)
    sensor._tariff = "dynamic"
    sensor._config = {}
    sensor._price_unit = UNIT_KWH
    sensor.coordinator = MagicMock()
    sensor.coordinator.data = {"today": {0: 0.5}, "tomorrow": {0: 0.6}}
    sensor.coordinator.data[missing_day] = None
    attrs = sensor.extra_state_attributes
    assert attrs[missing_day + "_prices"] == {}
    other = "today" if missing_day == "tomorrow" else "tomorrow"
    assert len(attrs[other + "_prices"]) == 1
