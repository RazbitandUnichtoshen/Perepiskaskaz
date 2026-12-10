# Актуальный статус — 2026-12-10, PR #62

- PR #62 merged: `646b6d29e5c754bed41528ca7182595f35d7e30d`.
- Validate run `48497579167`: SUCCESS; полный Python test suite, offline core, dialogue corpus, Android Python bundle audit, compileall и synthetic production replay прошли.
- Offline reflective fallback расширен для естественных философских вопросов и формулировок; добавлены четыре регрессии.
- PR #61 creative retrieval root guard также merged: `448f45922c7fc7aaafa7e1d34f012e582dc95578`.
- Не выполнялись live AI, Telegram polling, APK/Gradle, Windows EXE и физические smoke tests.
- Synthetic fake-provider тесты не измеряют качество живого Qwen/OpenRouter и не заменяют ручную оценку диалога.

---

# Актуальный статус — 2026-12-10, PR #61

- Shared local-chat creative retrieval root guard merged: `448f45922c7fc7aaafa7e1d34f012e582dc95578`.
- PR #61 Validate CI: SUCCESS, полный Python test suite завершён успешно; Android Python bundle audit, compileall и synthetic production dialogue replay также успешны.
- Общий runtime теперь сверяет resolved `SKAZ_CREATIVE_DIR` с import-time `CREATIVE_DIR`, передаёт проверенный путь в refresh и завершает запуск с диагностикой при несовпадении.
- Не является подтверждением физической работы на Windows/Android: device smoke tests, APK/Gradle и EXE не запускались.
- Live Qwen/OpenRouter и Telegram не запускались.
- Диалоговый корпус: 100 production scenarios /139 turns; 150 offline single cases; 71 multi-turn chains /354 turns; 72 voice-review cases. Synthetic fake-provider проверки не оценивают реальное художественное качество LLM.
- Следующий технический приоритет — точечный аудит вариативности и личности на production response path, с регрессиями для выявленных дефектов.

---

# Тестирование и готовность Сказа к внешним испытаниям

## Актуальный статус — 2026-12-10, PR #51 merged

Main HEAD `5dfadeb913baf16d4612b602d2b849e37171c904`; post-merge Validate run `48464229738` после PR #51 — SUCCESS: core 86 passed +61 subtests; `skaz_eval.py` 150/150 single cases and 71/71 chains /354 turns; production dialogue lab 100/100 scenarios /139 turns; full pytest 575 passed +61 subtests; Android Python bundle audit, compileall and synthetic production replay passed. Voice-review corpus has 72 synthetic cases, but live model evaluation has not run. APK/EXE, physical Android/Windows and live Telegram were not tested.

## Решение владельца: offline-first — 2026-12-09

Ограниченные API-квоты не расходуем на рутинные проверки. Основное направление — развитие собственного автономного ядра и его тестов. Live OpenRouter evaluation необязательна и отложена; она не блокирует работу.

Подтверждённая no-AI база в main после PR #51:
- 86 тестов в `tests/test_core_engine.py` +61 subtests — детерминированные intent/response, контекст, поддержка, советы, вариативность, похожие слова и безопасная передача сложных запросов.
- 100 синтетических production-pipeline сценариев /139 ходов в `eval/runtime_dialogue_scenarios.json`; `must_not_call_ai` проверяется на каждом отдельном ходе.
- 150 single cases в `eval/skaz_dialogue_cases.json` и 71 многоходовая цепочка /354 хода в `eval/skaz_dialogue_chains.json`; это проверка автономного ядра и маршрутизации, а не свободной генерации.
- Voice-review corpus: 72 synthetic cases, включая 20 reference answers для ручной оценки; live evaluation не выполнялась.
- Полный pytest/CI выполняется без внешнего OpenRouter. Синтетический lab использует fake provider и изолированные данные, без Telegram и реальных пользовательских архивов.

Цель следующего этапа — увеличить качество и покрытие автономного ядра, а не просто число regex: проверять false positives, отрицания, опечатки, контекстные follow-up, многоходовые цепочки, устойчивость памяти после перезапуска, разнообразие ответов и отсутствие сетевых вызовов. Неоднозначные запросы должны безопасно передаваться дальше.

