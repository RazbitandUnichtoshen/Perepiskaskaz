# Передача работы: Сказ

## Читать в первую очередь
1. `ARCHITECTURE.md` — кто за что отвечает, поток сообщения и правила объединения модулей.
2. `FEATURE_REGISTRY.md` — единственный реестр функционального статуса.
3. `TODO.md` — только актуальные незакрытые задачи.
4. `bot/SKAZ_VOICE.md` и `bot/SKAZ_PERSONA.md` — характер и речь Сказа.
5. `CHANGELOG_WORK.md` — история изменений и решений.
6. `HANDOFF_HISTORY.md` — старые подробные handoff-записи, оставленные для справки; их статусы могут быть устаревшими.

## Репозиторий и правила работы
- Репозиторий: https://github.com/RazbitandUnichtoshen/Perepiskaskaz
- Основная ветка: `main`. Владелец разрешил прямые изменения в этом репозитории.
- Перед работой проверить актуальный HEAD, файлы и Actions. Не полагаться на старые SHA в истории.
- Владелец предпочитает короткие отчёты и выполнение работы без повторных вопросов.
- Не создавать повторную память, календарь, NPC, приключения, проекты или отношения — сначала сверять реестр и архитектуру.
- Можно объединять файлы, если они действительно владеют одной ответственностью. Сохранять историю, обновлять импорты, инструкции и регрессионные тесты.
- Не сливать разные доменные области только ради уменьшения количества файлов.

## Важные решения владельца
- Сказ — самостоятельный житель мира, а не обычный помощник в фэнтезийной маске. Единственный книжный канон — серия «Сломанный Сказ»; не переносить в неё отдельную биографию Telegram-Сказа и не придумывать факты о канонических персонажах.
- Личная память и групповая память разделены. Чувствительные личные сведения не переносятся в группы.
- Архивы переписок — gzip без шифрования в приватном GitHub; gzip не является защитой. Git history сохраняет старые версии, поэтому retention/compaction ещё требует решения.
- Сказ должен оставаться полезным при сбое ИИ, но не выдумывать факты, состояние мира или содержимое изображений.
- Поддержка в сложных темах — бережная, без диагноза и без подмены экстренной помощи.
- Инициативные сообщения ограничены частотой и quiet hours; пользователь должен сам начать личный чат с ботом.

## Текущая техническая точка — 2026-12-08
- Последний проверенный кодовый HEAD `main`: `423c5af0a1d38018a5ee70222e3f5fc7bb33c7c0`; после него обновлялась только документация.
- PR #5 (provider circuit breaker/local fallback) влит: `0a4fd68bdb600e1be798778c7446500327d41cdc`; Validate run `48123573120` — success, **384 passed, 3 subtests passed**.
- PR #6 (optional SQLite FTS5/BM25 retrieval) влит: `9bf526188866b00dd1a027bb1ce05cc0f7a9818e`; Validate run `48124673239` — success, **385 passed, 3 subtests passed**.
- PR #7 (recovery of deferred personal/group memory analysis) влит: `23cc0a260ade255616007cb25c7648cf038fc32c`; Validate run `48125435371` — success, **388 passed, 3 subtests passed**; compileall прошёл.
- `storage.py` теперь поддерживает FTS5/BM25 с русским prefix matching, триггерами и безопасным Python fallback при отсутствии FTS5; переписки не отправляются во внешние embedding-сервисы.
- `bot.py` запускает SQLite-backed memory recovery loop: по умолчанию раз в 5 минут поднимает одну consent-разрешённую отложенную задачу, чередуя личную и групповую память; выключенный OpenRouter/дневная квота блокируют запуск до восстановления.
- PR #8 (кэш книжного BM25-индекса) влит: `423c5af0a1d38018a5ee70222e3f5fc7bb33c7c0`; Validate run `48126048120` — success, **389 passed, 3 subtests passed**.
- `relevant_lore()` строит BM25-индекс один раз на текущий снимок `LORE_DOCS`, переиспользует его между ответами и инвалидирует при изменении lore; канонические приоритеты сохранены.
- Аудит MIT-проектов и решения о заимствовании: `docs/OPEN_SOURCE_CORE_REVIEW.md`; в PR #5–#8 сторонние исходные файлы и новые runtime-зависимости не добавлялись.
- В `lore/books/` лежат пять рукописей серии «Сломанный Сказ»; `lore/characters/` содержит карточки персонажей. `load_lore()` читает вложенные Markdown-файлы, а `relevant_lore()` выбирает до 12 фрагментов общим лимитом 16 000 символов.
- `telegram_delivery.py` отправляет части ответа последовательно; Telegram API ошибки пробрасываются, дневник обновляется только после завершения отправки всех частей.
- `storage.py` атомарно регистрирует `(chat_id, telegram_message_id)` в `telegram_message_receipts`; повторный update не вызывает повторную запись/ответ, receipts старых и импортированных сообщений учитываются.
- Выделены `ai_orchestrator.py` (очередь/приоритеты/local fallback), `local_model.py` (Android LiteRT-LM) и `ai_runtime_state.py` (общие блокировки, уведомления о квоте, runtime-status); `bot.py` сохранил совместимые адаптеры.
- `diagnostics.py` остаётся единственным владельцем технического журнала; события `dialogue_core_reply` теперь сохраняют только allowlisted classifier metadata (`intent`, `act`, `strategy`, `confidence`), без текста сообщений.
- Validate run `48078770867` — success: **337 passed, 3 subtests passed**; compileall прошёл.
- Выделен `fallback_responses.py`: резервные ответы после отказа провайдера вынесены из `bot.py`; SQLite-зависимости передаются callback-функциями, поэтому модуль можно тестировать отдельно.
- Добавлены `tests/test_fallback_responses.py` и `ARCHITECTURE.md`; workflow compileall проверяет новые runtime-модули.
- Предыдущий Validate #1289 (run `48076224965`) — success: **329 passed, 3 subtests passed**; compileall прошёл. В первых прогонах выявлена несовместимость старых monkeypatch-тестов, исправлена совместимым адаптером.
- Предыдущий runtime-пакет Validate #1283 (run `48074498008`) также прошёл.
- End-to-end code review: команды проходят отдельный `filters.COMMAND` handler; обычные реплики сохраняются в `on_message`, затем `respond` собирает историю/контексты, выбирает offline/AI/fallback и отправляет ответ. Канон-история и дневник обновляются только после успешной доставки финального ответа.
- Добавлена AST-регрессия на общий вызов канон-истории для обеих веток.
- Книжные материалы доступны Сказу через retrieval, а не дообучение. Поиск работает по всем вложенным Markdown-файлам `lore/`; отсутствие совпадений не даёт модели права выдумывать канон. Тесты должны использовать только подтверждённые книжные факты либо явно нейтральные синтетические данные.
- Mock end-to-end проверяет реальный путь `on_message → respond` с подменёнными внешними зависимостями → Telegram delivery → канон-история → дневник → планирование архива. Отдельно проверяются повторные updates и ошибки частичной доставки. Короткие продолжения ищут память по контексту вместе с текущей репликой. Структурированная память хранит происхождение записей: прямое сообщение человека, ответ Сказа, явная поправка, предположение или пересказ; старые неклассифицированные записи считаются предварительными. Это не заменяет проверку живого Telegram и реальной фоновой загрузки архива.
- Не считать CI подтверждением работы на физическом Android или живом Telegram.

