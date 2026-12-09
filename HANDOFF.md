# HANDOFF — текущая передача работы

Последняя актуализация: 2026-12-09. Читай сначала AGENT_PLAYBOOK.md.

## Проект
Telegram-бот и приложения «Сказ» по серии книг «Сломанный сказ». Windows desktop и Android — две оболочки одного персонажа и одного Python-ядра.

## Рабочая ветка
- fix/local-chat-runtime-and-creative-retrieval.
- Работа ведётся отдельно от main; не считать изменения влитым релизом.
- Validate #1856 (run 48255854517) на HEAD 6cacbaf11b303c00471346a4d6eb7e75f6b6ee1c — success: 477 passed, 3 subtests; Android bundle audit, compileall и synthetic dialogue lab прошли. После этого менялись только handoff/playbook-документы.
- APK/Gradle и Windows EXE не собирались и не должны собираться до прямого распоряжения владельца.

## Главное архитектурное правило
Не разрабатывать Windows и Android по отдельности. Общими являются process_local_chat_message() → on_message() → respond(), persona/voice, классификация, книжный и creative retrieval, память, world/life state, AI orchestration и fallback.

## Текущий пакет в работе
- Удалён отдельный Android-only prompt builder reply_to_android_chat; обе платформы направляются в общий обработчик on_message/respond.
- Windows desktop/skaz_desktop.py вызывает process_local_chat_message.
- Android local-only и Telegram-mode IPC используют тот же callback.
- Android JSON transcript становится UI-зеркалом SQLite; старые JSON-сообщения мигрируют в SQLite с сохранением времён и проверкой повторного импорта.
- Локальный чат не регистрирует новый Telegram-контакт, не вызывает Telegram API и не требует Telegram token.
- В общий prompt добавлена turn-specific директива по типу диалога; вариативность offline core использует контекст хода, а не только chat ID.
- Добавлены parity/history migration tests; Validate #1856 подтвердил полный Python suite и Android bundle audit.
- Последний пакет диалоговой полировки: вариативные grounded-ответы о занятии/погоде/новостях, контекстные fallback для follow-up/correction/disagreement/agreement/advice/support, отдельные директивы agreement/greeting/gratitude/farewell и три новые сценария eval. Первая попытка synthetic lab выявила неверный ключ user/message в новых сценариях; исправлено на штатное поле message, обновлены ожидания для вариативной погоды/новостей. Повторный CI ожидается.

## Проверки и ограничения
- Validate #1856: 477 passed, 3 subtests; Android bundle audit (29 root modules, 27 reachable), compileall и synthetic dialogue lab успешны.
- Новый пакет требует полного pytest/compileall/synthetic lab и Android bundle audit.
- Физический Android, Windows EXE, Android Gradle/APK, live Telegram/OpenRouter не проверялись.
- Не отправлять реальные Telegram-сообщения, не перезапускать хост и не публиковать сборки.
- Build workflows APK/EXE — manual-only; запускать только после прямого распоряжения владельца.

## Безопасность архива
На 2026-12-09 репозиторий был Public и содержал два исторических gzip-архива в conversations/. Содержимое не открывалось. Не читать/копировать эти архивы. Владелец должен приватизировать репозиторий и проверить Git history/access; простое удаление текущих файлов не убирает историю. Runtime upload отключён.

## Следующие задачи
1. Python CI зелёный. Следующий шаг — расширить диалоговый benchmark и подготовить безопасные platform smoke tests без сборки.
2. Проверить полный parity path: одинаковый prompt/context/memory/fallback, миграцию старой Android JSON history, локальный режим без Telegram.
3. Дождаться CI последнего пакета диалоговой полировки; затем продолжить benchmark: follow-up, смена темы, коррекция, несогласие, юмор, small talk, советы, эмоциональная/кризисная поддержка, вопросы о каноне, слухи, повторяемость и возврат к теме после перезапуска.
4. Сверять новые тестовые ответы с bot/SKAZ_PERSONA.md, bot/SKAZ_VOICE.md, creative/ и lore/. Не выдавать черновики creative за произошедшие события или книжный канон.
5. Сверить все устаревшие README/планы/реестры с фактическим кодом и обновлять их после каждого пакета.


## Текущее состояние передачи работы — 2026-12-09

- Рабочая ветка: `fix/local-chat-runtime-and-creative-retrieval`.
- Предыдущий проверенный HEAD: `89f96887ca427d9457fe04cfa21359cfcd56e77d`; последние изменения диалога собраны в одном commit: `98d1dc952e61961941da76e66b814e245525a1bc`.
- Последний подтверждённый зелёный CI: `48300750427` на HEAD `b0517174116d77a73f2f02ec2d2dc8060edd23c6` — SUCCESS: 495 passed, 3 subtests passed. Следующий commit `ce890799b6726921981b933c7b48f4363e2b81ee` выявил 3 регрессии в компактном локальном prompt и проверках платформенной нейтральности; исправления внесены в текущем commit, новый CI ожидается.
- Исправлены причины, подтверждённые тем логом: отсутствующий импорт `analyze_message` в тестовом модуле; потеря темы при коротком согласии без реплики Сказа; контекстное продолжение поддержки; сравнения, зависевшие от регистра; классификация явного отрицания намерения причинить себе вред как отдельное уточнение безопасности, а не как поправка к факту.
- Исправления подтверждены полным CI на указанном HEAD. После следующего commit требуется дождаться нового полного отчёта.
- Аудит `creative/` не завершён: в текущем дереве 105+ Markdown-файлов мастерской и 12 runtime companion-файлов. Центральные README, интеграционное руководство, летопись, реестр NPC, индексирование и runtime README проверены; требуется чтение оставшихся материалов и проверка ссылок/исполняемых блоков.
- Android/Windows сборки не запускать до отдельного разрешения владельца. Следующий шаг — дождаться одного полного CI-отчёта по текущему HEAD, затем исправить оставшиеся причины единым набором.

- В предыдущем цикле несколько commits были отправлены до завершения предыдущих CI runs, что создало лишние прогоны. Это зафиксировано как ошибка процесса; теперь действует правило ожидания CI перед следующим push.
