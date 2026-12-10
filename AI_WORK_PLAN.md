# План самостоятельной работы над Сказом

## Контрольная точка — 2026-12-10, PR #56 и #58 merged

- Code merge base after PR #58: `f201f1df5315922576f299b9ae02d4349dbad06d`; later main commits only added creative material.
- PR #56: Android Qwen toggle, LiteRT recovery, 90-second configurable timeout, context-preserving local prompt, expanded persona/voice compaction.
- PR #58: contextual short-message fallback; no more generic random line for unfamiliar short turns.
- Validation #48493629917: 589 passed +61 subtests; Android Python bundle audit and compileall passed.
- Android 1.4.2 / versionCode 7 build #48493842076 successful: lint, unit tests, debug APK and signed release APK. Artifact ID `16375674608`; release SHA-256 `594667a5aef78a3279dbf38ee72c91502c5a6d779f6cbf169e46d18c224e87a1`.
- No physical-device smoke test and no live Qwen/OpenRouter/Telegram calls. Do not claim inference quality is proven by build success.

## Следующий приоритет

1. Получить результат реальной установки и теста на Android.
2. Если Qwen не стартует, разобрать `bot.log` и диагностический журнал; не отключать модель молча.
3. Оценивать качество Qwen отдельно от качества prompt/fallback: 0.6B остаётся маленькой моделью, и глубокое reasoning может быть ограничено.
4. Не плодить новые модули и не возвращать generic fallback без проверки истории и текущей реплики.

---

# План самостоятельной работы над Сказом

## Контрольная точка — 2026-12-10, PR #51 merged

- Main HEAD: `5dfadeb913baf16d4612b602d2b849e37171c904`; post-merge Validate `48464229738` — SUCCESS.
- Main baseline: core 86 +61 subtests; 150/150 single cases; 71/71 chains /354 turns; production 100/100 /139 turns; full pytest 575 +61; Android bundle audit and compileall passed.
- PR #49–#51 merged: cross-domain dialogue coverage, local output sanitation preserving the creative-life event protocol, and real production-prompt continuity replay after SQLite reopen.
- Storage restart tests were already comprehensive; PR #51 closes the missing integration boundary to `bot.respond()`, not another storage-only test.
- Next: cross-platform parity for the shared core, prompts, memory and routing. No live inference, APK/EXE or physical-device tests without owner approval.


## Историческая запись до merge PR #51 — PR #50 merged; continuity integration in progress

- Main HEAD after PR #50: `415112bee8a8fa1bfe940e6b075467faf7601d58`; post-merge Validate `48463556757` — SUCCESS.
- Main baseline: core 86 +61 subtests; 150/150 single cases; 71/71 chains /354 turns; production 100/100 /139 turns; full pytest 574 +61; Android bundle audit and compileall passed.
- PR #50 local output sanitation is merged; it preserves `[[SKAZ_LIFE_EVENT ...]]` until `creative_life.extract_creative_life_event()` validates and consumes it.
- Audit found SQLite reopen, fresh-interpreter recovery, WAL crash recovery, advice provenance and cross-user isolation already have dedicated tests. Avoid duplicating them.
- Completed by PR #51: restored private continuity appears in the actual `bot.respond()` prompt after database reopen, without another user's private memory. Merge SHA `5dfadeb913baf16d4612b602d2b849e37171c904`; post-merge Validate `48464229738` SUCCESS.
- After that, focus on shared Windows/Android scenario parity; no live inference, APK/EXE or physical-device tests without owner approval.


## Историческая запись до merge PR #50 — PR #49 merged; local output cleanup

- Main HEAD after PR #49: `e32952fcc15a91aa98140c4fa1cabf8e32456eb6`; post-merge Validate `48462637364` — SUCCESS.
- Main baseline: core 86 +61 subtests; 150/150 single cases; 71/71 chains /354 turns; production 100/100 /139 turns; full pytest 571 +61; Android bundle audit and compileall passed.
- Voice-review corpus: 72 synthetic cases; 20 reference answers for human review; no live model evaluation.
- PR #50 code validated at SHA `c4912ea87d45ff13720290b3652f634382b64cf0`; Validate run `48463167342` — SUCCESS: full pytest 574 +61 subtests, 150/150 single, 71/71 chains /354 turns, production 100/100 /139 turns, Android bundle audit and compileall passed. Preserve `[[SKAZ_LIFE_EVENT ...]]` until `creative_life.extract_creative_life_event()` validates and consumes it; blindly stripping all `[[SKAZ_...]]` markers would silently break SQLite story-state recording. PR #50 was merged at main SHA `415112bee8a8fa1bfe940e6b075467faf7601d58`; see the current checkpoint above.
- PR #14/#19/#24 remain unmerged as stale branches; their useful portions were either superseded or are being adapted selectively.
- After PR #50: long SQLite continuity/restart replay, advice-outcome chains and cross-platform parity. No live inference, APK/EXE or physical-device tests without owner approval.


