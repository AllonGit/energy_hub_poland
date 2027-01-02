"""Tariff pricing helpers for Energy Hub Poland."""

from datetime import datetime
from typing import Any, NamedTuple

from .const import PROVIDER_CUSTOM, PROVIDER_ENEA, ZONE_OFFPEAK, ZONE_PEAK
from .time_helpers import _POLISH_HOLIDAYS, is_peak_time, is_summer, parse_hour_ranges

# Monthly G13active zones per Enea Operator distribution tariff, pkt 2.2.11
# (edition covering 2026). p1 = strefa zalecanego ograniczania, p2 = pozostale
# godziny doby, p3 = strefa zalecanego poboru. Zones apply every day of the week.
# Re-check against the operator tariff whenever it is republished.
_ENEA_G13_ZONES: dict[int, dict[str, str]] = {
    1: {"p1": "7-10,15-20", "p2": "6-7,10-15,20-23", "p3": "23-6"},
    2: {"p1": "7-9,16-21", "p2": "6-7,9-16,21-23", "p3": "23-6"},
    3: {"p1": "6-9,16-23", "p2": "9-10,23-6", "p3": "10-16"},
    4: {"p1": "6-9,18-23", "p2": "9-10,16-18,23-6", "p3": "10-16"},
    5: {"p1": "6-9,18-23", "p2": "17-18,23-6", "p3": "9-17"},
    6: {"p1": "6-9,18-23", "p2": "17-18,23-6", "p3": "9-17"},
    7: {"p1": "6-9,18-23", "p2": "17-18,23-6", "p3": "9-17"},
    8: {"p1": "6-9,18-23", "p2": "17-18,23-6", "p3": "9-17"},
    9: {"p1": "6-9,17-23", "p2": "9-10,16-17,23-6", "p3": "10-16"},
    10: {"p1": "7-9,16-23", "p2": "9-10,23-7", "p3": "10-16"},
    11: {"p1": "7-9,14-21", "p2": "6-7,9-14,21-23", "p3": "23-6"},
    12: {"p1": "7-10,13-20", "p2": "6-7,10-13,20-23", "p3": "23-6"},
}


class TariffPrice(NamedTuple):
    """Tariff price and active zone."""

    price: float | None
    zone: str | None = None


SUPPORTED_TARIFFS = ("dynamic", "g11", "g12", "g12w", "g12r", "g12n", "g13")


def _is_weekend_or_holiday(dt: datetime) -> bool:
    return dt.weekday() >= 5 or dt.date() in _POLISH_HOLIDAYS


def _get_peak_hours(
    dt: datetime,
    settings: dict[str, Any],
    *,
    summer_key: str,
    winter_key: str,
    default: str = "",
) -> list[tuple[int, int]]:
    hour_key = summer_key if is_summer(dt) else winter_key
    return parse_hour_ranges(settings.get(hour_key, default))


def get_current_g11_price(settings: dict[str, Any]) -> float | None:
    return settings.get("price_peak")


def get_current_g12_price(dt: datetime, settings: dict[str, Any]) -> TariffPrice:
    peak_hours = _get_peak_hours(
        dt,
        settings,
        summer_key="hours_peak_summer",
        winter_key="hours_peak_winter",
        default=settings.get("hours_peak", ""),
    )
    if is_peak_time(dt, peak_hours):
        return TariffPrice(settings.get("price_peak"), ZONE_PEAK)
    return TariffPrice(settings.get("price_offpeak"), ZONE_OFFPEAK)


def get_current_g12w_price(dt: datetime, settings: dict[str, Any]) -> TariffPrice:
    if _is_weekend_or_holiday(dt):
        return TariffPrice(settings.get("price_offpeak"), ZONE_OFFPEAK)
    return get_current_g12_price(dt, settings)


def get_current_g12r_price(dt: datetime, settings: dict[str, Any]) -> TariffPrice:
    if dt.hour >= 22 or dt.hour < 7 or 13 <= dt.hour < 16:
        return TariffPrice(settings.get("price_offpeak"), ZONE_OFFPEAK)
    return TariffPrice(settings.get("price_peak"), ZONE_PEAK)


