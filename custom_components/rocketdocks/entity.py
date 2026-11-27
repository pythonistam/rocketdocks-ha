"""Общая часть сущностей: одно устройство RocketDocks, значок по постоянному uid."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, SIGNAL_NEW, SIGNAL_UPDATE
from .hub import RocketDocksHub


def unique_id(uid: str, kind: str) -> str:
    return f"{uid}_{kind}"


def uid_from_unique_id(value: str) -> tuple[str, str] | None:
    uid, sep, kind = value.rpartition("_")
    return (uid, kind) if sep and uid else None


async def async_setup_platform_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
    factory: Callable[[RocketDocksHub, str], Entity],
) -> None:
    """Сущности для всех известных значков сейчас и для каждого нового — когда он появится на панели."""
    hub: RocketDocksHub = entry.runtime_data
    created: set[str] = set()

    @callback
    def add(uids: list[str]) -> None:
        fresh = [u for u in uids if u not in created]
        created.update(fresh)
        if fresh:
            async_add_entities([factory(hub, u) for u in fresh])

    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_NEW.format(entry.entry_id), add))
    add(sorted(hub.known))


class RocketDocksEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False
    _kind = ""

    def __init__(self, hub: RocketDocksHub, uid: str) -> None:
        self.hub = hub
        self.uid = uid
        self._attr_unique_id = unique_id(uid, self._kind)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, hub.entry_id)},
            name="RocketDocks",
            manufacturer="RocketDocks",
            model="Windows dock",
            sw_version=hub.version,
            configuration_url=hub.api.base_url,
        )

    @property
    def item(self) -> dict[str, Any] | None:
        return self.hub.item(self.uid)

    @property
    def name(self) -> str | None:
        it = self.item
        if it:
            name = it.get("n") or it.get("t")
            if name:
                self.hub.names[self.uid] = name
        return self.hub.names.get(self.uid) or self.uid[:8]

    @property
    def available(self) -> bool:
        # Значок убран с панели или нет связи — сущность остаётся, но недоступна.
        return self.hub.connected and self.item is not None

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(self.hass, SIGNAL_UPDATE.format(self.hub.entry_id), self._handle_update)
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()
