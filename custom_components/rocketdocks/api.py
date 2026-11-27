"""Клиент веб-сервера RocketDocks (порт 8790). Без зависимостей от Home Assistant — только aiohttp.

Эндпоинты (ключ — заголовок X-Api-Key):
  GET  /api/state            {"app","version","cols","rows","side","ver","items":[{id,u,t,n,x,y,w,h,v,d?,r?,b?}]}
  GET  /api/icon?id=&v=      PNG
  POST /api/click?id=&x=&y=  202 / 403 (WebBlock) / 404
  GET  /api/events           SSE: hello, list, icons ({"<id>": <версия>}), heartbeat
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import aiohttp


class RocketDocksError(Exception):
    """Нет связи или неожиданный ответ."""


class RocketDocksAuthError(RocketDocksError):
    """Неверный ключ (401) или адрес временно заблокирован за подбор ключа (429)."""


class RocketDocksForbidden(RocketDocksError):
    """403: адрес не из частной сети или значок запрещён в WebBlock."""


class RocketDocksApi:
    def __init__(self, session: aiohttp.ClientSession, host: str, port: int, key: str) -> None:
        self._session = session
        self._base = f"http://{host}:{port}"
        self._headers = {"X-Api-Key": key.strip().lower()}

    @property
    def base_url(self) -> str:
        return self._base

    @staticmethod
    def _check(resp: aiohttp.ClientResponse) -> None:
        if resp.status in (401, 429):
            raise RocketDocksAuthError(f"HTTP {resp.status}")
        if resp.status == 403:
            raise RocketDocksForbidden("HTTP 403")
        if resp.status >= 300:
            raise RocketDocksError(f"HTTP {resp.status}")

    async def state(self) -> dict[str, Any]:
        try:
            async with self._session.get(
                f"{self._base}/api/state", headers=self._headers, timeout=aiohttp.ClientTimeout(total=10)
            ) as resp:
                self._check(resp)
                data = await resp.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise RocketDocksError(str(err)) from err
        if not isinstance(data, dict) or data.get("app") != "RocketDocks":
            raise RocketDocksError("not a RocketDocks server")
        return data

    async def icon(self, item_id: int, version: int) -> bytes:
        try:
            async with self._session.get(
                f"{self._base}/api/icon",
                params={"id": str(item_id), "v": str(version)},
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                self._check(resp)
                return await resp.read()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise RocketDocksError(str(err)) from err

    async def click(self, item_id: int, x: float = 0.5, y: float = 0.5) -> None:
        try:
            async with self._session.post(
                f"{self._base}/api/click",
                params={"id": str(item_id), "x": f"{x:.3f}", "y": f"{y:.3f}"},
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                self._check(resp)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise RocketDocksError(str(err)) from err

    async def events(self, read_timeout: float = 45) -> AsyncIterator[tuple[str, str]]:
        """Поток SSE: выдаёт пары (событие, данные). Сервер шлёт heartbeat раз в 15 с,
        поэтому тишина дольше read_timeout — обрыв (TimeoutError)."""
        timeout = aiohttp.ClientTimeout(total=None, connect=10, sock_read=read_timeout)
        try:
            async with self._session.get(
                f"{self._base}/api/events",
                headers={**self._headers, "Accept": "text/event-stream"},
                timeout=timeout,
            ) as resp:
                self._check(resp)
                event, data = "message", []
                async for raw in resp.content:
                    line = raw.decode("utf-8", "replace").rstrip("\r\n")
                    if not line:
                        if data:
                            yield event, "\n".join(data)
                        event, data = "message", []
                    elif line.startswith(":"):
                        continue
                    elif line.startswith("event:"):
                        event = line[6:].strip()
                    elif line.startswith("data:"):
                        data.append(line[5:].lstrip())
        except (aiohttp.ClientError, TimeoutError) as err:
            raise RocketDocksError(str(err)) from err


def parse_icons(data: str) -> dict[int, int]:
    """Данные события icons: {"<id>": <версия>} -> {id: версия}."""
    try:
        raw = json.loads(data)
        return {int(k): int(v) for k, v in raw.items()}
    except (ValueError, TypeError, AttributeError):
        return {}