## Рабочая ветка — 2026-12-09

Текущая незавершённая ветка: `fix/local-chat-runtime-and-creative-retrieval`. Она ещё не влита в main. Python Validate #1830 (run 48251197819) — success: 470 passed, 3 subtests; bundle audit, Python compileall и synthetic dialogue lab прошли. APK/Gradle и физический Android не запускались.

- Исправлен startup lookup творческой мастерской: bot.py теперь явно импортирует и вызывает refresh_creative_docs(), вместо обращения к неопределённому CREATIVE_DOCS.
- creative_context.py рекурсивно читает .md/.MD, убирает UTF-8 BOM, изолирует ошибки одного повреждённого файла, пишет диагностику каталога и использует stat-signature cache: 105 файлов не перечитываются полностью на каждом ходе.
- Android ChatActivity запускает ACTION_LOCAL_CHAT без чтения Telegram Bot Token. Локальный entrypoint очищает TELEGRAM_BOT_TOKEN и запускает android_chat_loop вместе с независимым living_world_loop; bot.main()/run_polling не вызываются.
- Если Telegram-служба уже работает, её режим не меняется при открытии чата. Главный экран и BootReceiver явно запускают Telegram-режим; переключение с local-only режима выполняется через остановку/перезапуск службы.
- Пакет Android синхронизирует lore/ и creative/ с включёнными assets, удаляя устаревшие локальные файлы перед копированием. Статический bundle audit проверяет проводку local-chat и creative retrieval.
- Офлайн-вариативность локального диалога зависит от последних реплик; при сбое AI используется обычный in-character fallback. Новые сюжетные сцены не навязываются на обычные вопросы «как дела?». Текущая реплика не дублируется в истории и отдельном поле prompt. Кэш мастерской инвалидируется при добавлении/изменении/удалении файла. Диалоговый director передаёт модели отдельные инструкции для follow-up, correction, clarification, disagreement, support и crisis-support.
- Добавлены регрессионные тесты на поиск creative docs, local-only runtime, вариативность fallback и отсутствие дублирования текущей реплики в контексте. Validate #1830: 470 passed, 3 subtests.
- **APK/Gradle-сборка не запускалась.** Не запускать сборку до отдельного разрешения владельца; физическое Android-тестирование также не выполнялось.

## Ограничения эксплуатации
- Не собирать/публиковать APK без отдельного распоряжения.
- Не перезапускать живой Telegram-хост и не отправлять инициативные или тестовые сообщения без отдельного распоряжения.
- Не публиковать тексты личных переписок, токены, ключи или другие секреты.
- После значимого пакета дождаться одного штатного CI, записать его результат и отдельно указать непроверенные ручные действия.

- Windows runtime parity: `desktop/skaz_desktop.py` now launches the existing `bot.py` as a child runtime, not a second simplified chat. The Windows control panel exposes Telegram runtime start/stop, Android polling exclusivity guard, DPAPI-protected credentials, OpenRouter/local Ollama settings, the existing owner-panel IPC (draft/approve/cancel/calendar), SQLite overview, canon search and bot logs. `local_model.py` gained an Ollama adapter; Android LiteRT-LM remains unchanged. Windows and Android data folders are separate; GitHub archive upload is supported, but bidirectional SQLite merge is not implemented. Telegram Bot Token/API keys cannot be extracted from Android Keystore or GitHub Actions Secrets and must be entered once into the Windows vault. Do not start Windows runtime until Android polling is stopped.