## Историческая запись до merge PR #49

- PR #49 branch SHA: `d10e1b61408a12dc9a45939cedcd6bc4c3b4261d`; Validate run `48462011606` — SUCCESS.
- Проверенная база: core 86 tests +61 subtests; 150/150 single cases; 71/71 chains /354 turns; production dialogue 100/100 /139 turns; full pytest 571 passed +61 subtests; Android Python bundle audit и compileall passed.
- Расширен voice-review corpus до 72 синтетических случаев; 20 новых reference answers предназначены для ручной оценки, не для автоматического scoring.
- Исправлена ложная классификация «другому» как конфликта; слова о ссоре проверяются как отдельные словоформы. Этические дилеммы о секрете/обещании/возможном вреде передаются на reasoning layer.
- PR #14/#19/#24 не вливать целиком: Windows frozen smoke-test уже реализован в более новой форме; living-world implementation уже есть; Ollama recovery/benchmark уже в PR #47. Из PR #24 остаётся отдельный кандидат — sanitize local model output.
- Следующий пакет после merge: очистка служебных маркеров локального ответа с тестами; затем длинные SQLite continuity/restart replay и cross-platform parity. Не запускать live inference, APK/EXE или physical device tests без разрешения владельца.


Этот файл — живой план для регулярных рабочих сессий ИИ-хранителя. Он дополняет, но не заменяет `TODO.md`, `PROJECT_MEMORY.md` и `bot/AI_STEWARD_PROTOCOL.md`.

## Обязательный порядок каждой сессии

1. Сначала прочитать AGENT_PLAYBOOK.md. Затем README, PROJECT_MEMORY, HANDOFF, TODO, FEATURE_REGISTRY, ARCHITECTURE, последние записи CHANGELOG_WORK, этот план, AI_STEWARD_PROTOCOL, persona/voice/product spec и TESTING_AND_READINESS.
2. Получить актуальный HEAD, ветку, сравнение с main, последние коммиты и Actions; не доверять старым SHA и статусам.
3. Инвентаризировать весь tracked tree. Просмотреть новые/изменённые файлы и полный dependency graph исходников, тестов, конфигураций и UI обеих платформ. Для creative сверять связанные сценарии, NPC register, индекс тегов и летопись; при изменении канона читать соответствующие главы книг. Бинарные файлы проверять по метаданным. conversations/ не открывать, пока репозиторий не приватизирован и владелец отдельно не разрешил анализ.
4. До правки сравнить Windows и Android: entrypoints, обработчик чата, контекст, историю, память, фоновые циклы, fallback, конфигурацию и тесты. Изменение поведения делать в общем ядре, а не по платформам независимо.
5. Внешний код искать на GitHub, проверять текущую лицензию, commit SHA, зависимости, безопасность и совместимость. Предпочитать перенос идей; при копировании сохранять copyright/license/NOTICE и записывать источник в docs/OPEN_SOURCE_CORE_REVIEW.md.
6. Сверить выполненное с TODO и реестром; составить 1–3 конкретных пакета с критериями готовности.
7. Добавить общие тесты паритета Windows/Android и регрессии. Не создавать параллельные системы памяти/характера и не менять книжный канон без отдельной задачи.
8. Выполнить pytest, compileall, synthetic dialogue lab и Android bundle audit. Не запускать Gradle, APK или EXE сборки до явного распоряжения владельца. Дождаться одного полного CI и исправить красные проверки.
9. Обновить README, PROJECT_MEMORY, HANDOFF, TODO, FEATURE_REGISTRY, ARCHITECTURE, CHANGELOG_WORK, профильные спецификации и методичку. Исторические записи не стирать — помечать как superseded.
10. Записать SHA, CI run и границы проверки; отдельно перечислить физические проверки, которые не выполнялись.

## Стоп-кран GitHub Actions для приватного репозитория
- Перед любым push/CI проверить доступность Actions и признаки quota/billing/usage limit.
- Если приватный репозиторий упёрся в лимит GitHub Actions (включая превышение включённых минут/лимита биллинга или блокировку запуска workflow): немедленно прекратить все push, rerun, workflow_dispatch и любые попытки запускать Actions.
- Отменить все текущие и ожидающие GitHub Actions runs, если это возможно без запуска нового workflow. Затем отключить все три ежедневные автоматизации Сказа и другие запланированные задачи этого репозитория.
- Не пытаться проверить лимит повторным push, пустым коммитом или многократным rerun. Зафиксировать блокировку в доступном локальном рабочем контексте; не пытаться отправлять запись в заблокированный приватный репозиторий.
- Оставить автоматизации выключенными до явного подтверждения владельца, что репозиторий сделан публичным и владелец разрешает возобновить работу. Не проверять публичность циклически и не включать расписания самостоятельно.
- Если отключить или отменить задачу через доступный инструмент не удалось, сообщить владельцу и не повторять действие многократно.

