"""Картинка значка: та же, что на панели (PNG), обновляется при каждой смене (событие icons)."""

from __future__ import annotations

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from . import RocketDocksConfigEntry
from .api import RocketDocksError
from .entity import RocketDocksEntity, async_setup_platform_entities
from .hub import RocketDocksHub

# Доклеты перерисовываются часто: новая картинка в HA — не чаще раза в MIN_INTERVAL с (как на панели),
# чтобы не засорять историю (recorder) и не гонять PNG по сети.
MIN_INTERVAL = 1.0


async def async_setup_entry(
    hass: HomeAssistant, entry: RocketDocksConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    await async_setup_platform_entities(
        hass, entry, async_add_entities, lambda hub, uid: RocketDocksImage(hass, hub, uid)
    )


class RocketDocksImage(RocketDocksEntity, ImageEntity):
    _kind = "image"
    _attr_content_type = "image/png"

    def __init__(self, hass: HomeAssistant, hub: RocketDocksHub, uid: str) -> None:
        RocketDocksEntity.__init__(self, hub, uid)
        ImageEntity.__init__(self, hass)
        self._shown: tuple[int, int] | None = self._current()   # (id, версия) картинки, о которой знает HA
        self._cache: tuple[tuple[int, int], bytes] | None = None
        self._attr_image_last_updated = dt_util.utcnow()
        self._later = None   # отложенное обновление (отмена — вызов)

    def _current(self) -> tuple[int, int] | None:
        it = self.item
        return (int(it["id"]), int(it.get("v") or 0)) if it else None

    @callback
    def _handle_update(self) -> None:
        cur = self._current()
        if cur is not None and cur != self._shown and self._later is None:
            wait = MIN_INTERVAL - (dt_util.utcnow() - self._attr_image_last_updated).total_seconds()
            if wait > 0:
                self._later = async_call_later(self.hass, wait, self._delayed)
            else:
                self._shown = cur
                self._attr_image_last_updated = dt_util.utcnow()   # браузер перезапросит картинку
        self.async_write_ha_state()

    @callback
    def _delayed(self, _now) -> None:
        self._later = None
        self._handle_update()

    async def async_will_remove_from_hass(self) -> None:
        if self._later:
            self._later()
            self._later = None

    async def async_image(self) -> bytes | None:
        cur = self._current()
        if cur is None:
            return self._cache[1] if self._cache else None
        if self._cache and self._cache[0] == cur:
            return self._cache[1]
        try:
            data = await self.hub.api.icon(*cur)
        except RocketDocksError:
            return self._cache[1] if self._cache else None
        self._cache = (cur, data)
        return data
