# Реестр функций Сказа



Последняя подтверждённая сверка: 2026-12-10. Main HEAD после PR #51: `5dfadeb913baf16d4612b602d2b849e37171c904`; post-merge Validate run `48464229738` — SUCCESS: core 86 tests +61 subtests, 150/150 single cases, 71/71 chains /354 turns, 100/100 production scenarios /139 turns, voice-review corpus 72 cases, full pytest 575 passed +61 subtests, Android bundle audit, compileall и synthetic production replay. Live model evaluation не запускалась.
## Работает в коде

| Область | Реализация / источник |
|---|---|
| Книжный канон | `load_lore()` читает вложенные Markdown-книги из `lore/`; `relevant_lore()` использует кэшируемый BM25-индекс текущего снимка lore и извлекает до 12 релевантных фрагментов (до 16 000 символов) в prompt; retrieval-тесты проверяют загрузку и поиск. Это поиск по книгам, не fine-tuning модели. |
| Telegram pipeline | Входящая реплика сохраняется до ответа; затем собираются история и разделённые контексты, выполняется offline/AI/fallback-маршрутизация; атомарные receipts блокируют повторный update; канон-история и дневник обновляются после успешной доставки финального ответа — `bot.py`, `telegram_delivery.py` |
| Личная память | Портрет, private_context, continuity по Telegram ID, evidence IDs и явное происхождение записей (прямое сообщение, ответ Сказа, поправка, предположение, пересказ); старые неклассифицированные записи помечаются предварительными; retrieval коротких follow-up по контексту — `bot.py`, `storage.py`, `conversation_memory.py` |
| Групповая память | Общие события, темы, факты и шутки; отдельный group_context; retrieval учитывает контекст короткого продолжения разговора — `bot.py`, `storage.py` |
| Память здоровья | Прямо сообщённые сведения разрешены только в личной памяти; запрет переноса в группы — `conversation_memory.py`, `bot.py` |
| История и ответы Сказа | Сохранение сообщений, consent-фильтр и локальный поиск: FTS5/BM25 с русским prefix matching; при отсутствии FTS5 — прежний Python-поиск. Триггеры поддерживают индекс при изменении/удалении; `storage.py`, `bot.py` |
| No-AI regression harness | `tools/skaz_dialogue_lab.py` использует изолированную память и fake AI adapter без сети; `eval/runtime_dialogue_scenarios.json` — main: 100 synthetic production scenarios /139 turns; `must_not_call_ai` проверяется на каждом ходе; core corpus — 150 single cases и 71 chains /354 turns. PR #51 также проверяет, что после SQLite reopen личная continuity попадает в реальный `bot.respond()` prompt и не смешивается с памятью другого пользователя. Post-merge Validate `48464229738` passed. |
| Production continuity replay | PR #51: после SQLite reopen реальный `bot.respond()` получает private continuity текущего пользователя и исключает чужую память; post-merge Validate run `48464229738` passed. Используются только synthetic fixtures. |

