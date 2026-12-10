# Карта интеграции с существующим проектом

## Подтверждённые точки повторного использования

| Область | Существующий компонент | Роль в игре |
|---|---|---|
| Telegram transport | `bot.py`, текущий polling/application | Один бот и один процесс; игровой router подключается к текущему update pipeline |
| Кнопки | InlineKeyboard handlers в `bot.py` | Callback actions для выборов, меню инвентаря и паузы |
| AI provider | `ai_gateway.py`, `ai_orchestrator.py`, `openrouter_policy.py`, `provider_resilience.py` | Только дополнительная интерпретация свободного текста и необязательная вариативность |
| Persona/voice | `bot/SKAZ_PERSONA.md`, `bot/SKAZ_VOICE.md` | Единый характер и речь Сказа |
| Canon retrieval | `lore/`, текущие lore retrieval modules | Справка по книжному миру; не менять книжные рукописи |
| Creative retrieval | `creative_context.py`, `creative_life.py`, `creative/` | Поиск сценариев, runtime blocks и creative context |
| Persistent story memory | `storage.py`, creative story tables, `canon_history.py` | Изучить существующую схему; не создавать дубль до оценки |
| World simulation | `world.py`, `living_world.py`, `npc_life.py`, `npc_goals.py` | Погода/состояние мира/самостоятельная жизнь NPC, если это применимо к игре |
| Existing adventure | `adventures.py` | Изучить механику и пригодность, не путать ежедневную биографию с отдельным прохождением игрока |
| Inventory/economy | `shop.py` + таблицы `skaz_shop_*` | Переиспользовать только после проверки, так как текущая лавка — личная система Сказа, не инвентарь игрока |
| Tests | `tests/`, `eval/` | Создать отдельные deterministic tests и сценарии игры; не вызывать live APIs в CI |

## Запрещённые короткие пути

- Не запускать второй Telegram polling/application.
- Не создавать второго Telegram bot token или дублирующий конфиг.
- Не делать прямые изменения в таблицах существующей личной памяти, чтобы хранить игровой прогресс.
- Не переиспользовать `skaz_shop_inventory` как инвентарь каждого игрока.
- Не записывать игровой эпизод как личное событие Сказа, если он относится к отдельному прохождению игрока и не является общей частью биографии.
- Не использовать creative retrieval как доказательство, что сценарий уже произошёл.
- Не отдавать модели прямую запись в SQLite или право выбирать необратимый исход без проверки.
- Не добавлять API ключи, Telegram IDs или игровые переписки в код/тесты/логи.

## Предварительная архитектура пакета

Предлагаемые будущие модули (названия предварительные, уточнить после полного dependency audit):

- `telegram_game/models.py` — типы сессии, сцены, выбора, предмета, события.
- `telegram_game/engine.py` — переходы состояний и валидатор действий.
- `telegram_game/repository.py` — операции чтения/записи игровых данных через существующую SQLite инфраструктуру.
- `telegram_game/content.py` — загрузка/валидация авторских сцен.
- `telegram_game/router.py` — команды и callback routing, без отдельного Telegram application.
- `telegram_game/presentation.py` — форматирование сообщений, кнопок и игровых карточек.
- `telegram_game/ai_bridge.py` — необязательный слой интерпретации свободного текста через существующий gateway.
- `tests/test_telegram_game_*.py` — изолированные тесты.

Не создавать все модули заранее, пока не изучены зависимости и существующие функции.

## Следующий технический шаг

Полностью проследить в коде один update: Telegram handler → user/chat identity → message deduplication → response routing → storage → inline callback handling. Затем решить, где игровой режим перехватывает update и как гарантируется изоляция от обычной переписки.
