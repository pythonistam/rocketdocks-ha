# RocketDocks для Home Assistant

Интеграция Home Assistant для программы-панели RocketDocks (Windows): каждый значок панели —
отдельные сущности одного устройства «RocketDocks», их можно ставить на дашборд по одной.

- `button.rocketdocks_<имя>` — нажатие = щелчок по значку;
- `sensor.rocketdocks_<имя>` — подпись значка (у доклета живая: «CPU 4%»), атрибуты `docklet`, `running`, место в сетке;
- `image.rocketdocks_<имя>` — картинка значка (не чаще раза в 5 с).

Связь — поток событий веб-панели RocketDocks (`/api/events`), без опроса: новый значок появляется сразу,
убранный становится недоступным (удалить — вручную в настройках сущности).

## Установка

1. В RocketDocks: «Настройка панели… → Веб-панель» — включить, разрешить в брандмауэре, скопировать ключ.
2. HACS → ⋮ → «Пользовательские репозитории» → `https://github.com/pythonistam/rocketdocks-ha`, тип «Интеграция».
3. Найти RocketDocks → «Скачать» → перезапустить Home Assistant.
4. «Настройки → Устройства и службы → Добавить интеграцию → RocketDocks»: адрес ПК, порт (8790), ключ.

Нужна версия RocketDocks с полем `u` в `/api/state` (постоянный id значка).
Обновления: каждый push в `main` с изменениями `custom_components/` выпускает GitHub Release с новой версией
(`.github/workflows/release.yml`), HACS показывает его в «Настройки → Обновления».

Боковая вкладка со всей панелью — отдельный аддон: https://github.com/pythonistam/rocketdocks-ha-addon
