"""Константы интеграции RocketDocks."""

DOMAIN = "rocketdocks"

CONF_KEY = "key"
DEFAULT_PORT = 8790

PLATFORMS = ["button", "image", "sensor"]

# Сигналы диспетчера (форматируются entry_id).
SIGNAL_NEW = "rocketdocks_new_{}"        # появились новые значки: аргумент — список uid
SIGNAL_UPDATE = "rocketdocks_update_{}"  # что-то изменилось: состояние, подписи, картинки, связь