def get_current_g12n_price(dt: datetime, settings: dict[str, Any]) -> TariffPrice:
    # PGE Dystrybucja tariff, section 2.2.7: off-peak is 1-5 Monday to Saturday
    # and all day on Sundays and public holidays. Saturdays are not discounted.
    if dt.weekday() == 6 or dt.date() in _POLISH_HOLIDAYS:
        return TariffPrice(settings.get("price_offpeak"), ZONE_OFFPEAK)
    if 1 <= dt.hour < 5:
        return TariffPrice(settings.get("price_offpeak"), ZONE_OFFPEAK)
    return TariffPrice(settings.get("price_peak"), ZONE_PEAK)


def _get_enea_g13_price(dt: datetime, settings: dict[str, Any]) -> TariffPrice:
    zones = _ENEA_G13_ZONES[dt.month]
    if is_peak_time(dt, parse_hour_ranges(zones["p1"])):
        return TariffPrice(settings.get("price_peak_1"), ZONE_PEAK)
    if is_peak_time(dt, parse_hour_ranges(zones["p2"])):
        return TariffPrice(settings.get("price_peak_2"), ZONE_PEAK)
    return TariffPrice(settings.get("price_offpeak"), ZONE_OFFPEAK)


def get_current_g13_price(
    dt: datetime,
    settings: dict[str, Any],
    provider: str = PROVIDER_CUSTOM,
) -> TariffPrice:
    """Return the current G13 price and zone for the given moment and provider.

    Enea (G13active) uses the operator's monthly zone table, valid every day of
    the week. Other providers use the seasonal (summer/winter) model with
    weekends and holidays billed as off-peak.
    """
    if provider == PROVIDER_ENEA:
        return _get_enea_g13_price(dt, settings)

    if _is_weekend_or_holiday(dt):
        return TariffPrice(settings.get("price_offpeak"), ZONE_OFFPEAK)

    p1_hours = _get_peak_hours(
        dt,
        settings,
        summer_key="hours_peak_1_summer",
        winter_key="hours_peak_1_winter",  # gitleaks:allow
        default="7-13",
    )
    p2_hours = _get_peak_hours(
        dt,
        settings,
        summer_key="hours_peak_2_summer",
        winter_key="hours_peak_2_winter",  # gitleaks:allow
        default="16-21",
    )

    if is_peak_time(dt, p1_hours):
        return TariffPrice(settings.get("price_peak_1"), ZONE_PEAK)
    if is_peak_time(dt, p2_hours):
        return TariffPrice(settings.get("price_peak_2"), ZONE_PEAK)
    return TariffPrice(settings.get("price_offpeak"), ZONE_OFFPEAK)


def get_tariff_price(
    dt: datetime,
    tariff: str,
    settings: dict[str, Any],
    provider: str = PROVIDER_CUSTOM,
    dynamic_price: float | None = None,
) -> TariffPrice:
    """Return the current price and zone through one tariff-aware entry point."""
    if tariff == "dynamic":
        return TariffPrice(dynamic_price)
    if tariff == "g11":
        return TariffPrice(get_current_g11_price(settings))
    if tariff == "g12":
        return get_current_g12_price(dt, settings)
    if tariff == "g12w":
        return get_current_g12w_price(dt, settings)
    if tariff == "g12r":
        return get_current_g12r_price(dt, settings)
    if tariff == "g12n":
        return get_current_g12n_price(dt, settings)
    if tariff == "g13":
        return get_current_g13_price(dt, settings, provider)
    return TariffPrice(None)


def find_optimal_usage_block(
    prices: dict[int, float],
    duration_hours: int = 2,
) -> tuple[list[int], float] | None:
    """Find the lowest-average continuous block of hourly prices."""
    if duration_hours < 1 or len(prices) < duration_hours:
        return None

    hours = sorted(prices)
    best_hours: list[int] | None = None
    best_average: float | None = None
    for index in range(len(hours) - duration_hours + 1):
        block = hours[index : index + duration_hours]
        if block[-1] - block[0] != duration_hours - 1:
            continue
        average = sum(prices[hour] for hour in block) / duration_hours
        if best_average is None or average < best_average:
            best_average = average
            best_hours = block

    if best_hours is None or best_average is None:
        return None
    return best_hours, round(best_average, 6)