## Обязательная синхронизация документации
- После каждого логического пакета проверять README, PROJECT_MEMORY, HANDOFF, TODO, CHANGELOG_WORK, AI_WORK_PLAN и профильные спецификации/архитектурные документы.
- Обновлять только документы, которые затронуты изменением или содержат устаревшие/противоречивые сведения; не делать косметических правок ради отметки.
- Если документация противоречит прямому решению владельца, исправить источник истины и синхронизировать производные документы до продолжения работы.

## Постоянные ограничения

- Книжный канон определяется книгами и проверенными источниками; линия Telegram-Сказа отдельная и не переписывает книги.
- Сказ не всеведущ: отличать личное наблюдение, услышанное, прочитанное, предположение и неизвестное.
- Личность Сказа — самостоятельный шестилапый чёрный кот с двумя хвостами; не смешивать его с Китаном или книжными персонажами.
- Голос — естественный русский, разговорный и разнообразный; без шаблонных оправданий, постоянных вопросов, декоративной театральности и бесконечных мини-рассказов.
- Уважать /quiet, /wake, quiet hours, антиспам и инициативу только после того, как пользователь сам начал личный диалог.
- Владелец подтвердил предварительное согласие всех участников соответствующих чатов на память Сказа и использование контекста/архивов для его жизни. Не вводить повторные /privacy-согласия или новые opt-in/opt-out без прямой просьбы владельца.
- Критический стоп-кран: при исчерпании GitHub Actions quota/billing limit в приватном репозитории прекратить все CI/push/rerun, отменить запущенные/ожидающие runs и отключить все три ежедневные автоматизации Сказа. Зафиксировать BLOCKED_ACTIONS_QUOTA. Не возобновлять до явного подтверждения владельца, что репозиторий public, и разрешения продолжить.
- Обновление документации обязательно после каждого логического пакета: проверить README, PROJECT_MEMORY, HANDOFF, TODO, CHANGELOG_WORK, AI_WORK_PLAN и профильные документы; обновить затронутые.
- Не отправлять сообщения пользователям, не менять живой хост, не собирать/публиковать APK без отдельного разрешения.
- Не коммитить .env, секреты, SQLite, необработанные личные переписки и чувствительные данные.
- Не редактировать книжные первоисточники и не превращать ботные события в канон.
- Не создавать пустые коммиты ради активности.


## Принципы качества и технического долга

### Качество важнее количества
- Три ежедневных запуска — это три возможности осмотреть проект и продвинуть работу, а не квота на изменения или коммиты.
- Нормальный результат сессии может быть: 0 изменений, если всё работает, CI ещё идёт, риск выше пользы или нет доказанной проблемы.
- Не придумывать задачи ради активности. Не дробить один косметический diff на несколько коммитов.
- За сессию брать столько задач, сколько можно качественно изучить, реализовать и проверить. Обычно 0–3 законченных пункта лучше, чем 7 поверхностных.
- Не отмечать «улучшено» на основании субъективного впечатления. Для изменений поведения нужны тесты, воспроизводимые примеры или явно описанная ручная проверка.

### Реестр технического долга
Для каждой нерешённой проблемы фиксировать:
- ID и приоритет (P0/P1/P2);
- краткое описание, затронутые файлы/подсистемы и влияние на пользователя;
- способ воспроизведения или свидетельство;
- статус: `open`, `investigating`, `blocked`, `in_progress`, `verified`, `wont_fix`;
- следующий конкретный шаг и причину блокировки, если она есть.

Незакрытые пункты не удалять при пересоставлении плана: переносить их в следующую сессию, пока они не проверены, не исправлены либо не закрыты с аргументированным решением. После исправления сохранять короткую запись о причине, решении и проверке. Не путать отсутствие новых логов с доказательством отсутствия ошибки.

### Проверка перед завершением
- Просмотреть собственный diff целиком на лишние изменения, утечки секретов, приватные данные, нарушение канона и обратную совместимость.
- Запустить релевантные тесты и полный доступный набор; дождаться CI и записать точный результат.
- Если CI красный — не закрывать задачу; найти причину, исправить и повторить. Если внешняя причина мешает, зафиксировать блокер.
- Проверить миграции и повторный запуск там, где затронуты SQLite, игровые сутки, события или фоновые циклы.
- Сохранять возможность отката: небольшие логические коммиты, понятные сообщения, не смешивать несвязанные изменения.
- Отделять автоматические проверки от ручных. Не утверждать, что поведение в Telegram/Android проверено, пока владелец или доступная среда действительно его не проверили.