Оценка на 2026-12-08. Проценты ниже — инженерная оценка состояния проекта, а не измеренный продуктовый KPI.

## Нужны ли гигабайты готовых ответов?
Нет. Сказу не нужна многогигабайтная библиотека заранее написанных реплик. Большой каталог заготовок сделает речь повторяющейся и не научит его помнить контекст.

Нужны разные вещи:
- **Персона и голос** — короткие, точные инструкции и примеры; обычно это килобайты/мегабайты, не гигабайты.
- **Книжный канон и поиск** — книги, индексы и выдержки. Их объём определяется пятью книгами и материалами мира, а не числом готовых ответов.
- **Долговременная память** — компактные факты, открытые темы, обещания, решения и события плюс полный архив разговоров.
- **Набор проверок** — сотни качественных сценариев и диалогов, которые можно воспроизводить после изменений.
- **Языковая модель** — отдельный файл весов. Сейчас в плане Android используется Qwen3 0.6B INT4 примерно 328 MiB; в документации LiteRT-LM отмечался пик памяти около 1.9 GiB на одном тестовом устройстве. Это размер модели/нагрузка runtime, не «готовые ответы». Реальное потребление зависит от телефона и контекста.

Рекомендуемая стартовая база:
- 150 одиночных core-evaluation cases и 100 production-pipeline scenarios /139 turns; следующий целевой уровень — 300–500 качественных сценариев с отрицательными границами;
- затем 300–500 сценариев, охватывающих обычный разговор, память, советы, эмоциональную поддержку, книжный канон, слухи, инициативу, приключения, обещания, отказ/ошибку ИИ и восстановление после перезапуска;
- 50–100 сложных многоходовых цепочек — сейчас 71 цепочка /354 хода. Они проверяют детерминированное ядро и маршрутизацию fallback, но пока не доказывают долговременную память по реальным чатам;
- примеры должны быть синтетическими или обезличенными; реальные диалоги можно читать через контролируемый доступ к приватному GitHub-архиву, но в eval переносить только обезличенные примеры.

Текущий регрессионный набор после PR #51: 150 single cases, 71 multi-turn chains /354 turns, 100 production-pipeline scenarios /139 turns и 72 voice-review cases. `skaz_eval.py` проверяет детерминированное ядро с контекстом предыдущих реплик; production lab использует fake AI adapter. Post-merge Validate run `48464229738` — SUCCESS: 575 passed +61 subtests. Внешняя модель и живая Telegram-переписка этими тестами не покрываются.

Это может занимать единицы мегабайт в текстовом виде. Объём сырой переписки будет расти отдельно и не должен превращаться в ручной каталог ответов.

## Уже добавлена первая воспроизводимая проверка

В репозитории есть синтетический набор `eval/skaz_dialogue_cases.json` и запускатель `skaz_eval.py`. Он проверяет офлайн-ядро на обычных репликах, советах, поддержке, кризисной безопасности, текущем состоянии мира и отказе выдумывать неизвестный канон. Запуск: `python skaz_eval.py`; тот же набор подключён к `pytest`. Это детерминированный регрессионный слой, а не оценка качества внешней модели и не проверка реальных переписок. Текущий набор содержит 150 single cases и 71 цепочку /354 хода; отдельно production lab проверяет 100 сценариев /139 ходов. Следующий этап — расширять качественные проверки и добавлять цепочки на долговременную память и восстановление после перезапуска.

## Что значит «обучать Сказа»
Не смешивать:
- **Память:** Сказ сохраняет факты/темы/обещания и использует их позже.
- **Оценка качества:** система воспроизводит тестовые диалоги и проверяет голос, последовательность, приватность и точность.
- **Улучшение инструкций/ядра:** на основании ошибок меняются persona, voice, retrieval, правила и код; затем тесты подтверждают отсутствие регрессии.
- **Дообучение весов модели:** отдельная операция, требующая подготовленного набора данных, проверки лицензий/приватности, ресурсов и отдельного процесса. Сейчас это не нужно и не должно быть первым способом улучшения.

