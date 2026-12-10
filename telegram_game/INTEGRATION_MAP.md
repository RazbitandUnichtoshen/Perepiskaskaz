# Карта интеграции с существующим проектом

## Подтверждённые точки повторного использования

| Область | Существующий компонент | Роль в игре |
|---|---|---|
| Telegram transport | `bot.py`, текущий polling/application | Один бот и один процесс; игровой router подключается к текущему update pipeline |
| Кнопки | InlineKeyboard handlers в `bot.py` | Callback actions для выборов, меню инвентаря и паузы |
| AI provider | `ai_gateway.py`, `ai_orchestrator.py`, `openrouter_policy.py`, `provider_resilience.py` | Только дополнительная интерпретация свободного текста и необязательная вариативность |
| Persona/voice | `bot/SKAZ_PERSONA.md`, `bot/SKAZ_VOICE.md` | Единый характер и речь Сказа |
| Canon retrieval | `lore/`, текущие lore retrieval modules | Справка по книжному миру; не менять книжные рукописи |
| Creative retrieval | `creative_context.py`, `creative_life.py`, `creative/` | `creative_context.py` рекурсивно индексирует Markdown и обновляет список файлов при появлении новых; `creative_life.py` загружает только валидные `SKAZ_LIFE_STORY` blocks. Это личная линия одного Сказа, не player-scoped game engine. |
| Persistent story memory | `storage.py`, `skaz_creative_story_*`, `canon_history.py` | Текущие `skaz_creative_story_state/events/npc_effects/world_events` keyed по `story_id`, не по Telegram player; нельзя применять для независимых игровых сохранений напрямую. `canon_history.py` также изучить до решения о границах. |
| World simulation | `world.py`, `living_world.py`, `npc_life.py`, `npc_goals.py` | Погода/состояние мира/самостоятельная жизнь NPC, если это применимо к игре |
| Existing adventure | `adventures.py` | Изучить механику и пригодность, не путать ежедневную биографию с отдельным прохождением игрока |
| Inventory/economy | `shop.py` + таблицы `skaz_shop_*` | Переиспользовать только после проверки, так как текущая лавка — личная система Сказа, не инвентарь игрока |
| Game core | telegram_game/models.py, engine.py, content.py | Реализованы типы кампании/сессии, валидация переходов, whitelist эффектов, точное сопоставление authored aliases и fail-closed загрузка JSON. Core не зависит от Telegram или AI. |
| Game persistence | telegram_game/repository.py | Отдельные таблицы telegram_game_sessions и telegram_game_events, ключ (player_id, campaign_id), version check и unique receipt (player_id, campaign_id, update_id). Пока функции получают SQLite connection извне и не подключены к bot runtime. |
| Game content | telegram_game/campaigns/001_UNADDRESSED_LETTER.json | Первая кампания хранится как draft и выключена (enabled=false); loader не отдаёт её обычному runtime. |
| Tests | `tests/`, `eval/` | Создать отдельные deterministic tests и сценарии игры; не вызывать live APIs в CI |

## Текущие выводы аудита

- `creative/README.md` прямо говорит: папка — библиотека личной линии Сказа; наличие файла не доказывает, что событие произошло или персонаж знаком Сказу.
- `creative/runtime/README.md` перечисляет 12 исполняемых компаньонов. Они представляют authored personal-life scenes, но не полноценные campaign definitions для нескольких Telegram players.
- `creative_context.py` динамически переиндексирует Markdown при появлении новых файлов; это не заменяет проверку смысловых изменений и не означает, что новые файлы автоматически попадают в установленный Android/Windows bundle.
- Текущий `creative_life.py` и таблицы `skaz_creative_story_*` ведут прогресс одной личной линии Сказа. Нужен отдельный player-scoped слой кампаний; не расширять эти глобальные таблицы до проверки всех зависимостей.
- `bot/SKAZ_PERSONA.md` устанавливает амулет, украденный у Сквозника, окно/комнату связи, особый контекст владельца и строгую границу книжного канона. Игровые сообщения должны звучать как реальные сообщения через амулет, а не как интерфейсный narrатор.
- В мастер-сводке действует запрет на новые географические единицы. Начальную арку строить в существующем Кагалоте/уже описанных местах.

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

## Текущая граница реализации

- Игровой router подключён к текущему bot.py и существующему polling. Загрузка пакета динамическая и выполняется только при непустом TELEGRAM_BOT_TOKEN; Android local chat с пустым токеном не загружает Telegram game package, поэтому Android bundle не дублирует серверный код.
- Команды /play, /pause, /resume, /chat, /inventory, /quests и /status зарегистрированы. Команды игры не копируются в обычную личную память. Активный игровой текст маршрутизируется до обычного memory pipeline; при активной игре proactive loop пропускает пользователя.
- Черновая кампания 001 доступна только владельцу для playtest через allow_unpublished. Для остальных пользователей disabled campaign не показывается. Существующее сохранение можно продолжить даже если публикация кампании выключена.
- Runtime использует существующий storage.connect() и отдельные таблицы telegram_game_sessions/events в той же SQLite DB. Второй SQLite файл и второй Telegram polling не создавались.
- Свободный текст сначала проверяется по точным aliases, затем может быть интерпретирован через существующий ask_ai/LORE_STYLE. Модель может выбрать только один из вариантов текущей сцены или попросить уточнение; любые изменения состояния валидирует deterministic engine.
- Live Telegram smoke-test и проверка фактического деплоя ещё не выполнялись.

## Текущий контентный статус

- Creative baseline содержит 263 файла. Относительно исходного baseline обнаружено и прочитано 15 новых и 4 изменённых файла; циклы 16 и 17 остаются черновыми.
- Первая кампания «Письмо без адреса» основана на уже существующем приключении и не связана с циклами 16/17. JSON выключен до отдельного решения о публикации.
- CI run 48515190503 на commit 0806e11 прошёл успешно после исправления terminal-scene completion и проверки router callbacks. В тестах нет live Telegram/OpenRouter.

## Следующий технический шаг

Полностью проследить в коде один update: Telegram handler → user/chat identity → message deduplication → response routing → storage → inline callback handling. Затем решить, где игровой режим перехватывает update и как гарантируется изоляция от обычной переписки.