### Продуктовые ориентиры
- Сначала устранять ошибки и нестабильность, затем улучшать существующие механики, и только потом добавлять новые функции.
- Для характера Сказа собирать небольшой набор обезличенных тестовых ситуаций: обычная беседа, вопрос о книжном каноне, слух, неизвестное событие, обещание действия, пауза/инициатива. Проверять, что он звучит как персонаж, а не как справочный ассистент.
- Инициатива должна быть редкой, уместной и основанной на реально произошедших игровых событиях. Молчание лучше выдуманного события или спама.
- Предложения Сказа что-то сделать должны либо запускать реальное игровое действие, либо формулироваться как намерение без ложного обещания.
- По возможности отслеживать простые показатели: частота ошибок/перезапусков, успешность AI-маршрутов, задержка ответа, доля fallback, количество повторяющихся шаблонов в тестовом наборе. Не собирать для этого содержимое личных разговоров.
- Любое изменение, которое ухудшило качество или создало регрессию, исправить либо откатить; не защищать собственный diff из-за вложенных усилий.

## Очередь работ

### P0 — надёжность и регрессии
- [ ] Проверять каждый новый HEAD и завершение CI; разбирать реальные падения, не маскируя ошибки тестов.
- [ ] Проверить устойчивость Telegram polling/reconnect и обработку временных сетевых сбоев по коду и тестам.
- [ ] Проверить идемпотентность календаря, догоняющих игровых дней, событий и инициатив после перезапуска.
- [ ] Проверить безопасную диагностику: только технические поля, без текста сообщений, промптов и секретов.

### P1 — характер и самостоятельная жизнь Сказа
- [ ] Проверить живые примеры речи на повторяющиеся шаблоны, чрезмерные оговорки «не знаю/не видел», ненужные вопросы и ответы в стиле справочного ассистента.
- [ ] Сверить генерацию ответов с `bot/SKAZ_VOICE.md`, `bot/SKAZ_PERSONA.md`, `core_engine.py` и реальными тестами; добавлять конкретные регрессии на примерах, не переписывая стиль наугад.
- [ ] Проверить, что предложения Сказа что-то сделать опираются на реальные игровые действия/состояния и не обещают невыполнимого.
- [ ] Проверить непрерывность его собственной жизни: проекты, события, знакомства, слухи, источники знания и последствия; тишина должна оставаться допустимым исходом.
- [ ] Проверить редкие инициативные сообщения в личке и группах: согласие/opt-in, /quiet и /wake, quiet hours, cooldown, разнообразие и отсутствие спама.

### P2 — подтверждения на устройствах и в Telegram
- [ ] Физическая проверка Qwen3/LiteRT-LM на Android в одной Conversation; до ручного запуска не считать inference подтверждённым.
- [ ] Живая проверка Telegram после обновления владельцем: ответы в личке/группе, память по Telegram ID, инициативы и восстановление после сетевого сбоя.
- [ ] Проверка архивирования и диагностических checkpoint после новых событий; не раскрывать содержимое переписки.

## Журнал сессий

### 2026-12-08 — первичный разбор перед регулярными сессиями
- [x] Прочитаны основные проектные документы, протокол хранителя, спецификация, голосовой гайд, continuity и контрольные отметки диагностики.
- [x] Проверен HEAD `b6f6fda91abfb8787e45bf8f3cde15557fa615f3`.
- [x] Первоначальная регрессия компактирования Qwen3 из run `48019806080` устранена последующей работой: TODO фиксирует Validate #817 (`48020099891`) — success, 228 passed. Сохранение блоков персоны и голоса покрыто тестами. Старый красный запуск оставлен в истории, не считается текущей ошибкой.
- [x] Прочитана реализация личной памяти и группового режима в `bot.py`: автосохранение включено в личке и группах; `/quiet` и `/wake` управляют только личными инициативами, `/enable` и `/disable` — только групповыми инициативами.
- [ ] Текущая правка `bot/PRODUCT_SPEC.md` синхронизирует устаревшие требования о выключенной по умолчанию памяти с кодом и `PROJECT_MEMORY.md`; дождаться CI для коммита `fd9d91c`.


### Дополнение — принципы автономной работы
- [x] Введено правило: отсутствие изменений допустимо; никаких коммитов ради активности.
- [x] Введён постоянный реестр технического долга с обязательным переносом нерешённых пунктов.
- [x] Добавлены требования к самопроверке diff, регрессиям, откату и разделению автоматических/ручных проверок.


