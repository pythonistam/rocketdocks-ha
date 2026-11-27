"""Кнопка значка: нажатие — щелчок по значку на панели (как мышью, в центр значка)."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import RocketDocksConfigEntry
from .api import RocketDocksError, RocketDocksForbidden
from .entity import RocketDocksEntity, async_setup_platform_entities


async def async_setup_entry(
    hass: HomeAssistant, entry: RocketDocksConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    await async_setup_platform_entities(hass, entry, async_add_entities, RocketDocksButton)


class RocketDocksButton(RocketDocksEntity, ButtonEntity):
    _kind = "button"
    _attr_icon = "mdi:gesture-tap"

    async def async_press(self) -> None:
        it = self.item
        if it is None:
            raise HomeAssistantError(f"{self.name}: значка нет на панели")
        try:
            await self.hub.api.click(int(it["id"]))
        except RocketDocksForbidden as err:
            raise HomeAssistantError(f"{self.name}: щелчок запрещён в настройках RocketDocks (WebBlock)") from err
        except RocketDocksError as err:
            # id мог смениться после перезапуска программы — перечитать список и повторить один раз.
            await self.hub.async_refresh()
            it = self.item
            if it is None:
                raise HomeAssistantError(f"{self.name}: нет связи с RocketDocks ({err})") from err
            try:
                await self.hub.api.click(int(it["id"]))
            except RocketDocksError as err2:
                raise HomeAssistantError(f"{self.name}: нет связи с RocketDocks ({err2})") from err2