«Сказ сам себя тренирует» на первом этапе означает: находит проблемы в диалогах, создаёт обезличенные тест-кейсы, предлагает улучшения, а изменения проходят проверки. Нельзя незаметно менять веса или закреплять вредные/ошибочные ответы как правильные.

## Обязательные направления оценки
1. Русская речь: грамматика, согласование, естественный ритм, отсутствие случайного английского.
2. Персона: узнаваемый голос, не слишком театральный, не повторяет заготовки, имеет собственное мнение.
3. Память: помнит важное, возвращается к открытым темам, не выдумывает воспоминания.
4. Приватность: личная память одного человека не просачивается в группу или к другому человеку.
5. Поддержка: слышит конкретную боль, не обесценивает, даёт конкретный совет по запросу, не превращается в формального психолога; кризисная безопасность остаётся ясной.
6. Канон: не путает пять книг, слухи, догадки и собственные неканонические события.
7. Самостоятельная жизнь: календарь, проекты, NPC, отношения, приключения, решения и последствия связаны между собой.
8. Инициатива: редкая, уместная, основана на реальном состоянии, соблюдает паузы и не спамит.
9. Надёжность: offline fallback, сетевые ошибки, перезапуск, дедупликация, сохранение SQLite.
10. Android: служба, модель, фоновые ограничения, память, синхронизация, админ-панель.
11. Администрирование: адресные сообщения и события требуют подтверждения владельца и не обходят ограничения Telegram.

## Текущая оценка
- **Внутренний технический прототип: около 60%.** Есть автономное ядро, Telegram-интеграция, SQLite-память, личные/групповые контексты, живой мир, проекты, NPC, отношения, обещания, приключенческие механики, межмировые находки, локальная модельная интеграция и Android-пульт.
- **Готовность к закрытому тесту с другими людьми: около 35–40%.** Главные незакрытые пункты — проверка реальной выгрузки/анализа архивов и политики хранения Git history, физическая проверка на реальном Android, проверка поведения после перезапуска, админ-панель, расширение одиночных тестов и проверка реальных многоходовых диалогов.
- **Готовность к открытому публичному запуску: ниже 25%.** Пока нет подтверждённой эксплуатационной проверки на разных устройствах, понятного процесса обновления/восстановления архивов и проверенной панели управления.

Проценты не означают, что Сказ «наполовину написан». Персона и мир уже имеют значительный объём; низкий процент внешней готовности отражает недостающие проверки и эксплуатационную надёжность.

## Историческая запись: обновление набора сценариев — 2026-12-08 (current numbers are listed above)

- Текущий синтетический набор: 43 кейса (13 офлайн-ответов + 30 проверок маршрутизации диспетчера) и 70 цепочек по 5 ходов (350 ходов). Последний подтверждённый зелёный прогон до расширения директорских кейсов — Validate #1117 (`48059308114`): 291 passed, 3 subtests. Новая директорская регрессия подтверждена зелёным Validate #1135 (`48063200661`): 296 passed, 3 subtests.
- Новые цепочки добавляют сценарии исправления недопонимания, переключения тем, границ канона и памяти, кризисных отрицаний, изображений, привязки ответа к `life_state` и устойчивости голоса.
- Все эти проверки остаются детерминированным replay. Директорские кейсы проверяют классификацию и выбор маршрута, но не качество ответа облачной/локальной модели. Следующий этап — довести золотые кейсы до 100–200 и отдельно проверить реальную память после перезапуска, а не считать передачу краткого контекста в цепочке долговременной памятью.

## Критерии допуска закрытых тестеров
- [ ] Реальная выгрузка plaintext gzip-архивов, доступ для анализа и политика хранения/удаления Git history проверены на живом экземпляре.
- [ ] Нет утечки личного контекста в группы или между участниками.
- [ ] 300+ золотых сценариев проходят без критических регрессий.
- [ ] 50+ многоходовых цепочек проверяют память и возвращение к теме.
- [ ] Физический Android-тест: запуск, остановка, обновление, перезапуск, модель и восстановление после сбоя.
- [ ] Telegram проверен в личке и группе: ответы, инициативы, quiet hours, лимиты и fallback.
- [ ] Панель владельца защищена, адресные события имеют предпросмотр и защиту от повторной отправки.
- [ ] Владелец подтверждает старт ограниченного теста и список тестеров.