### 2026-12-08 — согласование требований с работающей логикой
- [x] Проверен текущий HEAD `f8d756483e00e2cee53631938231158ab4f56557`; Validate run `48020462973` — success.
- [x] Проверены обработчики `owner_only_commands`, `start`, `on_message`, `respond`, `private_initiative_loop`, `group_initiative_loop` и `start_background_loops`.
- [x] Найдено устаревшее противоречие: `bot/PRODUCT_SPEC.md` описывал сбор как выключенный по умолчанию и включаемый администратором, хотя текущий код и `PROJECT_MEMORY.md` фиксируют автоматическую память; `/quiet`/`/wake` и `/enable`/`/disable` управляют только инициативами. Исправлена спецификация в коммите `fd9d91c3fd4a2ca70e03d0d4f7886ba5ddbf5887`.
- [ ] CI для `fd9d91c` ожидается (run `48020865579` был queued при последней проверке).
- [ ] Ручная проверка в Telegram остаётся за владельцем: личная память, диалог без повторного упоминания, /quiet-/wake и групповое /enable-/disable.
- [ ] Следующий пакет: после удаления устаревшего `/privacy` проверить polling/reconnect и обработку временных сетевых сбоев с регрессионными тестами; не возвращать уведомления/повторные согласия в UX.


### 2026-12-08 — отменённая ветка уведомления о памяти

- [x] Ранее добавленная команда `/privacy` отменена по прямому решению владельца: уведомление не должно становиться отдельной механикой UX.
- [x] Удалены `privacy_cmd` и два устаревших теста, которые требовали сохранения этой команды.
- [x] README и `bot/PRODUCT_SPEC.md` синхронизированы: предварительное согласие уже подтверждено владельцем, повторные согласия/уведомления не добавляются.
- [ ] Подтвердить полный `pytest -q` локально; GitHub Actions не перезапускать вручную. Если обнаружится quota/billing limit — немедленно выполнить стоп-кран.


### 2026-12-08 — первый гибридный слой разговора
- [x] Перед маршрутизацией добавлена классификация намерения, речевого действия, уверенности, тона и стратегии ответа.
- [x] Высокоуверенные простые реплики обслуживаются существующим офлайн-ядром; неоднозначные/фактические запросы направляются ИИ с кратким структурированным планом.
- [x] Режим OpenRouter off обходит детерминированный перехват, чтобы тестировать именно локальную Qwen3.
- [x] Регрессия старого теста «Интересно» исправлена; Validate #877 (`48025933365`) — success, 239 passed.
- [ ] Живой тест Telegram и тестирование Qwen3 на POCO X6 Pro остаются отдельными задачами; не собирать APK и не перезапускать хост автоматически.


### 2026-12-08 — голос Сказа в облачном и локальном ИИ
- [x] Перепроверены первоисточники персоны и речи; усилено правило «Сказ — житель мира, не помощник и не читатель книг».
- [x] Добавлен баланс странности и естественности: наблюдательность, сухая ирония, своенравие, личное мнение — без обязательных загадок и театральности.
- [x] Компактный запрос Qwen3 сохраняет ключевые разделы о голосе, каноне, собственных решениях, русском языке и повторах.
- [x] Validate #890/#891: 242 passed.
- [ ] Следующий шаг — улучшать контекстные речевые акты и проверять их на живых цепочках беседы; реальный хост не перезапускать без отдельного разрешения.


### 2026-12-08 — контекстные советы и поддержка
- [x] Не отвечать офлайн-заготовкой на просьбу о совете/поддержке, если в текущей беседе уже есть значимый контекст; передавать его ИИ.
- [x] Сохранить автономный уточняющий ответ для короткого запроса без истории.
- [x] Validate #898: 245 passed.
- [ ] Проверить качество на реальных цепочках личной и групповой переписки после обновления хоста.


### 2026-12-08 — продолжение контекстного диспетчера
- [x] Различать условное продолжение («а если», «в таком случае», «и тогда») и сохранять связь с предыдущей темой.
- [x] Выделять исправление недопонимания в отдельный акт `repair`.
- [x] Выделять просьбу о пояснении в акт `clarify`.
- [x] Проверить пять новых сценариев; Validate run `48030486510`: 250 passed, 3 subtests passed.
- [ ] Следующий шаг — проверить цепочки «рассказ → совет → уточнение → поправка» и работу с памятью без модели; отдельно проверить реальные личные и групповые чаты после обновления владельцем.


