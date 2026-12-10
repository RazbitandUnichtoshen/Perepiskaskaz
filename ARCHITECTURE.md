# Архитектура Сказа

Последняя актуализация: 2026-12-10. PR #51 merged to main at `5dfadeb913baf16d4612b602d2b849e37171c904`; post-merge Validate run `48464229738` — SUCCESS: 86 core tests +61 subtests, 150/150 single cases, 71/71 chains /354 turns, 100/100 production scenarios /139 turns, full pytest 575 passed +61 subtests. APK/Gradle и Windows EXE не собирались; физические устройства не проверялись.

Эта карта объясняет, какой модуль владеет какой ответственностью, как проходит сообщение и где безопасно делать изменения. Перед добавлением функции сверяй эту карту, затем FEATURE_REGISTRY.md и тесты.


## Карта потоков и зависимостей

```mermaid
flowchart TD
    TG["Telegram updates"] --> BOT["bot.py: общий оркестратор"]
    WIN["Windows UI"] --> LOCAL["process_local_chat_message()"]
    AND["Android UI / IPC"] --> LOCAL
    LOCAL --> BOT
    BOT --> CORE["core_engine.py: intent и offline"]
    BOT --> MEM["conversation_memory.py"]
    MEM --> DB["storage.py: SQLite"]
    BOT --> LORE["lore retrieval"]
    BOT --> CREATIVE["creative_context.py / creative_life.py"]
    BOT --> WORLD["living_world.py и доменные модули"]
    BOT --> ROUTER["ai_orchestrator.py"]
    ROUTER --> GATE["ai_gateway.py: OpenRouter"]
    ROUTER --> MODEL["local_model.py: локальный inference"]
    ROUTER --> FALLBACK["fallback_responses.py"]
    BOT --> DELIVERY["telegram_delivery.py"]
    DELIVERY --> OUT["Telegram delivery"]
    BOT --> DIAG["diagnostics.py"]
    WIN -. "DPAPI / Ollama adapter" .-> LOCAL
    AND -. "Keystore / LiteRT-LM / app-private IPC" .-> LOCAL
```

**Границы:** UI-оболочки не владеют личностью и правилами диалога. `bot.py` собирает контекст и связывает домены; чистая классификация находится в `core_engine.py`; выбор AI-маршрута — в `ai_orchestrator.py`; сетевой и локальный транспорт разделены. SQLite — источник истины локальной истории на каждом устройстве, но Windows и Android базы пока не синхронизируются друг с другом. Пунктиром показаны платформенные адаптеры, а не отдельные реализации персонажа.


## Путь одного сообщения

1. **Три входа → один обработчик:** Telegram on_message(), Windows desktop и Android IPC. Два локальных клиента вызывают bot.process_local_chat_message(), который адаптирует текст к общему on_message() → respond() без Telegram API/polling.
2. **`living_world.py` + доменные модули**: обновление текущего дня, приключений, NPC, проектов и других частей мира.
3. **`core_engine.analyze_message()`**: классификация намерения и выбор стратегии. Здесь нет Telegram, SQLite, сети или чтения файлов.
4. Если ход узкий и высокоуверенный — **`core_engine.respond()`** отвечает по проверенным входным данным. Если нужны контекст, знания, изображение или интерпретация — `bot.py` собирает запрос и передаёт его в `ai_orchestrator.py`, который управляет приоритетом пользовательских ответов, фоновой очередью и локальным fallback; облачный HTTP выполняет `ai_gateway.py`, Android LiteRT-LM — `local_model.py`.
5. **Книжный канон** загружается `load_lore()` из всех вложенных Markdown-файлов `lore/` при старте. `relevant_lore()` ранжирует подходящие разделы и передаёт в prompt до 12 фрагментов (лимит 16 000 символов). Это именно retrieval по локальным книгам, а не обучение весов модели; если совпадений нет, prompt прямо запрещает выдумывать канон.
6. Если провайдер ИИ падает — **`fallback_responses.ordinary_fallback()`** даёт последний резервный ответ. Она сначала пробует офлайн-ядро, затем безопасные простые реакции и, только при включённой групповой памяти, поиск по сообщениям.
7. После загрузки памяти `bot.py` добавляет `format_continuity(get_person_continuity(user_id), continuity_query)` в личный prompt; PR #51 проверяет этот путь после SQLite reopen и изоляцию чужой памяти. После успешной доставки финального текста `bot.py` одинаково для офлайн-ядра, AI-ответа и fallback передаёт его в `canon_history.record_canon_stories_from_reply()`; неудачно отправленный ответ не должен менять летопись. Это не меняет книжный канон и фиксирует только подходящие события личной линии Сказа.
8. **`telegram_delivery.py`** отправляет части ответа последовательно и возвращает Telegram message IDs; ошибка доставки пробрасывается вызывающему коду. `bot.py` сохраняет ответ в дневник только после успешного завершения отправки всех частей.
9. **`storage.py`** хранит входящие сообщения, личную/групповую память и дневник ответов; receipts атомарно блокируют повторную обработку. SQLite — источник истины локальной истории. Android JSON — UI mirror, мигрируемый в SQLite. Выгрузка переписок в GitHub отключена.

