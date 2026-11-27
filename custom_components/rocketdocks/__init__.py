"""RocketDocks: каждый значок панели — отдельные сущности Home Assistant (кнопка, датчик, картинка).

Все сущности — одно устройство «RocketDocks». Новый значок на панели сразу появляется в HA,
убранный — становится недоступным (удалить его можно вручную в настройках сущности).
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import RocketDocksApi, RocketDocksAuthError, RocketDocksError
from .const import CONF_KEY, PLATFORMS
from .entity import uid_from_unique_id
from .hub import RocketDocksHub

type RocketDocksConfigEntry = ConfigEntry[RocketDocksHub]


async def async_setup_entry(hass: HomeAssistant, entry: RocketDocksConfigEntry) -> bool:
    api = RocketDocksApi(
        async_get_clientsession(hass), entry.data[CONF_HOST], entry.data[CONF_PORT], entry.data[CONF_KEY]
    )
    hub = RocketDocksHub(hass, entry.entry_id, api)

    # Значки с прошлых запусков: их сущности создаются снова (недоступными, если значка уже нет на панели).
    for reg in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        parsed = uid_from_unique_id(reg.unique_id)
        if parsed:
            hub.known.add(parsed[0])
            if reg.original_name and parsed[0] not in hub.names:
                hub.names[parsed[0]] = reg.original_name

    try:
        await hub.async_start()
    except RocketDocksAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except RocketDocksError as err:
        raise ConfigEntryNotReady(str(err)) from err

    entry.runtime_data = hub
    entry.async_on_unload(hub.async_stop)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: RocketDocksConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
