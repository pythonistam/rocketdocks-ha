"""Датчик значка: подпись значка (у доклета — живая: «CPU 4%», «GPU 7%»…) и атрибуты."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import RocketDocksConfigEntry
from .entity import RocketDocksEntity, async_setup_platform_entities

MAX_STATE = 255   # предел длины состояния в Home Assistant


async def async_setup_entry(
    hass: HomeAssistant, entry: RocketDocksConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    await async_setup_platform_entities(hass, entry, async_add_entities, RocketDocksSensor)


class RocketDocksSensor(RocketDocksEntity, SensorEntity):
    _kind = "sensor"

    @property
    def icon(self) -> str:
        it = self.item or {}
        return "mdi:puzzle" if it.get("d") else "mdi:application"

    @property
    def native_value(self) -> str | None:
        it = self.item
        if it is None:
            return None
        text = str(it.get("t") or "")
        return text if len(text) <= MAX_STATE else text[: MAX_STATE - 1] + "…"

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        it = self.item
        if it is None:
            return None
        return {
            "title": it.get("t"),
            "docklet": bool(it.get("d")),
            "running": bool(it.get("r")),
            "blocked": bool(it.get("b")),
            "column": it.get("x"),
            "row": it.get("y"),
            "width": it.get("w"),
            "height": it.get("h"),
            "rocketdocks_id": self.uid,
        }