## Офлайн-тестирование и границы автономного ядра

- `core_engine.py` — чистый детерминированный слой: `analyze_message()` выбирает intent/act/strategy, `respond()` отвечает только на узкие высокоуверенные запросы и возвращает `None`, когда фактов/контекста недостаточно. Здесь запрещены сеть, Telegram, SQLite, чтение файлов и вызовы моделей.
- `tests/test_core_engine.py` — отдельный no-AI regression suite. В validated PR #49 branch: 86 тестов +61 subtests. Кроме приветствий, поддержки/безопасности, советов, состояния мира, контекста и отрицаний, проверяются похожие слова/ложные конфликты и передача сложных этических дилемм на reasoning-маршрут.
- `tools/skaz_dialogue_lab.py` прогоняет синтетические цепочки через production `bot.respond()` с изолированным in-memory storage и fake AI adapter. Он не использует Telegram, пользовательские архивы, сеть или реальный AI provider. В validated PR #49 branch `eval/runtime_dialogue_scenarios.json` содержит 100 сценариев /139 ходов; каждый `must_not_call_ai` проверяется на конкретном ходе. CI run `48462011606`: 100/100 passed.
- `eval/skaz_dialogue_cases.json` — 150 offline cases; 87 director-only cases проверяют routing, а не качество свободной генерации. `eval/skaz_dialogue_chains.json` — 71 multi-turn chain /354 turns; CI run `48462011606`: 150/150 и 71/71 passed.
- Рутинный CI должен оставаться no-AI/no-network. Внешний OpenRouter evaluation — отдельный ручной инструмент, не обязательная проверка каждого изменения и не критерий готовности офлайн-ядра.
- Не расширять regex/intent coverage вслепую: каждый новый паттерн сопровождается положительными, отрицательными и похожими пограничными кейсами, чтобы снижать false positives. Если ядро не уверено — вернуть `None` и передать запрос следующему слою.

## Локальный Android-чат без Telegram

1. Android ChatActivity пишет запрос в app-private IPC inbox и запускает BotRuntimeService с явным действием ACTION_LOCAL_CHAT. Экран не читает Telegram Bot Token и не требует его наличия.
2. Если Telegram-служба уже работает, её существующий android_chat_loop обслуживает локальный IPC без переключения режима. Если службы нет, BotRuntimeService вызывает android_entry.run_local_chat.
3. run_local_chat очищает TELEGRAM_BOT_TOKEN, загружает ту же персону, книжный retrieval, creative retrieval, память, состояние мира и AI router, затем запускает android_chat_loop и независимый living_world_loop. Он не вызывает bot.main(), Application или run_polling.
4. Запуск Telegram из главного экрана использует отдельное ACTION_TELEGRAM_BOT. Если перед этим работал local-only режим, служба останавливается и запускается заново в Telegram-режиме. BootReceiver также явно выбирает Telegram-режим.
5. creative_context.py рекурсивно индексирует Markdown из creative/; creative_life.py обрабатывает только валидные структурированные блоки SKAZ_LIFE_STORY. Черновики не становятся воспоминаниями без подтверждённого отыгрыша.

## Владение модулями