### 2026-12-08 — эмоциональная поддержка в голосе Сказа
- [x] Разработать отдельные правила поддержки и кризисной безопасности.
- [x] Расширить офлайн-классификатор сигналов тяжёлого состояния.
- [x] Передавать контекстные случаи ИИ-директору, а кризисные — в приоритетный безопасный маршрут.
- [x] Добавить правила для облачной и локальной модели.
- [x] Запретить извлечение психиатрических, психологических и кризисных подробностей в долговременную память.
- [x] Проверить Actions: 264 passed, 3 subtests passed.
- [ ] После обновления приложения проверить естественность поддержки на согласованных примерах.
- [ ] После обновления приложения оценить естественность поддержки на согласованных примерах.


### Уточнение 2026-12-08 — проверяемость памяти и доступ к ней
- Снимок ревизии теперь включает весь личный портрет, безопасный общий портрет и структурированную непрерывность; архив хранит именно эти версии, а не только открытые темы.
- В доказательства памяти можно ссылаться и на сообщения собеседника (db:<id>), и на прежние ответы Сказа (reply:<id>), чтобы не забывать собственные обещания и уже данные ответы.
- В личном чате команда /memory показывает собственные активные темы, обещания, вопросы, предпочтения, учтённые поправки и число сохранённых снимков. В группе команда продолжает показывать общую память группы.
- Дополнительно ужат компактный prompt локальной Qwen3; уточнена прямая поддержка в офлайн-ядре и распознавание формулировки о принятых таблетках как кризисного сигнала.


## Дополнение 2026-12-08 — живой собеседник и личная память

### Реализовано
- Личная категория `important_context` для добровольно рассказанной боли и предпочтений в поддержке, с evidence IDs и запретом переноса в group_context.
- Инициативный промпт использует релевантную личную непрерывность и допускает редкие приглашения в приключения.
- Персона/голос описывают не шаблонную поддержку и ассоциацию наркотиков со Сквозником и сладкой солью без ложной буквальной классификации.
- Личная география расширена Почтовым домом Трёх Узлов и Сухим Поворотом; обе точки явно неканонические.

### Следующий пакет
1. Проверить завершение Validate #48036660655 и всех последующих запусков после изменений западных локаций.
2. Добавить журнал выборов собеседника в сюжетах, если continuity-анализ не обеспечивает устойчивого воспроизведения последствий.
3. Проверить на живом экземпляре Telegram естественность поддержки, приватную память и редкие приключенческие инициативы. Не отправлять тестовые сообщения и не перезапускать хост без отдельного разрешения владельца.

### 2026-12-08 — защита локальной переписки
- [x] Отключить автоматическую выгрузку содержимого личных и групповых чатов в GitHub; оставить SQLite локально.
- [x] Не удалять уже существующие архивы; не обновлять их.
- [x] Сохранить отдельную отправку обезличенной технической диагностики.
- [ ] Проверить после CI, что архивный путь не запускается ни из обычного сообщения, ни из команд, ни из инициативного цикла.
- [x] Добавлен тест crash recovery для сбоя после записи дневной летописи и до обновления life_tick_day; первый запуск выявил только ошибку фильтра в самом тесте, исправление отправлено на повторную проверку.

### 2026-12-08 — межмировые советы
- [x] Сохранять советы по находкам в локальной SQLite с привязкой к точному сообщению, чату и автору.
- [x] Давать Сказу возможность принять, изменить или отвергнуть совет; сохранять его собственное решение.
- [x] Назначать повторный разговор через три игровых дня и сохранять поздний результат без повторной перезаписи.
- [x] Проверить изоляцию личных данных и очистку через forget_person_data.
- [x] Validate #1028: 277 passed, 3 subtests passed.
- [ ] Следующим шагом связать выбранное действие с реальным изменением состояния предмета/мира, а не только с записанным рассказом о решении; добавить тесты последствий и повторного запуска.

### 2026-12-08 — реальные последствия советов
- [x] Сопоставлять явное решение Сказа с ограниченным действием по конкретному предмету.
- [x] Отвергнутый или неясный совет не запускает эксперимент.
- [x] Применять действие через daily tick после трёх игровых дней; записывать результат в исследовательский журнал и дневную летопись.
- [x] Обеспечить идемпотентность между world-state и SQL checkpoint.
- [ ] После зелёного CI проверить живой диалог после обновления владельцем; без его разрешения не трогать Telegram-хост.

## Новые положения и план работ — 2026-12-08

### Архив и единая память
- Владелец повторно разрешил хранение личных и групповых переписок в закрытом GitHub, включая сообщения людей и ответы Сказа.
- Владелец выбрал plaintext gzip snapshots в приватном GitHub-репозитории ради простоты. Текущая реализация: отдельный файл на чат, фильтрация по периоду памяти, Telegram ID не экспортируются, debounce 15 секунд и не чаще одного обновления в час; отметка последней загрузки хранится в SQLite и переживает перезапуск. Это не шифрование; Git history сохраняет предыдущие снимки.
- Следующий технический пакет: подтвердить живую выгрузку, оценить рост Git history и выбрать retention/compaction; затем подключить контролируемый анализ приватных архивов и обезличенную оценку реальных диалогов.
- Не путать память Сказа и обучение модели: архивы нужны для поиска, continuity и оценки; изменение весов модели — отдельный проект.

