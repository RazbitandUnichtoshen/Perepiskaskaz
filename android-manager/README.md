# Пульт Сказа — автономное Android-приложение

Цель проекта — запускать и обслуживать Telegram-бота «Сказ» через автономное Android-приложение.

## Возможности текущей реализации

- Встроенный CPython 3.11 через Chaquopy 17.2; поддерживаются 64-битные и совместимые 32-битные ARM-устройства.
- Модули бота подключаются из корня репозитория.
- В APK включаются книжные материалы из `lore/` и файлы персоны из `bot/`.
- Используются `python-telegram-bot`, `python-dotenv` и Android wheel `aiohttp 3.10.10`.
- SQLite-база, статус и журналы хранятся в закрытой папке приложения.
- Журнал приложения ротируется автоматически: текущий файл до 2 МБ и две резервные копии.
- Отдельный `diagnostics.jsonl` сохраняет структурированные события ИИ/Telegram с ротацией и без текста переписки.
- При настройке Fine-grained GitHub token технический отчёт автоматически синхронизируется в приватный diagnostics/android/latest.jsonl. Архивы переписок синхронизируются из bot.py в закрытый GitHub как gzip-сжатые plaintext snapshots. Gzip — только сжатие, не шифрование; доступ к репозиторию должен быть ограничен.
- Отдельная foreground-служба запускает Python в процессе `:bot`.
- Кнопки запуска, остановки и перезапуска, автоматическое обновление статуса и просмотр журнала.
- Необязательная загрузка локальной Qwen3 0.6B INT4 (~328 МиБ) через Android Download Manager; модель проверяется по SHA-256 и запускается через LiteRT-LM.
- Необязательный автозапуск после перезагрузки телефона.
- Telegram Bot Token обязателен; OpenRouter API Key необязателен. Без него запускается автономное офлайн-ядро. Оба значения, если заданы, сохраняются локально зашифрованными AES-GCM; ключ шифрования хранится в Android Keystore.
- Токены не вшиваются в APK и не записываются в GitHub.

План встроенной локальной языковой модели: [LOCAL_LLM_PLAN.md](LOCAL_LLM_PLAN.md). Она будет отдельным слоем поверх автономного ядра; загрузка модели не обязательна для запуска.

## Первая настройка

1. Установить подписанный APK «Пульт Сказа».
2. Ввести Telegram Bot Token. OpenRouter API Key можно оставить пустым: Сказ запустится на автономном ядре. Для сложных ответов позже можно добавить ключ.
3. При подключении OpenRouter можно изменить модель; по умолчанию используется `openrouter/free`.
4. Нажать «Сохранить токены и настройки».
5. Нажать «Запустить Сказа».
6. Для длительной работы разрешить приложению работу без ограничений батареи. При желании включить автозапуск после перезагрузки.
7. Для диагностики и архивов используй Fine-grained token только для Perepiskaskaz с разрешением Contents: Read and write. Вставь его в соответствующее поле и сохрани настройки. Токен из GitHub Actions Secrets сам в приложение не переносится. Не используй классический токен с доступом ко всем репозиториям.

Пустое поле токена не стирает ранее сохранённое значение. Для удаления секретов есть отдельная кнопка. После изменения ключей перезапусти бота, чтобы новый процесс перечитал настройки.

## Постоянная подпись APK — обязательна для обновлений без потери данных

Android разрешает обновлять приложение поверх установленного только APK, подписанным тем же ключом. Поэтому в репозитории нельзя хранить signing keystore: он должен оставаться приватным.

Для этого проекта подготовлен отдельный signing keystore. Его нужно один раз добавить в GitHub Actions secrets репозитория:

1. Открой GitHub: **Settings → Secrets and variables → Actions → New repository secret**.
2. Создай четыре секрета с именами ниже.
3. Значения находятся в подготовленном файле `GITHUB_SECRETS.txt` (он не хранится в репозитории).
   - `ANDROID_KEYSTORE_BASE64`
   - `ANDROID_KEYSTORE_PASSWORD`
   - `ANDROID_KEY_ALIAS`
   - `ANDROID_KEY_PASSWORD`
4. После добавления секретов следующий workflow соберёт и debug, и release APK с постоянной подписью.

Не публикуй файл keystore и значения секретов. Не удаляй и не заменяй keystore после установки подписанного APK: без исходного ключа нельзя будет обновить приложение поверх текущего, сохранив данные.

SHA-256 fingerprint сертификата: `93:B9:37:D9:74:FF:BB:60:A5:EC:C9:57:B5:37:BA:B5:75:0A:BD:87:AE:2D:42:5C:B2:7C:E9:2D:CC:28:A8:6D`.

Если установить ранний APK, подписанный временным debug-ключом, а затем перейти на постоянную подпись, Android может потребовать удалить прежнюю версию. Поэтому для обычного использования дождись сборки после добавления четырёх секретов и устанавливай именно подписанный APK.

## Безопасность и данные