| Модуль | Основная ответственность | Не должен делать |
|---|---|---|
| `telegram_delivery.py` | Последовательная отправка частей ответа и возврат Telegram message IDs; ошибки доставки пробрасываются вызывающему коду | Не записывать дневник/архив и не решать доменную логику |
| `bot.py` | Telegram-адаптер и оркестратор, а также общий callback личного Android-чата; контекст, маршрутизация, домены, книжный и творческий retrieval | Содержать длинные наборы fallback-фраз, SQL-схему или логику NPC |
| `core_engine.py` | Чистое офлайн-ядро: классификация и детерминированные ответы | Читать БД, обращаться к Telegram/HTTP, менять мир |
| `ai_runtime_state.py` | Состояние очереди AI, блокировка локального native inference, дедупликация уведомления о квоте и запись runtime-status | Не содержит Telegram handlers, сетевых вызовов, SQLite или Android UI |
| `ai_orchestrator.py` | Арбитраж AI-запросов: приоритет ответов людям, defer фоновых задач, timeout ожидания очереди, circuit breaker провайдера и выбор локального fallback | Владеть Telegram handlers, HTTP transport или Android Java bridge |
| `ai_gateway.py` | HTTP-транспорт OpenRouter: payload, модельный failover, retry, timeout и обработка ответов провайдера; настройки и callbacks внедряются снаружи | Владеть Telegram-контекстом, очередью запросов, локальным Android runtime или SQLite |
| `local_model.py` | Компактирование системного промпта, Android LiteRT-LM и Windows/Linux Ollama adapters; shared inference lock, bounded timeout, retryable Ollama failures, safe diagnostics и output sanitation. Служебный `SKAZ_LIFE_EVENT` сохраняется до creative-life extraction. | Владеть очередью запросов, Telegram, OpenRouter или SQLite |
| `creative_context.py`, `creative_life.py` | Рекурсивный draft-only Markdown retrieval с stat-signature cache; структурированные сцены, проверка выбора и запись только подтверждённых событий личной летописи | Подменять книжный канон или автоматически превращать черновик в воспоминание |
| `fallback_responses.py` | Последний резервный текстовый ответ при ошибке ИИ; защита от повторов и передача seed вариативности в офлайн-ядро | Владеть хранением; получает `get_skaz_diary_fn`, `search_messages_fn`, `is_enabled_fn` через dependency injection |
| `storage.py` | SQLite schema, запросы, миграции, атомарные переходы состояния, receipts Telegram и локальный FTS5/BM25-поиск с fallback; consent-safe выборки отложенного анализа памяти | Решать, что должен сказать Сказ, или оркестрировать игровые циклы |
| `conversation_memory.py` | Чистые функции разбора, валидации, объединения и форматирования continuity | Открывать SQLite или смешивать личную память с групповой |
| `world.py` | География, время и снимок текущего мира | Продвигать NPC-жизнь или обрабатывать Telegram |
| `living_world.py` | Суточный цикл мира, связывание доменов и летопись | Дублировать хранилище/SQL или определять Telegram-команды |
| `npc_life.py` | Распорядок NPC, инициативы, встречи, отношения и последствия | Владеть общим временем/географией или Telegram transport |
| `adventures.py`, `skaz_projects.py`, `interworld_research.py`, `shop.py` | Отдельные игровые домены: приключения, проекты, находки, лавка | Дублировать друг друга или напрямую отправлять сообщения |
| `owner_panel.py` | Панель владельца: запросы, черновики, подтверждение, очередь, календарь и owner-only health snapshot по запросу; SQLite health inspection выполняется в worker thread | Подменять календарь/встречи NPC из `npc_life.py` |
| `diagnostics.py` | Allowlist технических событий, ротация JSONL, redaction секретов, read-only SQLite checks и агрегированный `build_health_snapshot()`; диагностическая выгрузка требует подтверждённой Private-видимости репозитория | Записывать тексты переписок, промпты, черновики владельца, токены и секреты; выгружать переписки в GitHub |

## Почему некоторые файлы не объединяем

- `world.py`, `living_world.py` и `npc_life.py` — не три реализации одного мира. Это география/время, жизненный цикл и поведение жителей соответственно.
- `storage.py` и `conversation_memory.py` — не дубли: первый хранит данные, второй проверяет структуру и правила памяти.
- `owner_panel.py` и `npc_life.py` имеют разные календари и участников. Сливать их нельзя.
- `core_engine.py` и `fallback_responses.py` имеют чёткую последовательность: первое — уверенные автономные ответы, второе — резерв при сбое провайдера с учётом доступного контекста/истории.
- `bot.py`, `ai_orchestrator.py`, `ai_gateway.py` и `local_model.py` — разные слои: бот собирает контекст и связывает домены; orchestrator решает приоритет/маршрут; gateway выполняет облачный HTTP; local_model вызывает Android runtime.

## Правила изменения и объединения

1. Сначала ищи существующую функцию и её вызовы. Не создавай второй обработчик того же намерения.
2. Чистые правила и классификаторы держи в модулях без I/O. Telegram и БД подключай снаружи через параметры/callbacks.
3. Если два файла владеют одной политикой, выбери один источник истины, перенеси код, обнови импорты и добавь тесты на старое поведение.
4. Не объединяй разные доменные области только ради уменьшения числа файлов.
5. Новая таблица/изменение состояния — через `storage.py`, с транзакцией и тестом повторного вызова/перезапуска.
6. Каждый новый модуль добавляй в `.github/workflows/validate.yml` compileall и покрывай pytest.
7. Изменения в `bot.py` проверяй минимум на: обычный ответ, отказ ИИ, личный/групповой контекст, отключённую память и отсутствие внешней модели.
8. Успешный CI не доказывает физический Android inference, доставку Telegram или поведение живого хоста.