### Админ-панель приложения
- Спроектировать Android UI для владельца: адресат, действие, текст-намерение, предпросмотр ответа в голосе Сказа, подтверждение, расписание, статус и журнал.
- Типы действий: написать человеку от Сказа; создать персональное событие/приглашение; передать Сказу смысл сообщения владельца и получить сформулированный им ответ.
- Авторизация только по закреплённому Telegram ID. Не запускать рассылки без предпросмотра/подтверждения.

### Проверка качества и готовность
- Не создавать гигабайты заранее написанных ответов. Вместо этого поддерживать персону/голос, память, книжный поиск, короткие fallback-шаблоны и проверочный набор сценариев.
- Добавлены 43 золотых кейса (13 офлайн-ответов + 30 проверок маршрутизации диспетчера) и 70 синтетических многоходовых цепочек (350 ходов) в `eval/`; Validate #48056931308 — success, 291 passed, 3 subtests. Следующий шаг — расширить золотые сценарии до 100–200 и добавить отдельные цепочки на долговременную память/перезапуск. Директорские проверки подтверждены Validate #1135 (`48063200661`): 296 passed, 3 subtests.
- Реальные архивы читать только через контролируемый доступ к приватному репозиторию; в документацию переносить лишь агрегированные выводы без личных подробностей, а в eval — только обезличенные примеры.
- Перед внешним тестом проверить Android на физическом устройстве, память после перезапуска, приватность между личкой и группой, реальную доставку инициатив, архивирование, admin controls, rate limits и fallback.
- Оценка на текущем состоянии: технический прототип около 60% до зрелой внутренней версии; готовность к закрытому внешнему тесту около 35–40%. Это инженерная оценка, не автоматическая метрика; основной блокер — реальная проверка Android/Telegram, политика хранения plaintext-архивов в Git history и админ-панель.

### Контроль долгих задач
- После 3–5 значимых операций сверять HEAD/CI и публиковать короткую контрольную точку.
- Если workflow остаётся in_progress необычно долго, повторно проверить его jobs/logs; если прогресса нет, сообщить подтверждённое состояние и блокер.
- Не повторять старые задачи, которые уже закрыты в TODO/CHANGELOG; перед новой работой сверять последний SHA и тесты.

### Дополнительный backlog — присутствие и медиа
- [ ] После безопасной памяти и админ-панели вернуться к Telegram-видеокружкам: сцена должна соответствовать текущему игровому дню, месту, погоде, занятию и недавним событиям Сказа; результат конвертируется в формат Telegram video note.
- [ ] Интегрировать геолокацию Android с явным runtime-разрешением, индикатором состояния и простым отзывом доступа. Не запрашивать и не использовать координаты незаметно.
- [ ] Не смешивать реальную геолокацию телефона и внутриигровую локацию Сказа. В сообщении о своём местоположении Сказ использует только состояние собственного мира.


## Следующий технический пакет: долговременная память после рестарта
1. Дождаться/проверить штатный CI для SQLite regression-тестов; не делать ручной workflow dispatch и не повторять запуски.
2. После подтверждения — расширить migration fixtures для старых схем messages, skaz_diary и профилей, сохраняя исходные данные.
3. Проверить read-only диагностику SQLite (integrity_check, наличие WAL/SHM, размер и доступность файла) и сформировать recovery-план без автоматического удаления или перезаписи базы.
4. Отдельно спланировать Android runtime restart test: закрытие/повторный запуск приложения, восстановление из того же файла БД, сохранность локальной модели и сервиса. Не собирать APK и не перезапускать живую службу без отдельного разрешения.


### 2026-12-08 — панель владельца в Android
- [x] Прочитана спецификация docs/ADMIN_CONSOLE_PLAN.md и актуальный Android UI/runtime.
- [x] Добавлен отдельный экран владельца, доступный из основного «Пульта Сказа».
- [x] Добавлена app-private JSON IPC-очередь; Python проверяет закреплённый owner ID и доступность личного чата.
- [x] Добавлены генерация черновика в голосе Сказа, предпросмотр, явное подтверждение/отмена, история и блокировка повторной отправки.
- [x] Validate #1168 (run 48065748784): 302 passed, 3 subtests; Android Kotlin compile check #17 (run 48065693229): success.
- [x] Добавлен SQLite-календарь сюжетных событий с временем/местом/адресатом и записью наступившего дня в летопись; факт встречи не считается подтверждённым автоматически.
- [x] Добавлена отложенная доставка сообщений с фоновым циклом, отменой, quiet-check и защитой от повторной отправки.
- [x] Добавлены системные Android date/time pickers для события и времени отправки.
- [ ] Собрать APK только после отдельного распоряжения владельца и проверить на устройстве.