До закрытия этих пунктов Сказ остаётся внутренним прототипом; не объявлять его готовым к миру только потому, что CI зелёный.

## Проверка восстановления SQLite после перезапуска — 2026-12-08

- Добавлен `test_memory_survives_database_reopen_with_evidence_and_chat_boundaries` в `tests/test_storage.py`.
- Сценарий записывает сообщения из личного и группового чатов, личную непрерывность с открытой темой и обещанием, метки происхождения/уверенности, отдельный групповой профиль, событие с evidence IDs и отметку выгрузки архива.
- Затем закрывает соединение, повторно вызывает `init_db()` на том же файле SQLite и проверяет восстановление записей, версий памяти, поиск источников и разделение личного/группового профиля и участников.
- Кодовый коммит: `ed0a04d1c36f5685b3c5f170ee3b0bde9a9ac739`.
- На момент записи GitHub не вернул workflow run или status check для этого коммита. Тест добавлен, но его CI-результат пока не подтверждён; не считать его пройденным.
- Это проверка нового SQLite-соединения и повторной инициализации в одном тестовом процессе. Она не заменяет физический перезапуск Android-приложения или проверку восстановления после аварийного завершения процесса.


### Дополнение: миграции и целостность SQLite — 2026-12-08
- В тест восстановления после повторной инициализации добавлены повторный вызов init_db() и PRAGMA integrity_check с ожиданием ok.
- Добавлен тест миграции старой таблицы person_profiles: старый профиль должен сохраниться, новые group_profile и continuity_json — получить безопасные значения по умолчанию, а последующее сохранение continuity — работать.
- Коммит: 96201b331cb25d54db78444926791565962df443. CI для этого SHA пока не возвращён; тесты не объявлять пройденными.


### Результаты CI по SQLite persistence
- Validate #1155, run 48064725595 — success: 298 passed, 3 subtests passed. Включает тест восстановления SQLite после reopen, integrity_check и миграцию legacy person_profiles.
- Следом добавлен тест legacy messages migration: сохранность старой строки и добавление person_analysed без потери истории (коммит a0ce1eeae39ca4654875a92ab6379687bb2eb637). Для него CI ещё ожидается; не считать подтверждённым до следующего штатного прогона.



### SQLite migration + read-only health diagnostics — 2026-12-08
- Validate #1160 (run 48064946259) — success: 298 passed, 3 subtests passed. Подтверждена миграция legacy messages с сохранением записи и добавлением person_analysed.
- Добавлена `diagnostics.inspect_sqlite_database()`: read-only открытие через SQLite URI `mode=ro`, `query_only`, проверка `quick_check` и `integrity_check`, размер БД и наличие WAL/SHM.
- Отсутствующая база не создаётся; повреждённая не исправляется и не удаляется. Ошибка возвращается типом, без раскрытия пути или содержимого.
- Тесты покрывают missing, healthy WAL database и corrupt file. Validate #1176 (run 48066148162) — success: **302 passed, 3 subtests passed**; compileall и SQLite storage job прошли.
- Это тесты Python storage/diagnostics. Реальное состояние базы на Android-устройстве и восстановление процесса ими не проверялись.


## Android runtime SQLite check — source-level result
- BotRuntimeService passes getFilesDir()/skaz as the Python data directory.
- android_entry.configure_runtime_paths() resolves that path and sets SKAZ_DATA_DIR before importing bot; storage.DB then points to group_chronicle.db under that directory.
- After init_db(), the bot performs a read-only quick_check and integrity_check; operational metadata only is written to diagnostics.
- New Python regression tests cover path binding and metadata redaction. These do not replace the required physical Android restart test.


