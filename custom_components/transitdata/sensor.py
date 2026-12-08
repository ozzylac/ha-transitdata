from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator

from .const import CONF_MODE, CONF_NETWORK, CONF_STATION, CONF_STATION_NAME, DOMAIN

MAX_ATTR_DEPARTURES = 10


def _upcoming(data: dict[str, Any] | None) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc).timestamp()
    rows = []
    for d in (data or {}).get("departures", []):
        ts = d.get("scheduled_ts")
        if not ts or d.get("canceled"):
            continue
        expected = ts + (d.get("delay_seconds") or 0)
        if expected < now - 30:
            continue
        rows.append({**d, "expected_ts": expected})
    rows.sort(key=lambda d: d["expected_ts"])
    return rows


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    coordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([NextDepartureSensor(coordinator, entry)])


class NextDepartureSensor(CoordinatorEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_has_entity_name = True
    _attr_translation_key = "next_departure"
    _attr_icon = "mdi:bus-clock"

    def __init__(self, coordinator: DataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator)
        self._entry = entry
        self._attr_unique_id = f"{entry.data[CONF_NETWORK]}_{entry.data[CONF_MODE]}_{entry.data[CONF_STATION]}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._attr_unique_id)},
            name=entry.data.get(CONF_STATION_NAME) or entry.data[CONF_STATION],
            manufacturer="TransitData API",
            model=f"{entry.data[CONF_NETWORK]} / {entry.data[CONF_MODE]}",
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> datetime | None:
        rows = _upcoming(self.coordinator.data)
        if not rows:
            return None
        return datetime.fromtimestamp(rows[0]["expected_ts"], tz=timezone.utc)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        rows = _upcoming(self.coordinator.data)
        now = datetime.now(timezone.utc).timestamp()
        departures = [
            {
                "line": d.get("line"),
                "direction": d.get("direction"),
                "platform": d.get("platform"),
                "departure": datetime.fromtimestamp(d["expected_ts"], tz=timezone.utc).isoformat(),
                "minutes": max(0, round((d["expected_ts"] - now) / 60)),
                "delay_minutes": round((d.get("delay_seconds") or 0) / 60),
            }
            for d in rows[:MAX_ATTR_DEPARTURES]
        ]
        first = departures[0] if departures else {}
        return {
            "line": first.get("line"),
            "direction": first.get("direction"),
            "minutes": first.get("minutes"),
            "delay_minutes": first.get("delay_minutes"),
            "departures": departures,
            "attribution": (self.coordinator.data or {}).get("attribution"),
        }