## Android SQLite startup verification — 2026-12-08
- Android BotRuntimeService passes the app-private files/skaz directory to android_entry.run_bot; configure_runtime_paths() centralizes and resolves runtime data/lore paths and exports SKAZ_DATA_DIR, SKAZ_LORE_DIR, and SKAZ_STATUS_FILE before importing bot.
- storage.DB therefore resolves to the app-private files/skaz/group_chronicle.db; bot.main() runs init_db() and then a read-only record_sqlite_health() check.
- Startup diagnostics record only database existence/size, readability, WAL/SHM presence, and quick/integrity-check results. No path, transcript, participant ID, prompt, or credential is written.
- Added regression coverage for Android path binding and metadata-only health logging. This is a Python integration test, not a physical Android process-restart test.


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


### 2026-12-08 — SQLite connection lifecycle and legacy migration verification
- [x] Test connection cleanup on successful commit and rollback; preserve transaction semantics while closing every handle.
- [x] Cover every current additive migration in `storage.init_db()` with representative legacy rows and default values.
- [x] Validate #1244 (`48070136043`) — success: 316 passed, 3 subtests; Python compileall passed.
- [ ] Physical Android restart/reopen check remains a manual owner-controlled step; no APK packaging or live service restart was performed.
- [ ] Next code-quality package: extend the deterministic dialogue evaluation set and add explicit long-term continuity/restart cases, without using raw private transcript text.


## Идемпотентность личного выбора Сказа — 2026-12-08
- В `storage.resolve_skaz_life_choice()` добавлен `BEGIN IMMEDIATE`: проверка pending → фиксация выбранного варианта теперь сериализована на уровне SQLite. Два параллельных callback не смогут оба прочитать pending и применить разные последствия.
- Добавлен regression-тест: первый выбор фиксируется, повторный противоположный выбор отклоняется, после чтения из базы сохраняются исходный ключ, последствие, проект и timestamp.
- Существующие daily adventures, NPC encounters/events и shop purchase уже используют уникальные ключи/транзакции для защиты от повторов; этот пакет закрывает найденную гонку именно в переходе life choice.
- Проверка относится к SQLite-коду и автоматическому CI. Поведение на Android-устройстве и восстановление после физического отключения питания не подтверждались.

### 2026-12-08 — durable personal memory
- [x] Prove private profile, group-safe profile, structured continuity and revision history survive a fresh Python process and repeated DB initialization.
- [x] Prevent large backlogs from being marked analysed before their rows were included in the saved memory batch.
- [x] Harden untrusted model/persisted status values in continuity parsing, merging and retrieval.
- [x] Validate #1264 (`48071998571`) — success: 320 passed, 3 subtests; runtime Python compile passed.
- [ ] Physical Android process-kill/restart check remains owner-controlled; no APK packaging or live Telegram service restart.


### 2026-12-08 — NPC consequence atomicity
- [x] Inspect meeting and promise transitions for duplicate side effects under concurrent background ticks/callbacks.
- [x] Serialize meeting acceptance/completion and promise resolution before reading pending/open rows; gate meeting deeds/trust/ledger updates on the winning conditional update.
- [x] Add a persistence/replay test for encounter → meeting → promise → trust changes.
- [x] Validate #1279 (run 48073719656) — success; compileall and SQLite storage test step passed. Do not infer Android or Telegram runtime behavior from unit tests.


## Обязательное правило единой разработки Windows/Android (2026-12-09)

- Windows и Android не получают разные личности, prompts, intent dispatchers, память, fallback или логику выбора сюжета.
- Оба локальных чата идут через один bot.process_local_chat_message() → on_message() → respond() и общие модули core_engine, ai_orchestrator, ai_gateway, local_model, storage, creative_context и lore retrieval.
- Android JSON-история — UI-зеркало общей SQLite-истории; старые JSON-диалоги мигрируются в SQLite. Windows читает ту же локальную SQLite. Базы на разных устройствах пока не синхронизируются.
- Открытие локального чата не должно запускать Telegram API/polling или требовать Telegram Bot Token. Telegram-служба включается отдельным явным действием.
- Любая новая функция характера/общения проходит одинаковый набор тестов на обеих платформах. Различия ОС ограничиваются UI/IPC/secure storage/local inference.
- APK/Gradle и Windows EXE builds только вручную после прямого разрешения владельца. Python CI не считается сборкой приложения.
- Перед завершением каждой задачи проверить устаревшие файлы и сведения и обновить документацию.
