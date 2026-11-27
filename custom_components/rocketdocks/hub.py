"""Связь с RocketDocks: поток событий SSE и текущий список значков.

Опроса по таймеру нет: сервер сам сообщает об изменениях (list — список, icons — картинки).
Значки идентифицируются постоянным `u` (id между запусками программы); `id` — номер на время работы,
им пользуются запросы картинки и щелчка.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send

from .api import RocketDocksApi, RocketDocksAuthError, RocketDocksError, parse_icons
from .const import SIGNAL_NEW, SIGNAL_UPDATE

_LOGGER = logging.getLogger(__name__)

RETRY_MIN = 5
RETRY_MAX = 60
REFRESH_DELAY = 0.25   # склейка частых событий list: подписи в HA отстают не больше чем на 0,25 с


class RocketDocksHub:
    def __init__(self, hass: HomeAssistant, entry_id: str, api: RocketDocksApi) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.api = api
        self.items: dict[str, dict[str, Any]] = {}   # uid -> значок из /api/state (только те, что сейчас на панели)
        # uid, для которых есть сущности: всё, что было на панели (и в реестре HA с прошлых запусков).
        # Убранный значок остаётся здесь — его сущности становятся недоступными, а не удаляются.
        self.known: set[str] = set()
        self.names: dict[str, str] = {}              # uid -> последнее известное имя
        self.version: str | None = None
        self.connected = False
        self._task: asyncio.Task | None = None
        self._refresh_lock = asyncio.Lock()
        self._refresh_again = False
        self._pending: asyncio.Task | None = None

    # ---------- жизненный цикл ----------

    async def async_start(self) -> None:
        """Первое чтение списка (ошибка — ConfigEntryNotReady у вызывающего), затем поток событий."""
        await self._apply_state(await self.api.state())
        self.connected = True
        self._task = self.hass.async_create_background_task(self._run(), f"rocketdocks_events_{self.entry_id}")

    async def async_stop(self) -> None:
        if self._pending:
            self._pending.cancel()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _run(self) -> None:
        delay = RETRY_MIN
        while True:
            try:
                async for event, data in self.api.events():
                    if event == "hello":
                        await self.async_refresh()
                        delay = RETRY_MIN
                    elif event == "list":
                        self._schedule_refresh()
                    elif event == "icons":
                        self._apply_icons(parse_icons(data))
                # Сервер закрыл поток (перезапуск, выключение веб-панели).
                raise RocketDocksError("stream closed")
            except asyncio.CancelledError:
                raise
            except RocketDocksAuthError as err:
                _LOGGER.warning("RocketDocks: ключ не принят (%s)", err)
                delay = RETRY_MAX * 5   # не подбирать ключ: после 20 ошибок адрес банится
            except Exception as err:  # noqa: BLE001 — любой обрыв: переподключиться
                _LOGGER.debug("RocketDocks: нет связи (%s), повтор через %s с", err, delay)
            self._set_connected(False)
            await asyncio.sleep(delay)
            delay = min(delay * 2, RETRY_MAX)

    # ---------- данные ----------

    def _schedule_refresh(self) -> None:
        """Подписи доклетов меняются часто — список перечитывается не чаще раза в REFRESH_DELAY."""
        if self._pending and not self._pending.done():
            return

        async def later() -> None:
            await asyncio.sleep(REFRESH_DELAY)
            try:
                await self.async_refresh()
            except RocketDocksError as err:
                _LOGGER.debug("RocketDocks: список не прочитан (%s)", err)

        self._pending = self.hass.async_create_background_task(later(), f"rocketdocks_refresh_{self.entry_id}")

    async def async_refresh(self) -> None:
        """Перечитать /api/state. Повторные запросы во время чтения склеиваются в один."""
        if self._refresh_lock.locked():
            self._refresh_again = True
            return
        async with self._refresh_lock:
            while True:
                self._refresh_again = False
                await self._apply_state(await self.api.state())
                if not self._refresh_again:
                    break
        self._set_connected(True)

    async def _apply_state(self, state: dict[str, Any]) -> None:
        self.version = state.get("version")
        items: dict[str, dict[str, Any]] = {}
        for it in state.get("items") or []:
            uid = it.get("u")
            if uid:
                items[str(uid)] = it
        self.items = items
        new = [uid for uid in items if uid not in self.known]
        self.known.update(new)
        if new:
            async_dispatcher_send(self.hass, SIGNAL_NEW.format(self.entry_id), new)
        async_dispatcher_send(self.hass, SIGNAL_UPDATE.format(self.entry_id))

    @callback
    def _apply_icons(self, versions: dict[int, int]) -> None:
        changed = False
        for it in self.items.values():
            v = versions.get(it.get("id"))
            if v is not None and v != it.get("v"):
                it["v"] = v
                changed = True
        if changed:
            async_dispatcher_send(self.hass, SIGNAL_UPDATE.format(self.entry_id))

    @callback
    def _set_connected(self, value: bool) -> None:
        if self.connected != value:
            self.connected = value
            async_dispatcher_send(self.hass, SIGNAL_UPDATE.format(self.entry_id))

    def item(self, uid: str) -> dict[str, Any] | None:
        return self.items.get(uid)
