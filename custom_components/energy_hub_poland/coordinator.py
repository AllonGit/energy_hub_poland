"""Data coordinator for Energy Hub Poland."""

import logging
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import EnergyHubApiClient, PSEApiClient
from .const import (
    DEFAULT_UPDATE_INTERVAL_MINUTES,
    DOMAIN,
    ERROR_BACKOFF_INTERVAL_MINUTES,
    ERROR_BACKOFF_THRESHOLD,
)

_LOGGER = logging.getLogger(__package__)

STORAGE_KEY = f"{DOMAIN}_cache"
STORAGE_VERSION = 1


class EnergyHubDataCoordinator(DataUpdateCoordinator):
    """
    Class to manage fetching Energy Hub data from PSE/TGE API.
    Handles data caching, day transitions, and basic statistics calculation.
    """

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(minutes=DEFAULT_UPDATE_INTERVAL_MINUTES),
        )
        self.api_client = EnergyHubApiClient(async_get_clientsession(hass))
        self.pse_client = PSEApiClient(async_get_clientsession(hass))
        self.store = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self._cache_loaded = False

        self._internal_data: dict[str, Any] = {
            "today": None,
            "today_date": None,
            "tomorrow": None,
            "tomorrow_date": None,
            "last_price_update": None,
            "load_actual": None,
            "load_fcst": None,
            "gen_wi": None,
            "gen_fv": None,
            "kse_pow_dem": None,
            "imb_energy": None,
        }
        self.last_update_time: datetime | None = None
        self.api_connected: bool = True
        self._error_count: int = 0
        self._last_tomorrow_event_date: date | None = None
        self.last_successful_update: datetime | None = None
        self.last_error_message: str | None = None
        self.last_error_time: datetime | None = None
        self.last_price_source: str | None = None
        self.data_status: str = "unknown"
        self.costs: dict[str, float] = dict.fromkeys(
            ["dynamic", "g11", "g12", "g12w", "g12r", "g12n", "g13"], 0.0
        )
        self.cost_breakdown: dict[str, dict[str, float]] = {
            tariff: {"energy": 0.0, "variable_fee": 0.0, "vat": 0.0, "total": 0.0}
            for tariff in ["dynamic", "g11", "g12", "g12w", "g12r", "g12n", "g13"]
        }
        self.cost_history: dict[str, dict[str, Any]] = {}
        # Accumulation starts now; _load_cache restores a persisted value.
        self.last_reset: datetime = dt_util.now().replace(microsecond=0)
        self.data = self._build_data_payload()

    def _default_internal_data(self) -> dict[str, Any]:
        """Return the default internal data payload used by the coordinator."""
        return {
            "today": None,
            "today_date": None,
            "tomorrow": None,
            "tomorrow_date": None,
            "last_price_update": None,
            "load_actual": None,
            "load_fcst": None,
            "gen_wi": None,
            "gen_fv": None,
            "kse_pow_dem": None,
            "imb_energy": None,
        }

    def _ensure_runtime_state(self) -> None:
        """Ensure all runtime attributes exist even when coordinator is created via __new__."""
        if not hasattr(self, "costs") or self.costs is None:
            self.costs = dict.fromkeys(
                ["dynamic", "g11", "g12", "g12w", "g12r", "g12n", "g13"], 0.0
            )
        if not hasattr(self, "cost_breakdown") or self.cost_breakdown is None:
            self.cost_breakdown = {
                tariff: {
                    "energy": 0.0,
                    "variable_fee": 0.0,
                    "vat": 0.0,
                    "total": 0.0,
                }
                for tariff in [
                    "dynamic",
                    "g11",
                    "g12",
                    "g12w",
                    "g12r",
                    "g12n",
                    "g13",
                ]
            }
        if not hasattr(self, "cost_history") or self.cost_history is None:
            self.cost_history = {}
        if not hasattr(self, "last_reset") or self.last_reset is None:
            self.last_reset = dt_util.now().replace(microsecond=0)
        if not hasattr(self, "_internal_data") or self._internal_data is None:
            self._internal_data = self._default_internal_data()
        else:
            self._internal_data = {
                **self._default_internal_data(),
                **self._internal_data,
            }
        if (
            not hasattr(self, "last_successful_update")
            or self.last_successful_update is None
        ):
            self.last_successful_update = None
        if not hasattr(self, "last_error_message") or self.last_error_message is None:
            self.last_error_message = None
        if not hasattr(self, "last_error_time") or self.last_error_time is None:
            self.last_error_time = None
        if not hasattr(self, "last_price_source") or self.last_price_source is None:
            self.last_price_source = None
        if not hasattr(self, "data_status") or not self.data_status:
            self.data_status = "unknown"
        if not hasattr(self, "data") or self.data is None:
            self.data = self._build_data_payload()

    def _build_data_payload(self) -> dict[str, Any]:
        """Build the coordinator payload that is exposed to entities."""
        internal_data = getattr(self, "_internal_data", self._default_internal_data())
        return {
            "today": internal_data.get("today"),
            "tomorrow": internal_data.get("tomorrow"),
            "costs": getattr(self, "costs", {}),
            "cost_breakdown": getattr(self, "cost_breakdown", {}),
            "cost_history": getattr(self, "cost_history", {}),
            "last_reset": getattr(self, "last_reset", None),
            "load_actual": internal_data.get("load_actual"),
            "load_fcst": internal_data.get("load_fcst"),
            "gen_wi": internal_data.get("gen_wi"),
            "gen_fv": internal_data.get("gen_fv"),
            "kse_pow_dem": internal_data.get("kse_pow_dem"),
            "imb_energy": internal_data.get("imb_energy"),
            "data_status": getattr(self, "data_status", "unknown"),
            "last_error": getattr(self, "last_error_message", None),
            "last_successful_update": getattr(self, "last_successful_update", None),
            "last_price_source": getattr(self, "last_price_source", None),
        }

    def _adjust_update_interval(self) -> None:
        """Adjust the coordinator update interval after repeated failures."""
        normal_interval: timedelta = timedelta(minutes=DEFAULT_UPDATE_INTERVAL_MINUTES)
        backoff_interval: timedelta = timedelta(minutes=ERROR_BACKOFF_INTERVAL_MINUTES)

        if self._error_count >= ERROR_BACKOFF_THRESHOLD:
            if self.update_interval != backoff_interval:  # type: ignore[has-type]  # mypy baseline, see #46
                _LOGGER.warning(
                    "Multiple PSE failures detected, backing off updates to %s minutes",
                    ERROR_BACKOFF_INTERVAL_MINUTES,
                )
                self.update_interval = backoff_interval
        elif self.update_interval != normal_interval:
            _LOGGER.debug(
                "Restoring normal update interval to %s minutes",
                DEFAULT_UPDATE_INTERVAL_MINUTES,
            )
            self.update_interval = normal_interval

    async def _fetch_data(self, fetch_date: date) -> dict[int, float] | None:
        """Fetch and parse price data from PGE (wrapper for tests)."""
        api_query_date = fetch_date - timedelta(days=1)
        raw_data = await self.api_client.async_get_prices(api_query_date)
        prices = self._parse_prices(raw_data)

        if prices is not None:
            self.last_update_time = dt_util.utcnow()

        return prices

    async def _fetch_pge_prices(self, fetch_date: date) -> dict[int, float] | None:
        """Fetch and parse price data from PGE DataHub (fallback)."""
        api_query_date = fetch_date - timedelta(days=1)
        _LOGGER.debug(
            "Fetching prices from PGE for %s (API query date: %s)",
            fetch_date,
            api_query_date,
        )

        raw_data = await self.api_client.async_get_prices(api_query_date)
        return self._parse_prices(raw_data)

    async def _update_pse_frequent_data(self, today_date: date) -> None:
        """Fetch frequent data (Load, Generation) from PSE."""
        load_data = await self.pse_client.get_load_data(today_date)
        gen_data = await self.pse_client.get_generation_plans(today_date)
        forecast_data = await self.pse_client.get_rce_forecast(today_date)

        if load_data:
            latest = load_data[-1]
            self._internal_data["load_actual"] = latest.get("load_actual")
            self._internal_data["load_fcst"] = latest.get("load_fcst")

        if gen_data:
            latest = gen_data[-1]
            self._internal_data["gen_wi"] = latest.get("gen_wi")
            self._internal_data["gen_fv"] = latest.get("gen_fv")
            self._internal_data["kse_pow_dem"] = latest.get("kse_pow_dem")

        if forecast_data:
            latest = forecast_data[-1]
            self._internal_data["imb_energy"] = latest.get("imb_energy")

    async def _update_pse_prices(self, today_date: date) -> None:
        """Fetch and process RCE prices from PSE with PGE fallback."""
        rce_data = await self.pse_client.get_rce_prices(today_date)
        forecast_data = await self.pse_client.get_rce_forecast(today_date)

        pse_prices = self._parse_pse_prices(rce_data, forecast_data)

        today_prices = {h: pse_prices.get((today_date, h)) for h in range(24)}
        if None in today_prices.values():
            pge_prices = await self._fetch_pge_prices(today_date)
            if pge_prices:
                for h in range(24):
                    if today_prices[h] is None:
                        today_prices[h] = pge_prices.get(h)

        if any(v is not None for v in today_prices.values()):
            self._internal_data["today"] = {
                h: v for h, v in today_prices.items() if v is not None
            }
            self._internal_data["today_date"] = today_date

        tomorrow_date = today_date + timedelta(days=1)
        tomorrow_prices = {h: pse_prices.get((tomorrow_date, h)) for h in range(24)}
        if None in tomorrow_prices.values():
            pge_prices = await self._fetch_pge_prices(tomorrow_date)
            if pge_prices:
                for h in range(24):
                    if tomorrow_prices[h] is None:
                        tomorrow_prices[h] = pge_prices.get(h)

        tomorrow_published = False
        if any(v is not None for v in tomorrow_prices.values()):
            self._internal_data["tomorrow"] = {
                h: v for h, v in tomorrow_prices.items() if v is not None
            }
            self._internal_data["tomorrow_date"] = tomorrow_date
            if tomorrow_date != self._last_tomorrow_event_date:
                tomorrow_published = True
                self._last_tomorrow_event_date = tomorrow_date

        if tomorrow_published:
            self.hass.bus.async_fire(
                "energy_hub_poland_tomorrow_prices_published",
                {
                    "tomorrow_date": tomorrow_date.isoformat(),
                    "tomorrow_price_count": len(self._internal_data["tomorrow"] or {}),
                    "tomorrow_prices": self._internal_data["tomorrow"],
                },
            )

    def _parse_pse_prices(
        self, rce_data: list | None, forecast_data: list | None
    ) -> dict[tuple[date, int], float]:
        """Parse PSE RCE and Forecast data, averaging all values per hour."""
        hourly_actuals: dict[tuple[date, int], list[float]] = {}
        hourly_forecasts: dict[tuple[date, int], list[float]] = {}

        def add_to_raw(dt_str: str, val: Any, target_dict: dict) -> None:
            if val is None:
                return
            dt = dt_util.parse_datetime(dt_str)
            if not dt:
                return
            hour = dt.hour
            d_date = dt.date()
            if dt.minute == 0 and dt.second == 0:
                hour -= 1
            if hour < 0:
                hour = 23
                d_date -= timedelta(days=1)
            key = (d_date, hour)
            if key not in target_dict:
                target_dict[key] = []
            target_dict[key].append(float(val) / 1000)

        if forecast_data:
            for item in forecast_data:
                add_to_raw(item["dtime"], item.get("cen_fcst"), hourly_forecasts)

        if rce_data:
            for item in rce_data:
                add_to_raw(item["dtime"], item.get("rce_pln"), hourly_actuals)

        def average(values: list[float]) -> float:
            return sum(values) / len(values)

        result: dict[tuple[date, int], float] = {}
        all_keys = set(hourly_actuals.keys()) | set(hourly_forecasts.keys())

        for key in all_keys:
            if key in hourly_actuals:
                result[key] = average(hourly_actuals[key])
            else:
                result[key] = average(hourly_forecasts[key])

        return result

    @callback
    def async_update_costs(
        self, delta: float, prices: dict[str, dict[str, float] | None]
    ) -> None:
        """Update accumulated costs with a new energy increment and breakdown."""
        self._ensure_runtime_state()
        legacy_keys = ["dynamic", "g11", "g12", "g12w", "g12r", "g12n", "g13"]
        for key in legacy_keys:
            if key not in self.costs:
                self.costs[key] = 0.0
            if key not in self.cost_breakdown:
                self.cost_breakdown[key] = {
                    "energy": 0.0,
                    "variable_fee": 0.0,
                    "vat": 0.0,
                    "total": 0.0,
                }

        for tariff, price_data in prices.items():
            if price_data is None:
                continue

            if isinstance(price_data, dict):
                energy_price = price_data.get("energy", 0.0)
                variable_fee = price_data.get("variable_fee", 0.0)
                vat_amount = price_data.get("vat", 0.0)
                total_price = price_data.get("total", 0.0)
            else:
                energy_price = float(price_data)
                variable_fee = 0.0
                vat_amount = 0.0
                total_price = float(price_data)

            self.costs[tariff] += delta * total_price
            breakdown = self.cost_breakdown.setdefault(
                tariff,
                {"energy": 0.0, "variable_fee": 0.0, "vat": 0.0, "total": 0.0},
            )
            breakdown["energy"] += delta * energy_price
            breakdown["variable_fee"] += delta * variable_fee
            breakdown["vat"] += delta * vat_amount
            breakdown["total"] += delta * total_price

        self.data["costs"] = self.costs
        self.data["cost_breakdown"] = self.cost_breakdown
        self.data["cost_history"] = self.cost_history
        # Local accounting changes must not postpone the next API poll.
        self.async_update_listeners()
        self.hass.async_create_task(self._save_cache())

    def _refresh_diagnostic_state(self) -> None:
        """Refresh the coordinator diagnostic status based on latest data availability."""
        self._ensure_runtime_state()
        if self.last_error_message and not self._internal_data.get("today"):
            self.data_status = "error"
            return
        if not self._internal_data.get("today"):
            self.data_status = "unavailable"
            return
        if not self._internal_data.get("last_price_update"):
            self.data_status = "stale"
            return
        age_minutes = (
            dt_util.now() - self._internal_data["last_price_update"]
        ).total_seconds() / 60
        self.data_status = "stale" if age_minutes > 180 else "ok"

    def _record_error(self, message: str) -> None:
        """Store an error message for diagnostics and UI visibility."""
        self._ensure_runtime_state()
        has_current_data = bool(self._internal_data.get("today"))
        self.api_connected = self.api_connected and has_current_data
        if self.last_error_message is None:
            self.last_error_message = str(message)[:200]
        self.last_error_time = dt_util.now()
        self._refresh_diagnostic_state()
        _LOGGER.warning("Coordinator diagnostic update: %s", message)

    async def _async_update_data(self) -> dict[str, Any]:
        """Core update method called periodically by Home Assistant."""
        self._ensure_runtime_state()
        if not self._cache_loaded:
            await self._load_cache()
            self._cache_loaded = True

        now = dt_util.now()
        poland_tz = ZoneInfo("Europe/Warsaw")
        poland_now = now.astimezone(poland_tz)
        today_date = poland_now.date()

        # Rotate cached prices before fetching: a successful fetch updates
        # today_date and would otherwise hide yesterday's tomorrow data.
        if self._internal_data.get("today_date") != today_date:
            if self._internal_data.get("tomorrow_date") == today_date:
                self._internal_data["today"] = self._internal_data["tomorrow"]
                self._internal_data["today_date"] = today_date
            else:
                self._internal_data["today"] = None
                self._internal_data["today_date"] = None
        if self._internal_data.get("tomorrow_date") != today_date + timedelta(days=1):
            self._internal_data["tomorrow"] = None
            self._internal_data["tomorrow_date"] = None

        # Compare the month, not the day: a reset missed on the 1st (HA down,
        # setup failed) still fires on the next update. Poland time throughout.
        last_reset_poland = self.last_reset.astimezone(poland_tz)
        if (poland_now.year, poland_now.month) != (
            last_reset_poland.year,
            last_reset_poland.month,
        ):
            _LOGGER.info("Monthly cost reset triggered")
            previous_month = last_reset_poland.strftime("%Y-%m")
            if any(value > 0 for value in self.costs.values()):
                self.cost_history[previous_month] = {
                    "costs": dict(self.costs),
                    "breakdown": {
                        tariff: dict(values)
                        for tariff, values in self.cost_breakdown.items()
                    },
                }
                self.cost_history = dict(sorted(self.cost_history.items())[-24:])
            self.costs = dict.fromkeys(self.costs, 0.0)

            # Reset cost_breakdown for each known tariff to avoid accumulation
            for tariff in list(self.cost_breakdown.keys()):
                self.cost_breakdown[tariff] = {
                    "energy": 0.0,
                    "variable_fee": 0.0,
                    "vat": 0.0,
                    "total": 0.0,
                }

            self.last_reset = poland_now.replace(
                hour=0, minute=0, second=0, microsecond=0
            )

        try:
            await self._update_pse_frequent_data(today_date)
            self.api_connected = True
            self._error_count = 0
        except Exception as e:
            _LOGGER.warning("Failed to fetch frequent PSE data: %s", e)
            self._record_error(f"Failed to fetch frequent PSE data: {e}")
            self._error_count += 1

        last_price_update = self._internal_data.get("last_price_update")
        needs_price_update = False

        if (
            not self._internal_data.get("today")
            or self._internal_data.get("today_date") != today_date
        ):
            needs_price_update = True
        elif poland_now.hour >= 12 and (
            len(self._internal_data.get("tomorrow") or {}) < 24
            or self._internal_data.get("tomorrow_date")
            != (today_date + timedelta(days=1))
        ):
            needs_price_update = True
        elif last_price_update:
            last_p_poland = last_price_update.astimezone(poland_tz)
            if last_p_poland.hour < 12 <= poland_now.hour:
                needs_price_update = True

        if needs_price_update:
            try:
                await self._update_pse_prices(today_date)
                self._internal_data["last_price_update"] = now
                self.last_update_time = now
                self.last_successful_update = now
                self.last_error_message = None
                self.last_error_time = None
                self.last_price_source = "pse"
                self.api_connected = True
                self._error_count = 0
            except Exception as e:
                _LOGGER.error("Failed to update PSE prices: %s", e)
                self._record_error(f"Failed to update PSE prices: {e}")
                self._error_count += 1

        self._adjust_update_interval()

        self._refresh_diagnostic_state()
        await self._save_cache()

        if not self._internal_data["today"]:
            raise UpdateFailed("No energy price data available for today")

        data = {
            "today": self._internal_data["today"],
            "tomorrow": self._internal_data["tomorrow"],
            "costs": self.costs,
            "cost_breakdown": self.cost_breakdown,
            "cost_history": self.cost_history,
            "last_reset": self.last_reset,
            "load_actual": self._internal_data.get("load_actual"),
            "load_fcst": self._internal_data.get("load_fcst"),
            "gen_wi": self._internal_data.get("gen_wi"),
            "gen_fv": self._internal_data.get("gen_fv"),
            "kse_pow_dem": self._internal_data.get("kse_pow_dem"),
            "imb_energy": self._internal_data.get("imb_energy"),
            "data_status": self.data_status,
            "last_error": self.last_error_message,
            "last_successful_update": self.last_successful_update,
            "last_price_source": self.last_price_source,
        }

        for day in ["today", "tomorrow"]:
            prices = data.get(day)
            if prices:
                avg = sum(prices.values()) / len(prices)
                data[f"{day}_avg"] = round(avg, 4)

                min_price = min(prices.values())
                min_hour = [h for h, p in prices.items() if p == min_price][0]
                data[f"{day}_min_hour"] = min_hour

                max_price = max(prices.values())
                max_hour = [h for h, p in prices.items() if p == max_price][0]
                data[f"{day}_max_hour"] = max_hour
                data[f"{day}_max_price"] = max_price

        self.data = data
        return data

    async def _load_cache(self) -> None:
        """Load previously saved data from the persistent store."""
        self._ensure_runtime_state()
        try:
            cached = await self.store.async_load()
            if cached:
                _LOGGER.debug("Loaded data from persistent cache")
                self._internal_data = {
                    "today": (
                        {int(k): v for k, v in cached.get("today", {}).items()}
                        if cached.get("today")
                        else None
                    ),
                    "today_date": (
                        date.fromisoformat(cached["today_date"])
                        if cached.get("today_date")
                        else None
                    ),
                    "tomorrow": (
                        {int(k): v for k, v in cached.get("tomorrow", {}).items()}
                        if cached.get("tomorrow")
                        else None
                    ),
                    "tomorrow_date": (
                        date.fromisoformat(cached["tomorrow_date"])
                        if cached.get("tomorrow_date")
                        else None
                    ),
                    "last_price_update": (
                        dt_util.parse_datetime(cached["last_price_update"])
                        if cached.get("last_price_update")
                        else None
                    ),
                    "load_actual": cached.get("load_actual"),
                    "load_fcst": cached.get("load_fcst"),
                    "gen_wi": cached.get("gen_wi"),
                    "gen_fv": cached.get("gen_fv"),
                    "kse_pow_dem": cached.get("kse_pow_dem"),
                    "imb_energy": cached.get("imb_energy"),
                }
                # Legacy cache may contain fabricated fallback prices. Revalidate
                # tomorrow once; preserve today's real prices and all cost data.
                if cached.get("price_cache_revision") != 1:
                    self._internal_data["tomorrow"] = None
                    self._internal_data["tomorrow_date"] = None
                    self._internal_data["last_price_update"] = None
                    today_prices = self._internal_data["today"]
                    if today_prices and all(v == 0 for v in today_prices.values()):
                        self._internal_data["today"] = None
                        self._internal_data["today_date"] = None
                if last_update := cached.get("last_update_time"):
                    self.last_update_time = dt_util.parse_datetime(last_update)
                self.api_connected = cached.get("api_connected", True)
                if saved_costs := cached.get("costs"):
                    self.costs.update(
                        {k: float(v) for k, v in saved_costs.items() if k in self.costs}
                    )
                if saved_breakdown := cached.get("cost_breakdown"):
                    for tariff, breakdown in saved_breakdown.items():
                        if tariff not in self.cost_breakdown:
                            continue
                        self.cost_breakdown[tariff].update(
                            {
                                kk: float(vv)
                                for kk, vv in breakdown.items()
                                if kk in self.cost_breakdown[tariff]
                            }
                        )
                if saved_history := cached.get("cost_history"):
                    if isinstance(saved_history, dict):
                        self.cost_history = saved_history
                if last_reset := cached.get("last_reset"):
                    self.last_reset = (
                        dt_util.parse_datetime(last_reset) or self.last_reset
                    )
                self.data_status = cached.get("data_status", self.data_status)
                self.last_error_message = cached.get("last_error")
                if cached.get("last_successful_update"):
                    self.last_successful_update = dt_util.parse_datetime(
                        cached["last_successful_update"]
                    )
                self.last_price_source = cached.get("last_price_source")
                self._refresh_diagnostic_state()

                self.data = {
                    "today": self._internal_data["today"],
                    "tomorrow": self._internal_data["tomorrow"],
                    "costs": self.costs,
                    "cost_breakdown": self.cost_breakdown,
                    "cost_history": self.cost_history,
                    "last_reset": self.last_reset,
                    "load_actual": self._internal_data["load_actual"],
                    "load_fcst": self._internal_data["load_fcst"],
                    "gen_wi": self._internal_data["gen_wi"],
                    "gen_fv": self._internal_data["gen_fv"],
                    "kse_pow_dem": self._internal_data["kse_pow_dem"],
                    "imb_energy": self._internal_data["imb_energy"],
                    "data_status": self.data_status,
                    "last_error": self.last_error_message,
                    "last_successful_update": self.last_successful_update,
                    "last_price_source": self.last_price_source,
                }
        except Exception as e:
            _LOGGER.error("Error loading cache: %s", e)

    async def _save_cache(self) -> None:
        """Save current data to the persistent store."""
        self._ensure_runtime_state()
        try:
            today_date: date | None = self._internal_data["today_date"]
            tomorrow_date: date | None = self._internal_data["tomorrow_date"]
            data_to_save = {
                "price_cache_revision": 1,
                "today": self._internal_data["today"],
                "today_date": today_date.isoformat() if today_date else None,
                "tomorrow": self._internal_data["tomorrow"],
                "tomorrow_date": tomorrow_date.isoformat() if tomorrow_date else None,
                "last_update_time": (
                    self.last_update_time.isoformat() if self.last_update_time else None
                ),
                "last_price_update": (
                    self._internal_data["last_price_update"].isoformat()
                    if self._internal_data.get("last_price_update")
                    else None
                ),
                "api_connected": self.api_connected,
                "costs": self.costs,
                "cost_breakdown": self.cost_breakdown,
                "cost_history": self.cost_history,
                "last_reset": self.last_reset.isoformat() if self.last_reset else None,
                "data_status": self.data_status,
                "last_error": self.last_error_message,
                "last_successful_update": self.last_successful_update.isoformat()
                if self.last_successful_update
                else None,
                "last_price_source": self.last_price_source,
                "load_actual": self._internal_data.get("load_actual"),
                "load_fcst": self._internal_data.get("load_fcst"),
                "gen_wi": self._internal_data.get("gen_wi"),
                "gen_fv": self._internal_data.get("gen_fv"),
                "kse_pow_dem": self._internal_data.get("kse_pow_dem"),
                "imb_energy": self._internal_data.get("imb_energy"),
            }
            await self.store.async_save(data_to_save)
        except Exception as e:
            _LOGGER.error("Error saving cache: %s", e)

    def _parse_prices(
        self, raw_data: list[dict[str, Any]] | None
    ) -> dict[int, float] | None:
        """Parse raw JSON response from PGE DataHub API into hour -> price mapping."""
        if not raw_data:
            return None

        if isinstance(raw_data, dict):
            if isinstance(raw_data.get("data"), list):
                raw_data = raw_data["data"]
            elif isinstance(raw_data.get("value"), list):
                raw_data = raw_data["value"]
            else:
                return None

        if not isinstance(raw_data, list):
            return None

        prices: dict[int, float] = {}
        poland_tz = ZoneInfo("Europe/Warsaw")
        item = {}
        try:
            for item in raw_data:
                if not isinstance(item, dict):
                    continue

                date_time = item.get("date_time") or item.get("datetime")
                if not date_time:
                    continue

                if isinstance(date_time, datetime):
                    dt = date_time
                else:
                    dt = dt_util.parse_datetime(date_time)

                if dt is None:
                    continue

                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=dt_util.UTC)

                poland_dt = dt.astimezone(poland_tz)
                hour = poland_dt.hour

                if isinstance(date_time, str) and " " in date_time:
                    try:
                        hour = int(date_time.split(" ")[1].split(":")[0])
                    except (ValueError, IndexError):
                        pass

                price_val: float | None = None
                attributes = item.get("attributes", [])
                if isinstance(attributes, list):
                    for attr in attributes:
                        if not isinstance(attr, dict):
                            continue
                        attr_name = attr.get("name") or attr.get("key")
                        if attr_name == "price":
                            price_val = attr.get("value")
                            break
                elif isinstance(attributes, dict):
                    price_val = attributes.get("price")
                    if price_val is None:
                        price_val = attributes.get("value")

                if price_val is None:
                    for key in ("price", "value", "cena", "price_mwh"):
                        if key in item:
                            price_val = item[key]
                            break

                if price_val is None:
                    continue

                try:
                    price_val = float(price_val)
                except (TypeError, ValueError):
                    continue

                normalized_price = (
                    price_val / 1000 if abs(price_val) > 10 else price_val
                )

                if not (-10000 <= normalized_price <= 10000):
                    _LOGGER.warning(
                        "Invalid price value: %s for hour %d. Skipping record.",
                        normalized_price,
                        hour,
                    )
                    continue

                prices[hour] = round(normalized_price, 4)
        except (ValueError, KeyError, TypeError) as e:
            _LOGGER.warning("Error processing price record: %s. Record: %s", e, item)
            return None

        if len(prices) != 24:
            _LOGGER.warning(
                "Received incomplete price data. Expected 24 records, got %d.",
                len(prices),
            )

        return prices if prices else None