## Android SQLite startup verification — CI result (2026-12-08)
- Validate #1205 (run 48067781669) — success: **310 passed, 3 subtests passed**. Includes Python compileall and all tests, including the Android private-path binding and metadata-only SQLite startup diagnostic.
- Android Kotlin compile check #21 (run 48067541309) — success; Kotlin/Java compile tasks passed. No APK packaging or device installation was performed.
- Validate #1195 initially failed because two test lines were concatenated during file editing; fixed in c18d9f7 and the full Validate #1205 run passed. No workflow rerun or manual dispatch was used.
- Runtime startup now checks SQLite after init_db() using read-only quick_check/integrity_check and logs only operational metadata. Actual physical Android restart/database persistence remains unverified.


## SQLite crash recovery hardening — 2026-12-08
- `storage.connect()` now explicitly applies `PRAGMA synchronous=FULL` on every new connection; `init_db()` uses FULL as well. This avoids relying on SQLite's implicit per-connection default while retaining WAL and the existing 30-second busy timeout.
- Added subprocess crash tests: one writer commits a WAL transaction and exits via `os._exit()` without connection cleanup; a second exits with an uncommitted write. The parent process reopens the same database and checks committed-data survival, rollback of the incomplete transaction, and `integrity_check`.
- These tests simulate abrupt process termination on the CI host. They do not prove survival of physical power loss, flash-controller failure, Android force-stop behavior, or device-specific filesystem semantics.
- CI for this change is pending; do not describe the new tests as passed until the normal push workflow completes. No APK was built and no Android service/device was touched.


## Crash-recovery test follow-up — 2026-12-08
- Validate #1224 failed one new subprocess test because its child process resolved `SKAZ_DATA_DIR/group_chronicle.db` while the parent fixture inspected a different filename. The fixture was corrected to point both processes at the exact same app-data database path.
- Validate #1228 exercised the corrected subprocess tests successfully, but the overall suite had one unrelated failure in the newly added owner-panel late-event test: it assumed the target event would be the first calendar row. The assertion now locates the event by its stable `action_id` before checking `expired`.
- This test-only correction is awaiting the next normal push CI. No Actions rerun or manual dispatch was used.


## Проверка local-chat и creative retrieval — 2026-12-09

Рабочая ветка `fix/local-chat-runtime-and-creative-retrieval`, Validate #1830 (run 48251197819), HEAD `1fdb46dae77dd1a04dc430778839a10627af984e`:
- Android bundle audit: success; 29 root Python modules packaged, 27 modules reachable from Android startup.
- Python compileall: success.
- Synthetic production dialogue lab: success.
- Full pytest: **470 passed, 3 subtests passed**.
- Android Gradle/APK build intentionally not run; physical device and live Telegram checks remain outstanding.

- Local-only runtime additionally runs the autonomous world heartbeat and the prompt receives the dialogue director's turn-specific instruction. Neither starts Telegram.


## Паритет Windows/Android — 2026-12-09

Цель: один персонаж, один conversation pipeline, две оболочки.

Обязательные регрессии:
- Windows и Android local chat вызывают process_local_chat_message() → on_message() → respond(); отдельный Android-only prompt builder запрещён.
- Локальный чат открывается без Telegram Bot Token и не вызывает Telegram polling/API. Запуск Telegram — отдельный режим.
- Один synthetic scenario suite проверяет follow-up, correction, clarification, disagreement, humor, ordinary small talk, advice, emotional/crisis support, lore accuracy, memory provenance, fallback and response variation.
- SQLite является source of truth для локальной истории; Android JSON — UI mirror. Миграция старого JSON идемпотентна и сохраняет timestamps/consent window.
- Local chat не регистрирует нового Telegram private contact и не запускает повторные background loops, если Telegram runtime уже активен.
- Тесты покрывают ошибки IPC, пустую/повреждённую историю, повторный импорт, отказ ИИ и отсутствие Telegram/OpenRouter.

Validate #1856 (run 48255854517) на HEAD 6cacbaf11b303c00471346a4d6eb7e75f6b6ee1c: success, 477 passed, 3 subtests. Android bundle audit: 29 root modules packaged, 27 reachable modules checked; compileall и synthetic dialogue lab прошли. APK/Gradle, Windows EXE и физические устройства не проверялись. APK/Gradle, Windows EXE и физические устройства не проверялись и не запускаются без прямого распоряжения владельца.