- Секреты шифруются AES/GCM/NoPadding.
- AES-ключ создаётся в Android Keystore и не экспортируется.
- Android backup отключён, чтобы зашифрованные настройки не переносились без ключа.
- База SQLite и файлы памяти находятся в приватной папке приложения.
- Обычное обновление APK с той же подписью сохраняет приватные данные приложения.
- Удаление приложения удаляет локальные данные и ключ шифрования.
- `bot.log` хранится только на устройстве и может включать диагностические traceback; перед ручной отправкой проверяй его.
- В `diagnostics/android/latest.jsonl.gz` отправляется только отдельная структурированная диагностика: время, этап, модель, HTTP-код и тип ошибки; тексты сообщений, промпты, Telegram ID и API-ключи туда не включаются. Архивы переписок хранятся отдельно: `conversations/v2/private_<digest>.jsonl.gz` и `conversations/v2/group_<digest>.jsonl.gz`. В них есть текст сообщений и имена участников; прямые Telegram ID не включаются в содержимое или имена файлов (используется детерминированный SHA-256 digest, который не следует считать анонимизацией); известные форматы токенов/ключей маскируются. Архивы сжаты gzip, но **не зашифрованы**. Удаление или замена файла в `main` не удаляет его старые версии из Git history. Не передавай доступ к репозиторию посторонним и не используй архивы как публичные примеры.
- GitHub token хранится на устройстве в Android Keystore/AES-GCM. Он не вшивается в APK и не берётся автоматически из GitHub Actions Secrets. Отозвать его можно в GitHub Settings → Developer settings → Fine-grained tokens.

## Ограничения Android

Android может ограничивать фоновую работу и автозапуск в зависимости от производителя и энергосбережения. Системные разрешения пользователь подтверждает самостоятельно. Уведомление о работе бота остаётся видимым, пока служба активна.

## Сборка и проверки

GitHub Actions workflow **Build Skaz Manager APK** запускается при изменениях Android-приложения, Python-модулей и книжных материалов, а также вручную. Перед сборкой проверяется синтаксис Python. Без signing secrets создаётся только временно подписанный debug APK для проверки сборки. После настройки четырёх секретов дополнительно создаётся постоянный подписанный release APK.

До проверки на реальном Android-устройстве APK не считается полностью протестированным релизом.

## Панель владельца — первый слой в исходниках
В main добавлен отдельный экран «Панель владельца»: выбор уже открытого личного чата, три типа поручения, генерация черновика голосом Сказа, предпросмотр, подтверждение/отмена и история статусов. Android UI общается с Python-runtime через app-private JSON-очередь; Python повторно проверяет закреплённый Telegram ID владельца и доступность личного чата. Отправка сохраняется в дневнике Сказа и защищена от повторного подтверждения. Для человека, отключившего инициативные сообщения через /quiet, панель отправку не предлагает.

В экран добавлены системные выборщики даты/времени, поле места события и необязательная дата отложенной отправки. Событие после подтверждения сохраняется в SQLite-календаре вместе с адресатом, временем, местом и днём мира; его наступление отражается в летописи, но не означает, что встреча действительно состоялась. Отложенные сообщения доставляются фоновым циклом и могут быть отменены до начала отправки. Для дат требуется часовой пояс устройства; сервер хранит время в UTC. Код пока не собран в APK и не проверен на реальном устройстве.

## Архив памяти — статус
Полные личные и групповые переписки нужны для непрерывной памяти Сказа и анализа качества. По решению владельца используется более простой вариант: отдельные gzip-снимки per-chat в приватном репозитории, без шифрования. Синхронизация откладывается на 15 секунд после активности и ограничена одним обновлением в час на чат; отметка последней загрузки хранится в SQLite между перезапусками. `SKAZ_ARCHIVE_ENABLED=0` отключает выгрузку; без `SKAZ_GITHUB_TOKEN` выгрузка не выполняется. Это сжатие, а не защита шифрованием; Git сохраняет историю предыдущих снимков.


## SQLite startup diagnostics (2026-12-08)
Android runtime startup now records a read-only SQLite health snapshot after schema initialization. The database path is explicitly bound to the app-private files/skaz directory before importing the bot. Only health metadata is recorded; conversation content and filesystem paths are excluded. Physical device verification remains pending.


## Android SQLite startup verification — CI result (2026-12-08)
- Validate #1205 (run 48067781669) — success: **310 passed, 3 subtests passed**. Includes Python compileall and all tests, including the Android private-path binding and metadata-only SQLite startup diagnostic.
- Android Kotlin compile check #21 (run 48067541309) — success; Kotlin/Java compile tasks passed. No APK packaging or device installation was performed.
- Validate #1195 initially failed because two test lines were concatenated during file editing; fixed in c18d9f7 and the full Validate #1205 run passed. No workflow rerun or manual dispatch was used.
- Runtime startup now checks SQLite after init_db() using read-only quick_check/integrity_check and logs only operational metadata. Actual physical Android restart/database persistence remains unverified.


### Панель владельца — календарь и планировщик
- Validate #1229 (run 48069021013): success, 313 passed, 3 subtests.
- Android Kotlin compile check #27 (run 48068394038): success; Kotlin/Java sources compile, APK packaging intentionally not run.
- Date/time picker sends the device-local offset; event and scheduled-delivery timestamps are shown in the device timezone while backend stores UTC.
- Persistent events enter the daily world ledger when their world day arrives, with no automatic claim that a real meeting occurred. Scheduled deliveries are cancelled if the recipient becomes unavailable or the event time has passed.
- APK and physical-device/Telegram delivery checks remain outstanding.
