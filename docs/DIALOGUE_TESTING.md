## Актуальный статус — 2026-12-10, PR #62

PR #62 merged: `646b6d29e5c754bed41528ca7182595f35d7e30d`. Validate run `48497579167` завершился SUCCESS, включая полный pytest и synthetic production replay.

В offline reflective fallback добавлены естественные вопросительные конструкции и формы слов. Четыре новые регрессии проверяют свободу, изменение человека, время и смелость. Они проверяют доступность подходящей личной рефлексии в fallback, а не художественное качество реальной LLM.

---

## Актуальный статус — 2026-12-10, PR #61

PR #61 слит в main: `448f45922c7fc7aaafa7e1d34f012e582dc95578`. Полный Validate CI завершился SUCCESS, включая полный pytest, offline core, dialogue cases/chains, Android Python bundle audit, compileall и synthetic conversations через production response pipeline.

Объём корпуса на момент checkpoint:
- 100 production scenarios /139 turns;
- 150 offline single cases;
- 71 multi-turn chain /354 turns;
- 72 voice-review cases.

Эти тесты проверяют маршрутизацию, передачу контекста, ограничения offline core и регрессии. Fake provider не позволяет делать выводы о художественном качестве реального Qwen/OpenRouter. Не запускались Telegram, live AI, APK/Gradle, Windows EXE и физические device smoke tests.

Исправление PR #61 дополнительно проверяет, что общий Windows/Android local-chat bootstrap использует тот же creative root, который был захвачен при импорте `creative_context`. Путь явно передаётся в refresh; несовпадение завершается понятной ошибкой.

---

# Тестирование диалогов Сказа

## Что проверяет лаборатория

`python tools/skaz_dialogue_lab.py` прогоняет синтетические беседы через настоящий
`bot.respond()`: сбор контекста, маршрутизацию, автономное ядро, сборку промпта,
сохранение летописи и обработку отказа провайдера.

Сценарии лежат в `eval/runtime_dialogue_scenarios.json`. Отчёт содержит реплики
пользователя и Сказа, число обращений к адаптеру ИИ и причины провалов.

## Актуальный объём проверок — 2026-12-10

Main after PR #51:
- Production pipeline: **100 scenarios /139 turns**, synthetic fake provider; Post-merge Validate run `48464229738` — 100/100 passed.
- Offline core corpus: **150/150 single cases** and **71/71 multi-turn chains /354 turns**.
- Core tests: **86 passed +61 subtests**; full Python suite: **575 passed +61 subtests**.
- Voice-review corpus: **72 synthetic cases**; 20 new cases have reference answers for manual review. This is not a live LLM quality score.

Эти числа подтверждены на main после PR #51 merge SHA `5dfadeb913baf16d4612b602d2b849e37171c904`; post-merge Validate run `48464229738` завершился SUCCESS. Успешный synthetic run подтверждает маршрутизацию и сохранение контекста в harness, но не оценивает художественное качество реального Qwen/OpenRouter ответа и не заменяет физические проверки приложений.

## Изоляция и ограничения

- Используются только вымышленные тестовые реплики и отдельная память в RAM.
- Telegram polling, Telegram API, реальные переписки и пользовательская SQLite не запускаются и не читаются.
- Адаптер ИИ заменён предсказуемым тестовым ответчиком: тестируется реальный маршрут и переданный контекст, но не качество настоящего Qwen/OpenRouter.
- В тестовом прогоне OpenRouter выключен. Никаких внешних запросов лаборатория не делает.
- Это регрессионный стенд, а не замена ручному тестированию приложения на Windows/Android.

## Запуск

```bash
python tools/skaz_dialogue_lab.py
pytest -q tests/test_dialogue_runtime_lab.py
```

В CI JSON-отчёт публикуется отдельным артефактом Actions. Чтобы добавить сценарий,
добавь объект в JSON с уникальным `id`, последовательностью `turns`, проверками
`expected_any` / `forbidden` и при необходимости `ai_replies`.

## Повседневные беседы и оценка качества

В runtime-сценариях есть короткие обычные сообщения: приветствие, «как дела?»,
«как погода?», «чем занимаешься?», «что нового в Кагалоте?» и личный вопрос
«скучал по нашим разговорам?».

Для каждого ответа можно задать поле `quality`: `contains_all`, `contains_any`,
`not_contains`, `max_chars`, `has_question`, `not_generic`. Отчёт сохраняет
результат проверки и пояснение, что именно делает ответ естественным или
неуместным. Это прозрачные эвристики и авторские критерии, а не заявление,
что CI умеет измерять человеческое впечатление. Реальные ответы Qwen/OpenRouter
нужно отдельно прогонять на доступном устройстве/сервере с включённым провайдером.


## Параллельные изолированные беседы

Чтобы прогнать сценарии как несколько независимых окон, используй:

```bash
python tools/skaz_parallel_dialogue_lab.py --workers 8
```

Каждый сценарий запускается в отдельном Python-процессе со своей историей и временным окружением. Это важно: обычная лаборатория подменяет зависимости на уровне модуля, поэтому параллельные диалоги в одном интерпретаторе могли бы смешать память и ответы. Число процессов ограничено 16. Можно передать свой набор сценариев через `--scenarios` и сохранить отчёт через `--output`.

Параллельный режим остаётся синтетическим: он не открывает реальные окна Telegram, не читает пользовательскую SQLite и не вызывает Qwen/OpenRouter. Он проверяет маршрутизацию и поведение настоящего `bot.respond()` с изолированным тестовым адаптером ИИ.


Отдельный storage-to-production integration test в PR #51 проверяет, что после SQLite reopen реальный `bot.respond()` получает continuity текущего пользователя и не получает личную память другого пользователя. Этот тест дополняет, а не дублирует уже существующие subprocess/WAL restart tests; PR #51 merged; post-merge Validate run `48464229738` passed.