## Быстрые команды

```bash
python -m compileall -q bot.py core_engine.py fallback_responses.py ai_gateway.py ai_orchestrator.py local_model.py storage.py
pytest -q
python skaz_eval.py
```

## Восстановление фонового анализа памяти

`bot.py` запускает `memory_analysis_recovery_loop()` после старта Telegram-приложения. Источник истины — уже сохранённые в `storage.py` сообщения с флагами `analysed` и `person_analysed`; отдельная очередь и новая миграция не нужны.

- `get_chats_with_pending_analysis()` выбирает только сообщения, разрешённые тем же фильтром памяти, что и обычный групповой анализ.
- `get_users_with_pending_person_analysis()` выбирает личную историю по Telegram ID с тем же consent-фильтром.
- За один проход запускается не более одной фоновой задачи; личная и групповая работа чередуются.
- При выключенном OpenRouter или активной дневной квоте цикл не создаёт задачи. После восстановления доступности отложенная работа подхватывается автоматически.
- Ошибка или остановка процесса не теряет очередь: необработанные сообщения остаются в SQLite. Следующий запуск или следующий проход цикла может повторить анализ.
- Диагностика фиксирует только тип события и стадию, без chat/user ID и текста переписки.

## Windows desktop host

desktop/skaz_desktop.py is a Windows UI/host adapter. Its local chat calls bot.process_local_chat_message() and shares on_message() → respond() with Android IPC and Telegram. Windows-specific parts are DPAPI secret storage, Tkinter UI and Ollama local inference; Android-specific parts are Java UI, app-private IPC, Keystore and LiteRT-LM. Opening local chat on either platform must not start Telegram polling or require a Telegram token. If Telegram service is already running on Android, the chat reuses its existing IPC loop. SQLite stores remain separate per device; there is no cross-device database merge. Conversation archive upload is disabled.


## Единый локальный чат Windows/Android

- Общий вход: process_local_chat_message(user_text) → on_message(update, context) → respond(update, context).
- Windows вызывает его из desktop/skaz_desktop.py; Android — через android_chat.py и android_entry.py. Telegram on_message использует ту же политику диалога.
- Внутренние Telegram-shaped objects в local adapter — только локальные Python-объекты; send_chat_action — no-op. Они не создают Telegram-клиент и не вызывают Bot API.
- Local turns записываются в SQLite с отрицательными message IDs. Локальный чат не регистрирует пользователя как Telegram private contact.
- SQLite — источник истины. Android JSON transcript — UI mirror; старый JSON мигрируется при запуске. Windows UI читает SQLite напрямую.
- living_world_loop и memory recovery продолжаются в local-only runtime. Если Telegram runtime уже активен, не запускать дублирующие циклы.
- Различия платформ ограничены UI/IPC, secure storage и local inference. Любая логика общения должна иметь общий тест паритета.


## Диагностика и наблюдаемость

- `diagnostics.py` — единственная точка записи технических событий. Поля проходят allowlist; произвольные тексты, промпты и инструкции владельца не сохраняются.
- SQLite health check выполняется в read-only режиме и не пытается чинить или создавать базу.
- Android UI имеет отдельный локальный журнал панели; его метаданные могут объединяться с runtime-отчётом, но не содержимое личных черновиков.
- Перед любой загрузкой диагностического отчёта код обязан запросить метаданные репозитория через GitHub API и убедиться, что `private == true`. Для Public репозитория загрузка запрещена.
- Экспорт переписок в GitHub отключён на уровне bot runtime и дополнительно закрыт fail-closed compatibility-функцией в `diagnostics.py`. Наличие токена не включает архивирование.
- `diagnostics.build_health_snapshot()` объединяет read-only SQLite checks, безопасный снимок `AIRuntimeState`, метаданные status-файлов (только `stat`, без чтения содержимого) и сводку allowlisted diagnostic log (только имена событий/времена). Секреты, пути, тексты переписок, prompts и owner drafts не возвращаются.
- Snapshot вызывается из Android-панели владельца отдельным owner-only запросом `health`; результат сохраняется в `state.json` и отображается в блоке «Состояние ядра». Полная SQLite-проверка выполняется в `asyncio.to_thread`, а не блокирует event loop.
- Источник `state.json` и UI проверены статически и Python-регрессиями; физический Android smoke test/Gradle build не выполнялись.
