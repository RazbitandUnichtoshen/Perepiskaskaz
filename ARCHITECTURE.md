# Архитектура Сказа

Последняя актуализация: 2026-12-09. Python Validate #1830: 470 passed, 3 subtests; APK/Gradle не запускались.

Эта карта объясняет, какой модуль владеет какой ответственностью, как проходит сообщение и где безопасно делать изменения. Перед добавлением функции сверяй эту карту, затем FEATURE_REGISTRY.md и тесты.

## Путь одного сообщения

1. **Telegram → `bot.py`**: проверка чата/участника, получение сообщения и изображения, согласия на память, контекста, профиля и текущего состояния мира.
2. **`living_world.py` + доменные модули**: обновление текущего дня, приключений, NPC, проектов и других частей мира.
3. **`core_engine.analyze_message()`**: классификация намерения и выбор стратегии. Здесь нет Telegram, SQLite, сети или чтения файлов.
4. Если ход узкий и высокоуверенный — **`core_engine.respond()`** отвечает по проверенным входным данным. Если нужны контекст, знания, изображение или интерпретация — `bot.py` собирает запрос и передаёт его в `ai_orchestrator.py`, который управляет приоритетом пользовательских ответов, фоновой очередью и локальным fallback; облачный HTTP выполняет `ai_gateway.py`, Android LiteRT-LM — `local_model.py`.
5. **Книжный канон** загружается `load_lore()` из всех вложенных Markdown-файлов `lore/` при старте. `relevant_lore()` ранжирует подходящие разделы и передаёт в prompt до 12 фрагментов (лимит 16 000 символов). Это именно retrieval по локальным книгам, а не обучение весов модели; если совпадений нет, prompt прямо запрещает выдумывать канон.
6. Если провайдер ИИ падает — **`fallback_responses.ordinary_fallback()`** даёт последний резервный ответ. Она сначала пробует офлайн-ядро, затем безопасные простые реакции и, только при включённой групповой памяти, поиск по сообщениям.
7. После успешной доставки финального текста `bot.py` одинаково для офлайн-ядра, AI-ответа и fallback передаёт его в `canon_history.record_canon_stories_from_reply()`; неудачно отправленный ответ не должен менять летопись. Это не меняет книжный канон и фиксирует только подходящие события личной линии Сказа.
8. **`telegram_delivery.py`** отправляет части ответа последовательно и возвращает Telegram message IDs; ошибка доставки пробрасывается вызывающему коду. `bot.py` сохраняет ответ в дневник только после успешного завершения отправки всех частей.
9. **`storage.py`** хранит входящие сообщения, личную/групповую память и дневник ответов; отдельные `telegram_message_receipts` атомарно блокируют повторную обработку одного `(chat_id, message_id)`. `bot.py` планирует архивную синхронизацию и диагностику.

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
| `local_model.py` | Компактирование системного промпта и безопасный вызов Android LiteRT-LM; блокировка зависшего native inference, timeout и диагностика через callbacks | Владеть очередью запросов, Telegram, OpenRouter или SQLite |
| `creative_context.py`, `creative_life.py` | Рекурсивный draft-only Markdown retrieval с stat-signature cache; структурированные сцены, проверка выбора и запись только подтверждённых событий личной летописи | Подменять книжный канон или автоматически превращать черновик в воспоминание |
| `fallback_responses.py` | Последний резервный текстовый ответ при ошибке ИИ; защита от повторов и передача seed вариативности в офлайн-ядро | Владеть хранением; получает `get_skaz_diary_fn`, `search_messages_fn`, `is_enabled_fn` через dependency injection |
| `storage.py` | SQLite schema, запросы, миграции, атомарные переходы состояния, receipts Telegram и локальный FTS5/BM25-поиск с fallback; consent-safe выборки отложенного анализа памяти | Решать, что должен сказать Сказ, или оркестрировать игровые циклы |
| `conversation_memory.py` | Чистые функции разбора, валидации, объединения и форматирования continuity | Открывать SQLite или смешивать личную память с групповой |
| `world.py` | География, время и снимок текущего мира | Продвигать NPC-жизнь или обрабатывать Telegram |
| `living_world.py` | Суточный цикл мира, связывание доменов и летопись | Дублировать хранилище/SQL или определять Telegram-команды |
| `npc_life.py` | Распорядок NPC, инициативы, встречи, отношения и последствия | Владеть общим временем/географией или Telegram transport |
| `adventures.py`, `skaz_projects.py`, `interworld_research.py`, `shop.py` | Отдельные игровые домены: приключения, проекты, находки, лавка | Дублировать друг друга или напрямую отправлять сообщения |
| `owner_panel.py` | Панель владельца: запросы, черновики, подтверждение, очередь и календарь владельца | Подменять календарь/встречи NPC из `npc_life.py` |
| `diagnostics.py` | Технические события и безопасная телеметрия; allowlist включает компактные intent/act/strategy/confidence | Записывать тексты переписок, промпты, токены и секреты |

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

`desktop/skaz_desktop.py` is a native Windows control surface, not an alternate chat implementation. It launches the same `bot.py` as a child process with credentials loaded from a current-user Windows DPAPI vault, then reuses Telegram handlers, `ai_orchestrator.py`, `local_model.py`, `storage.py`, lore retrieval, background loops, archive sync, diagnostics and `owner_panel.py` JSON IPC. The Windows local-model adapter uses Ollama; Android keeps its LiteRT-LM bridge. Only one long-polling process may use a Telegram Bot Token at a time, so Android runtime must be stopped before the Windows host starts. Windows and Android currently have separate SQLite stores; GitHub archive uploads are available, but automatic two-way database merge is not implemented.