| Персона и голос | `bot/SKAZ_PERSONA.md` и `bot/SKAZ_VOICE.md` включаются в cloud system prompt и compact local-model prompt. Voice-review corpus: 72 synthetic cases, including 20 reference answers for manual review; live model evaluation не запускалась. |
| Облачный ИИ и fallback | OpenRouter HTTP-транспорт/retry/failover — `ai_gateway.py`; circuit breaker (3 ошибки/60 секунд/recovery probe), приоритет очереди и локальный fallback — `ai_orchestrator.py`, `provider_resilience.py`; Android LiteRT-LM и compact prompt — `local_model.py`; Windows/Linux Ollama теперь сохраняет retryable-состояние при временном transport failure/timeout; общий timeout 45s default (10–600 configurable); `tools/local_model_bench.py` — локальный synthetic benchmark 16/20 без OpenRouter/Telegram; Telegram-контекст — `bot.py`; состояние очереди/блокировок — `ai_runtime_state.py`; лимиты — `openrouter_policy.py`; fallback — `fallback_responses.py` |
| Android runtime | Встроенная Python-среда, foreground service, локальная модель и управление — `android-manager/` |
| Единый локальный чат Windows/Android | В main обе оболочки используют `bot.process_local_chat_message()` и общий `on_message() → respond()`. Android JSON — UI mirror SQLite; legacy JSON migration добавлена. Post-merge Validate run `48464229738` подтвердил Android Python bundle audit и полный Python suite; физические приложения не запускались. |
| Офлайн-ядро | Детерминированная классификация и автономные ответы — `core_engine.py`; в post-merge Validate run `48464229738` прошло 86 core tests +61 subtests. Не вызывает сеть/модель; неизвестные и контекстно-сложные запросы осторожно передаёт следующему слою. |
| Философские и междисциплинарные беседы | В main: `bot/SKAZ_VOICE.md` задаёт самостоятельное рассуждение, научную неопределённость и собственную позицию; `local_model.py` сохраняет правила в compact prompt; `fallback_responses.py` даёт ограниченные вариативные offline reflections. PR #41 grounded voice in approved persona; PR #44 adds ethical reasoning and honest boundaries around subjective consciousness, plus broader science/history/art/culture dialogues. Main after PR #51: 100/100 production scenarios /139 turns, 72 voice-review cases; post-merge Validate run 48464229738 SUCCESS, full pytest 575 passed +61 subtests. Fake provider не измеряет качество реальной генерации. |
| Память советов и исходов | В main (PR #43): private-continuity категория `advice`; совет получает `offered` только при реальном ответе Сказа (`reply:`), а исход `considering/tried/helpful/not_helpful` — только при прямом сообщении человека (`db:`). Не смешивается с commitments, не переносится в group_context; SQLite restart/retrieval tests passed in post-merge Validate run `48464229738`. |
| Мир Сказа | Календарь, погода, путешествия, NPC, отношения, встречи, долги и обещания — `world.py`, `npc_life.py`, `living_world.py` и смежные модули |
| Приключения и проекты | Долгие дела, выборы, последствия и личная жизнь — `adventures.py`, `skaz_projects.py`, `living_world.py` |
| Межмировые находки | Артефакты, тетрадь, советы собеседников и последствия решений — `interworld_research.py` |
| Лавка | Посещения и покупки — `shop.py` |
| Инициатива | Редкие личные/групповые сообщения с паузами и ограничителями — `bot.py`, настройки хранения |
| Архив переписок | Runtime export реальных переписок в GitHub отключён в `bot.py`; compatibility-функция закрыта fail-closed. Владелец подтвердил: существующие `conversations/` — тестовые переписки. Репозиторий временно Public из-за лимита GitHub Actions для Private; владелец сам закроет его после завершения разработки. Не блокирует текущую работу. |
| Диагностика | `build_health_snapshot()` объединяет SQLite, AI runtime locks/counters, метаданные status-файлов и сводку diagnostic events. Android OwnerPanelActivity имеет owner-only кнопку «Проверить состояние»; запрос проверяет owner ID, выполняет SQLite inspection в worker thread и выводит только безопасные статусы. Python CI зелёный; физический Android UI не проверен. Upload требует `private == true`. |
| AI runtime state | Общие блокировки, дедупликация уведомлений о квоте и runtime-status — `ai_runtime_state.py` |
| Восстановление анализа памяти | SQLite остаётся источником очереди: после запуска и по умолчанию каждые 5 минут (`SKAZ_MEMORY_RECOVERY_SECONDS`) цикл подбирает consent-разрешённые необработанные сообщения, запускает по одной личной/групповой задаче, чередуя области; не запускается при выключенном OpenRouter или активной дневной квоте — `bot.py`, `storage.py` |

## Частично реализовано / требует живой проверки

| Функция | Что подтверждено и чего не хватает |
|---|---|
| Обучение на истории | Структурированная память и анализ накопленных сообщений работают; отложенные задачи восстанавливаются из SQLite после перезапуска/квотной паузы. Полного автоматического анализа gzip-архивов, обновления eval и обратного применения результатов всё ещё нет. Это не fine-tuning весов модели. |
| Архивы переписок | Runtime upload реальных переписок отключён; автоматическая выгрузка не выполняется. Существующие архивы `conversations/` — тестовые transcripts по подтверждению владельца; временная Public-видимость из-за GitHub Actions quota не блокирует разработку. |
| Qwen3 на Android | Интеграция и compile-check есть; LiteRT ошибки/timeout остаются fail-closed до restart. Реальный inference и сравнение моделей на физическом устройстве ещё не проверены. Windows Ollama benchmark не подтверждает Android работу. |
| Творческая мастерская | В рабочей ветке исправлен startup lookup, добавлена диагностика каталога, рекурсивный Markdown retrieval и тесты новых/повреждённых файлов; структурированные сцены обрабатываются отдельно. Validate #1856 — success, 477 passed, 3 subtests; физическая Android-проверка не выполнена. |
| Локальный Qwen/Ollama benchmark | `eval/local_model_scenarios.json` — 16 synthetic cases /20 turns; `tools/local_model_bench.py` проверяет exact model tag, expected/forbidden anchors, длину, повторы и latency; пишет JSON report. Только локальный Ollama; live inference не запускался. Retryable Ollama errors и bounded timeout; safe diagnostics allowlist. | PR #50 merged: shared local output sanitation removes leaked role/think/placeholder markers while preserving `SKAZ_LIFE_EVENT` for creative-life validation; post-merge Validate run `48463556757` SUCCESS (574 full-suite tests +61 subtests).
| Локальный Android-чат | В рабочей ветке добавлен local-only режим службы без чтения Telegram-токена и без polling; при уже работающем Telegram runtime используется существующий IPC loop. Validate #1856 — success, 477 passed, 3 subtests; local-only режим дополнен world/memory loops; APK намеренно не собирался, Android runtime на устройстве не проверен. |
| Поддержка | Правила и кризисный offline path есть; качество нужно проверить в реальных цепочках после обновления хоста. |
| Панель владельца | В main: закрытый Android-экран, выбор личных чатов, черновик/предпросмотр/подтверждение, owner ID gate, SQLite-журнал, persistent календарь событий (адресат/время/место/день мира), учёт в летописи и очередь отложенной доставки с отменой. Validate #1229 (313 passed, 3 subtests) прошёл; Android Kotlin compile check #27 прошёл, включая date/time pickers и локальное отображение времени. APK и живое устройство не проверены. Подтверждение фактического участия в событии ещё не реализовано. |

## Пока не реализовано

| Функция | Статус |
|---|---|
| Telegram-видеокружки от лица Сказа | Не подтверждена генерация и отправка реальных video notes. |
| Реальная геолокация телефона | Не подтверждена end-to-end интеграция Android location permission → приложение → Telegram/контекст Сказа. |
| Полный анализ архива | Нет готового автоматического конвейера чтения архивов, анализа, создания eval и обратного применения результатов. |
| Автоматическое удаление старых архивных версий | Нет политики retention/compaction; Git history сохраняет предыдущие snapshots. |

## Правила против дублирования

1. Перед добавлением новой функции сначала проверить этот реестр и указанный модуль.
2. Если функция уже подключена, исправлять её реализацию или тесты, а не создавать параллельную систему.
3. Переносить статус в другой раздел только после проверки кода и тестов.
4. Не считать документ, план, prompt или успешную компиляцию доказательством работы функции на живом устройстве.
5. Новое решение владельца имеет приоритет над устаревшими историческими записями; историю решений не стирать, а помечать как superseded.

| Windows desktop runtime | Windows UI uses the shared Python core; local chat calls process_local_chat_message() → on_message() → respond(), the same path as Android. DPAPI credentials and Ollama remain Windows-only adapters. Windows/Android SQLite databases are separate; no cross-device merge. EXE build manual-only and not run for current branch. |
