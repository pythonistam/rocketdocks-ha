"""Настройка: адрес компьютера, порт и ключ веб-панели RocketDocks («Настройка панели… → Веб-панель»)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import RocketDocksApi, RocketDocksAuthError, RocketDocksError, RocketDocksForbidden
from .const import CONF_KEY, DEFAULT_PORT, DOMAIN

KEY_RE = re.compile(r"^[0-9a-fA-F]{32}$")


class RocketDocksConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def _check(self, host: str, port: int, key: str) -> tuple[str | None, dict[str, Any] | None]:
        # Одна попытка на нажатие «Отправить»: за 20 неверных ключей за 10 минут RocketDocks банит адрес.
        if not KEY_RE.match(key.strip()):
            return "bad_key_format", None
        api = RocketDocksApi(async_get_clientsession(self.hass), host, port, key)
        try:
            return None, await api.state()
        except RocketDocksAuthError:
            return "invalid_auth", None
        except RocketDocksForbidden:
            return "forbidden", None
        except RocketDocksError:
            return "cannot_connect", None

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = int(user_input[CONF_PORT])
            key = user_input[CONF_KEY].strip().lower()
            await self.async_set_unique_id(f"{host}:{port}")
            self._abort_if_unique_id_configured()
            error, _ = await self._check(host, port, key)
            if error is None:
                return self.async_create_entry(
                    title=f"RocketDocks ({host})", data={CONF_HOST: host, CONF_PORT: port, CONF_KEY: key}
                )
            errors["base"] = error
        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
                vol.Required(CONF_KEY, default=defaults.get(CONF_KEY, "")): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ключ сменили в программе («Новый ключ») — ввести новый."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            key = user_input[CONF_KEY].strip().lower()
            error, _ = await self._check(entry.data[CONF_HOST], entry.data[CONF_PORT], key)
            if error is None:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_KEY: key})
            errors["base"] = error
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_KEY): str}),
            errors=errors,
            description_placeholders={"host": entry.data[CONF_HOST]},
        )
