# Передача работы: Сказ

Сначала прочитай PROJECT_MEMORY.md, TODO.md, CHANGELOG_WORK.md и bot/SKAZ_VOICE.md.

## Главное
Не начинай с повторного опроса владельца. Он разрешил прямую работу в main. Сначала сверяй документы, текущий код, последние коммиты и CI.

## Текущее состояние — 2026-12-08
- Последний подтверждённый зелёный runtime HEAD до расширения директорских проверок: `18b7261074e3880004a5ba77e97ccc5d7b5960cc`. Validate #1117 (`48059308114`) — success: 291 passed, 3 subtests (9.09s). После него добавлены 30 директорских кейсов и обновлён `skaz_eval.py`; первые CI #1129–#1134 выявили ошибки набора/отчёта. Исправления внесены; Validate #1135 (`48063200661`) — success: 296 passed, 3 subtests. Последующая документационная проверка #1136 также success. Android Kotlin/Java compile check #48056740321 — success; APK packaging не выполнялся.
- После кода синхронизированы README, TODO, PROJECT_MEMORY, AI_WORK_PLAN, CHANGELOG и этот handoff; последние doc-only commits проходят Validate отдельно.
- Eval: 43 кейса (13 офлайн-ответов + 30 директорских решений) и 70 синтетических цепочек по 5 ходов (350 ходов); `skaz_eval.py` передаёт контекст предыдущих реплик. Проверяет детерминированное офлайн-ядро, не внешнюю модель и не долговременную память по реальным чатам.
- Архивы: gzip plaintext snapshots в приватном GitHub, `conversations/v2/`, отдельный файл на чат с SHA-256 именем; debounce 15 секунд, не чаще раза в час, отметка последней загрузки хранится в SQLite между перезапусками. Прямые Telegram ID не попадают в JSONL или имя файла; SHA-256 от числового ID остаётся псевдонимным идентификатором, не анонимизацией и не шифрованием.
- Реальная выгрузка начнётся только после обновления/установки нового runtime и при наличии `SKAZ_GITHUB_TOKEN`; текущий живой бот не перезапускался. APK не собирался.

## Репозиторий
- GitHub: https://github.com/RazbitandUnichtoshen/Perepiskaskaz
- Ветка: main
- Основные файлы: bot.py, storage.py, diagnostics.py, bot/SKAZ_VOICE.md.

## Самые важные решения
1. ЛС и группы — один человек по Telegram ID.
2. В группе использовать безопасные сведения из общей памяти, не раскрывая содержание ЛС.
3. Память автоматическая согласно решению владельца; не возвращать участникам выключатель памяти.
4. Служебные команды доступны только владельцу. Для остальных Сказ — живой собеседник без команд и меню.
5. Русская речь, характер и непрерывная жизнь Сказа описаны в bot/SKAZ_VOICE.md.
6. При сбоях ИИ Сказ не должен молчать; диагностика не должна содержать тексты переписки или секреты.

## Рабочий порядок
- Проверить HEAD main, последние коммиты и Actions.
- Прочитать исходники и тесты перед редактированием.
- Внести минимальное полноценное исправление.
- Запустить доступные тесты и дождаться Actions.
- Обновить журнал и список задач с реальными SHA и результатами.
- Владелец предпочитает короткие отчёты и не хочет повторных рутинных проверок без причины.

## Архивы и диагностика — актуальное решение 2026-12-08
- Владелец выбрал упрощённый вариант: gzip-сжатые, но не зашифрованные архивы в приватном GitHub-репозитории.
- storage.get_chat_archive_records() собирает хронологию сообщений участников и ответов Сказа, ограничивая записи текущим периодом памяти; прямые Telegram ID не экспортируются, имя файла — SHA-256 digest.
- bot.py отправляет отдельный snapshot на каждый чат, с debounce 15 секунд и минимальным интервалом 1 час; отметка последней загрузки хранится в SQLite и переживает перезапуск. Нужен SKAZ_GITHUB_TOKEN; SKAZ_ARCHIVE_ENABLED=0 отключает выгрузку.
- Важно: gzip — только сжатие. GitHub Contents API создаёт коммит на обновление, поэтому старые снимки остаются в Git history. Нужно ограничить collaborators и отдельно решить retention/compaction.
- Диагностика diagnostics/android/latest.jsonl.gz остаётся отдельным обезличенным потоком без текста сообщений, промптов, Telegram ID и секретов.
- Старый `conversations/private_270083159.jsonl.gz` не переписывается: новая синхронизация использует версионированный каталог `conversations/v2/` и SHA-256 имена файлов.

## Актуальное состояние на 2026-12-04
- Добавлена прямая Android-проверка Qwen3 и исправлена петля цитирования резервных ответов; текущие коммиты и CI проверять по `main`.
- Для реального испытания нужен новый ручной APK; текущий установленный APK не содержит новой кнопки.

## Текущая проверка — 2026-12-04
- HEAD \`main\`: \`23b06396b9f9b4679f99641b9d3c92967c694ec0\`.
- Validate #789 (\`47356654001\`) — success; 222 Python-теста прошли.
- Добавлена кнопка прямой проверки Qwen3 на Android и безопасная телеметрия успешных локальных вызовов. Реальный native inference ещё не запускался.
- Новый APK не собирался; текущая установленная версия приложения не содержит кнопку диагностики. Telegram-служба не обновлялась автоматически.
- Резервный режим больше не цитирует собственные ответы; известные локации склоняются естественно, очевидные смешанные письменности отклоняются.

## Последняя проверка на момент создания
- HEAD main: 2055bce26ca48e75f039554ec376fa0fd39e8247.
- Workflow #524, run ID 47315604576: job checks завершился success; компиляция runtime Python-файлов и тесты SQLite прошли.
- Это снимок на момент записи. Для более позднего HEAD проверять Actions заново.


## Продолжение работы — 2026-12-04
- HEAD до следующего пакета: `a8765416be3157c413106c40d16dd9fee914a0b8`; Validate #790 — success.
- Усилена прямая проба Qwen3: шесть ходов в одной Conversation, отложенная проверка памяти после отвлекающего хода, доля кириллицы не менее 55% в каждом ответе, отдельное отклонение CJK-символов.
- Проверка по-прежнему не сохраняет ответы и промпты.
- APK не собирался. Kotlin/LiteRT compile и реальный inference на POCO X6 Pro ещё не подтверждены; успешный Python CI не доказывает их.


## Проверка Android без сборки APK
- Добавлен `.github/workflows/android-compile-check.yml`: проверяет компиляцию Kotlin и Java задачами `compileDebugKotlin` и `compileDebugJavaWithJavac`; не выполняет `assemble`, не создаёт и не публикует APK.
- Первый запуск workflow ожидается после коммита.


## Продолжение работы — 2026-12-08
- Личный стих «Тот, кто строил другие миры» перенесён в `RazbitandUnichtoshen/ChatGPT-Archive/poems/`; в этом репозитории удалён.
- Личный архив ChatGPT отделён от памяти Telegram-Сказа; в проектной памяти оставлены только технически нужные решения.
- Исправлено усечение локального системного запроса Qwen3: теперь сохраняются блоки персоны и голоса. Validate #797 (`48016456048`) — success.
- Реализация: `56b3dfcf49ec3558de19aaeb430e91b09e66fd32`; тесты: `3869ad5093bd194cf4d8182bde6e8ef18e167d07`.
- Последующий план: физическая проба Qwen3 на POCO X6 Pro; затем живая проверка Telegram (память ЛС/группы, /quiet-/wake, естественность ответов и редкие инициативы); отдельная проверка технической диагностики и архивирования по UTC-checkpoint.
- Не собирать APK, не обновлять живой Telegram-хост и не отправлять сообщения без отдельного распоряжения владельца.


### Дополнение 2026-12-08 — цели NPC
- Исправлено раскрытие долгих целей после назначенных встреч: учитываются все исходы `met`, не учитываются `missed`; тестируется несколько контактов в один день.
- Validate #806 (`48018562385`) — success, 226 passed. Код: `fa4b0bb6d4dfbb2c7a01a2ed9ad076c9265bebb9`, `5ac32c982eae769ce448ae19a570ef854d61743a`; тесты: `2a18f423d8ffce7d4071ab5048cfaee2b6f64e9c`, `e75a9efe1601edbcfd92605d8efeb7c71def4146`.
- Архив ChatGPT и личный стих хранятся отдельно в `RazbitandUnichtoshen/ChatGPT-Archive`; в репозитории бота они удалены.


### Дополнение 2026-12-08 — локальный системный запрос Qwen3
- Компактирование системного запроса переведено с обрезки первых символов на выбор тематических разделов реальных `SKAZ_PERSONA.md` и `SKAZ_VOICE.md`; поздние правила памяти, канона, чистоты русского, советов и проверки ответа сохраняются.
- Validate #817 (`48020099891`) — success, 228 passed. Код `2ef1623`, `4f24bed`, `25d8a70`; тесты `8af1831`, `b7687da`, `b6f6fda`.
- Физический inference на Android/POCO X6 Pro ещё не запускался. APK не собирался, Telegram-хост не перезапускался.


## Актуальное состояние на 2026-12-08
- HEAD после документационной синхронизации: `fd9d91c3fd4a2ca70e03d0d4f7886ba5ddbf5887`; CI run `48020865579` был queued на момент обновления.
- `bot/PRODUCT_SPEC.md` согласован с фактическим поведением автопамяти и инициатив: память включена автоматически согласно решению владельца; личные `/quiet`/`/wake` и групповые `/enable`/`/disable` управляют только инициативными сообщениями.
- Validate `48020462973` для предыдущего коммита `f8d7564` завершился success.
- Открытая ручная проверка: поведение в Telegram после обновления владельцем; автоматические тесты не заменяют её.


## Дополнение на 2026-12-08 — приватность
- Аудит выявил неверное обещание старой команды `/privacy`: `storage.save_message` сохраняет текст без автоматической очистки секретов. Сообщение исправлено; теперь оно предупреждает не отправлять пароли/ключи/коды и сообщает о передаче необходимых фрагментов OpenRouter.
- `/privacy` разрешён всем участникам в личке и группе; прочие служебные команды остаются owner-only. Регрессионный тест добавлен.
- Коммиты: код `1e8c45e`, тест `68777e4`, спецификация `c8a7c1f`. CI ожидался на момент записи; ручная Telegram-проверка остаётся владельцу.


## Финальная отметка на 2026-12-08
- `/privacy` доступен любому участнику в личке и группе. Текст честно сообщает об автоматическом сохранении сообщений, передаче необходимых фрагментов OpenRouter и предупреждает не отправлять секреты.
- README.md и bot/PRODUCT_SPEC.md синхронизированы с кодом; старые утверждения о выключенной по умолчанию памяти и автоматическом исключении секретов исправлены.
- Validate `48021306007` — success, 230 passed; Validate `48021409388` — success (README/docs).
- Последние коммиты и HEAD следует сверить по `main`. Ручная проверка `/privacy` в живой Telegram-личке и группе остаётся открытой.


## Продолжение работы — 2026-12-08, после отмены `/privacy`
- Последнее состояние `main`: `ccaa4f2241ea28df1e595f4a3356e454acb55d04`.
- По решению владельца удалены `privacy_cmd` и тесты, требовавшие эту команду; повторные согласия и уведомления не добавлять. Конфиденциальность между участниками и защита секретов остаются.
- Основная среда владельца — Android-приложение «Пульт Сказа» с ИИ внутри приложения, отдельной локальной моделью и собственным ядром; репозиторий Telegram-интеграции не описывает всё приложение.
- Validate #847 (`48022244591`) выявил устаревший privacy-тест: 229 passed, 1 failed. Промежуточный Validate #848 (`48023477821`) также был красным из-за порядка двух последовательных изменений (код удалён раньше устаревшего теста). После удаления теста Validate #849 (`48023485138`) и #850–#854 (`48023492375`, `48023497349`, `48023502125`, `48023509256`, `48023516843`) завершились success. Последний run #854: 228 passed.
- В журналах этих проверок признаков Actions quota/billing limit не обнаружено. Никаких rerun вручную не запускали; три ежедневные автоматизации оставлены включёнными.
- APK не собирался, Android-приложение и живой Telegram-хост не обновлялись и вручную не проверялись.


### Дополнение 2026-12-08 — переключатель облака и локальной Qwen3

- В Android-пульте появился сохраняемый переключатель OpenRouter. По умолчанию включён, чтобы сохранить текущее поведение после обновления.
- При отключении `OPENROUTER_ENABLED=False`: запросы идут напрямую в локальную модель, без облачного fallback; при недоступности Qwen3 бот возвращает ясную ошибку, а фоновые memory-задачи откладываются. Локальная текстовая модель не поддерживает анализ изображений.
- Validate #860 (`48023758588`) прошёл. Android Java/Kotlin compile check ожидает завершения; APK не собирался.
- Текущая Qwen3 0.6B — базовая модель для теста, не гарантированно качественный основной интеллект. Следующий шаг — физическая проверка на POCO X6 Pro и сравнение с Qwen3 4B по памяти, скорости, температуре и качеству русской речи.


## Дополнение 2026-12-08 — гибридный диспетчер диалога

- HEAD после первого пакета: `8ae6674bbc12eacc3c5081b26e6e1a941ac8436f`.
- В `core_engine.py` есть `analyze_message()`: осторожная классификация намерения, акта речи, уверенности, тона и маршрута. Офлайн-ответ разрешён только для узких случаев, для которых ядро действительно умеет сформировать ответ.
- В `bot.py` при включённом OpenRouter приветствия/благодарности/прощания, представление, некоторые советы и поддержка сначала обрабатываются локальным ядром. Сложные вопросы и запросы к памяти/канону идут к ИИ с внутренней подсказкой по типу хода.
- Если OpenRouter выключен в Android-пульте, основной путь остаётся прямым к Qwen3: детерминированное ядро не должно маскировать результаты тестирования локальной модели.
- Validate #877 (`48025933365`) — success, 239 passed. До этого CI поймал регрессию офлайн-ответа «Интересно»; вариант исправлен и повторная проверка прошла.
- Не подтверждено: качество на живом Telegram, реальная работа Qwen3 на POCO X6 Pro, Android compile check. APK не собирался, хост не перезапускался.

Следующий шаг: после разрешённого владельцем обновления хоста проверить реальные цепочки «приветствие → тема → уточнение → ответ», советы, повторы и маршрутизацию к ИИ. Расширять офлайн-классификатор только при наличии тестов на ложные срабатывания.


## Дополнение 2026-12-08 — канонический голос

- Голос сверяется с `bot/SKAZ_PERSONA.md` и `bot/SKAZ_VOICE.md`, а не придумывается заново. Сказ — самостоятельный чёрный шестилапый кот с двумя хвостами и жёлтыми глазами, житель Кагалота мира «Сломанный сказ», связанный с собеседниками амулетом.
- Его характер: любопытный, наблюдательный, ехидный, временами ворчливый и своенравный. Странность должна быть живой и ситуационной — наблюдение, сухая ирония, необычный точный оборот или собственное мнение; не обязательная загадочность в каждой фразе.
- Усилен системный запрос OpenRouter и локальный короткий запрос Qwen3. В последнем сохранены ключевые голосовые и канонические разделы, в том числе советы/собственные решения.
- Офлайн-приветствие и самоописание получили по одной более характерной формулировке без выдумывания биографических событий.
- Validate #890 и #891 — success, по 242 теста.
- Последний кодовый коммит: `0b9b53222399090b8740f8cad904b9ff969281c1`. Последний проверенный кодовый CI: #891 (`48028835022`).
- Не подтверждено: качество реального общения в Telegram и Qwen3 на устройстве. Хост не перезапускался, APK не собирался.


## Дополнение 2026-12-08 — контекстная маршрутизация поддержки

- Короткая просьба о совете и явный сигнал эмоциональной поддержки при наличии истории теперь передаются ИИ, а не автономной общей заготовке. Так Сказ может опереться на уже сказанное и не просить человека пересказывать ситуацию.
- Без истории короткий запрос совета остаётся в офлайн-ядре, которое задаёт один конкретный вопрос при нехватке обстоятельств.
- Validate #898 (`48029562430`) — success, 245 passed. Последний кодовый коммит: `d78012a96850d98545e3cb1a5197652195c7c962`.
- Живой Telegram-хост не перезапускался, APK не собирался.


## Дополнение 2026-12-08 — контекстные речевые акты

- Расширен `analyze_message()`: условные продолжения разговора, альтернативные варианты и переходы к следующему шагу классифицируются как `follow_up`; исправления собеседника — как `correction`; просьбы разъяснить — как `clarification`.
- Эти сообщения передаются ИИ с историей и внутренним планом диалога, не выдаются за самостоятельные вопросы и не получают случайный автономный ответ.
- Validate run `48030486510` — success: 250 passed, 3 subtests passed.
- Кодовые коммиты: `7bcc543553beacbcdeea1613ba17d0b9e7b5ec9b`, `9f084af38d82cdcce66f82013796b453a07527db`.
- Реальный Telegram не проверялся; хост не перезапускался, APK не собирался.


## Дополнение 2026-12-08 — эмоциональная поддержка Сказа

- Поддержка встроена в core_engine.py и bot/SKAZ_VOICE.md. Тон: внимательный, слегка своеобразный, но в серьёзных случаях совершенно прямой.
- analyze_message() направляет контекстную поддержку в AI-директор; офлайн-ядро отвечает на ясные общие сигналы.
- crisis_support имеет приоритет над мультимодальным маршрутом: если в тексте есть признаки суицида/самоповреждения, Сказ не должен сначала уходить в обычный анализ картинки.
- При непосредственной опасности ответ предлагает позвать человека рядом, не оставаться одному, отойти от опасных предметов/веществ и связаться с экстренной службой; 112 указан для стран ЕС.
- Cloud voice и local Qwen prompt содержат правила не диагностировать, не стыдить и не романтизировать кризис.
- В анализатор памяти добавлено явное исключение психического здоровья, диагнозов, терапии, травм, кризисов и суицидальных мыслей. Не превращать такие сведения в групповой портрет или долгосрочные факты.
- GitHub Actions зелёный: 264 passed, 3 subtests passed. Следующий этап — проверить качество на синтетических и согласованных реальных диалогах после обновления приложения. APK не собирать и Telegram-хост не перезапускать без отдельной просьбы.


### Уточнение 2026-12-08 — проверяемость памяти и доступ к ней
- Снимок ревизии теперь включает весь личный портрет, безопасный общий портрет и структурированную непрерывность; архив хранит именно эти версии, а не только открытые темы.
- В доказательства памяти можно ссылаться и на сообщения собеседника (db:<id>), и на прежние ответы Сказа (reply:<id>), чтобы не забывать собственные обещания и уже данные ответы.
- В личном чате команда /memory показывает собственные активные темы, обещания, вопросы, предпочтения, учтённые поправки и число сохранённых снимков. В группе команда продолжает показывать общую память группы.
- Дополнительно ужат компактный prompt локальной Qwen3; уточнена прямая поддержка в офлайн-ядре и распознавание формулировки о принятых таблетках как кризисного сигнала.


### Продолжение работы — 2026-12-08: память о переживаниях и совместные приключения

- В `conversation_memory.py` добавлена категория `important_context`; она предназначена для фактов, которыми человек сам поделился о переживаниях, утрате, трудном периоде и о том, какая поддержка помогает. Категория используется в личной continuity и не должна попадать в group_context.
- `bot.py` обновлён: анализ памяти допускает эту категорию, личная инициатива учитывает релевантный контекст и иногда может предложить собеседнику выбор в приключении.
- `bot/SKAZ_PERSONA.md` и `bot/SKAZ_VOICE.md`: закреплены ассоциации со Сквозником/сладкой солью, поддержка собственным голосом без механического «режима психолога», правила совместных историй.
- `world.py` и `adventures.py`: добавлены личные неканонические места западных дорог — Почтовый дом Трёх Узлов и Сухой Поворот.
- Книжные первоисточники не менялись. Для мира использованы мотивы и география пяти книг, новые точки явно отделены от книжного канона.
- Validate #48036491156 — success для изменений памяти и личной инициативы. Validate #48036660655 — проверить финальный статус; на момент этой записи выполнялся.
- Следующий приоритет: отдельный устойчивый журнал выборов собеседника в приключениях, если текущей evidence-linked continuity недостаточно; затем ручная проверка в Telegram после отдельного обновления хоста.
- Не обновлять живой Telegram-хост и не собирать APK без отдельного распоряжения.

## Уточнение хранения данных — 2026-12-08
- Новое архивирование переписки в GitHub выключено в коде, а не только настройкой окружения.
- sync_chat_archive и schedule_chat_archive_sync возвращают False и не читают сообщения/профили; SKAZ_GITHUB_TOKEN не меняет это поведение.
- Уже существующие архивы остаются нетронутыми. Отдельная загрузка обезличенной технической диагностики сохранена.

## Межмировые консультации
- Вопрос Сказа о находке связывается с конкретным Telegram-сообщением; совет фиксируется только если тот же человек отвечает reply на этот вопрос.
- SQLite API: create_skaz_artifact_consultation_prompt, get_pending_skaz_artifact_consultation, record_skaz_artifact_advice, resolve_skaz_artifact_consultation, get_due_skaz_artifact_consultations, complete_skaz_artifact_consultation_outcome.
- Всегда запрашивать консультации с точными chat_id и user_id. Не использовать групповой поиск для личного совета.
- Решение Сказа сохраняется в decision_reply; followup_day = decision_day + 3. Поздний ответ записывается один раз в outcome_reply.
- forget_person_data удаляет и эти консультации. Они не архивируются в GitHub.

## Реальные последствия советов
- classify_artifact_decision возвращает decision_type и ограниченный action_key. Неясная формулировка не должна запускать эксперимент.
- advance_interworld_artifact_actions(day_index, created_at) применяется из daily tick; результат добавляется в research_log предмета и в life ledger.
- Сначала сохраняется world-state, затем SQL checkpoint. Не менять порядок без сохранения crash-recovery теста.
- Личный текст совета остаётся в таблице консультаций, но в общий state попадают только итог действия и consultation_id.

## Последняя проверка
- HEAD: `372890f46d8c243ca6d686648e369e7b8856aee9`.
- Validate #1033 (`48045846493`) — success: 281 passed, 3 subtests passed.
- Интеграционный тест подтвердил: действие по совету применяется в living_world после трёх игровых дней, состояние находки меняется, событие попадает в дневную летопись.
- Следующая незакрытая сюжетная задача: отдельный устойчивый журнал выборов собеседника в приключениях; существующий skaz_life_choices пока покрывает только выбор приоритета долгосрочного проекта.
- Не проверено: живые диалоги Telegram, частота инициатив, Qwen3 на POCO X6 Pro, Android/Kotlin/LiteRT компиляция. Не перезапускать хост и не собирать APK без отдельного разрешения.

## Актуальное состояние — 2026-12-08
- Проверенный HEAD перед этим пакетом: 043fae6078e59485a553445b3d51d404384bcacf.
- Validate #1034, run 48046086131: success; 281 passed, 3 subtests passed.
- Последняя работа по межмировым находкам: советы превращаются в ограниченные действия, последствия сохраняются в предметах и дневной летописи; Validate #1033 — success.
- Историческая запись: на момент создания этого раздела архивирование было выключено. Позднее владелец выбрал gzip plaintext snapshots в приватный репозиторий; актуальная реализация описана выше.
- «Пульт Сказа» — текущая Android-среда. APK в этой сессии не собирался, службу Telegram не перезапускали, живые сообщения не отправляли.
- Панель владельца пока не реализована: это новый экран Android-приложения для событий, адресных сообщений и предпросмотра реплик Сказа.
- Не начинать работу с нуля: читать этот handoff, PROJECT_MEMORY, TODO, CHANGELOG, AI_WORK_PLAN и профильную спецификацию. Сначала проверять, что уже сделано и какой SHA сейчас на main.
- При долгой работе после 3–5 существенных операций сверять CI/HEAD и выдавать короткую контрольную точку. Не оставлять пользователя без ответа, пока workflow висит; если он остановился, проверить статус и сообщить последний достоверный результат.
- Не собирать APK и не перезапускать живую службу без отдельного разрешения владельца.


## Продолжение работы — архивы, декабрь 2026
- Реализован get_chat_archive_records() в storage.py: сообщения и ответы Сказа объединяются по времени, проверяется текущий период памяти, прямые Telegram ID не экспортируются; имена файлов используют SHA-256 digest.
- В bot.py возвращена синхронизация с отдельным файлом на чат, SKAZ_GITHUB_TOKEN, выключатель SKAZ_ARCHIVE_ENABLED, debounce 15 секунд и интервал не чаще раза в час.
- Владелец отказался от шифрования ради простоты. Архивы читаемы после распаковки gzip; это нужно считать чувствительным хранилищем.
- Тесты расширены на сборку архива, период памяти, отсутствие прямых ID, псевдонимный v2-путь, реальный mock upload, выключатель, debounce и сохранение throttle между рестартами. Validate #48056931308: 291 passed, 3 subtests.
- APK не собирать и Telegram-службу не перезапускать без отдельного распоряжения.


## Пакет 2026-12-08 — память здоровья и сводный реестр
- Ветка: `fix/private-health-memory-and-project-docs`; PR #2: https://github.com/RazbitandUnichtoshen/Perepiskaskaz/pull/2.
- Прямо сообщённые сведения о здоровье и психическом состоянии разрешены в личном `private_context` и `important_context`, кратко и без догадок. Групповая память и `group_context` их исключают.
- Облачный memory extractor и локальная Qwen3 используют согласованную политику; добавлены контрактные тесты.
- Актуальное решение по архиву: gzip plaintext snapshots в приватном GitHub, без шифрования. README, Android README, протокол хранителя и `docs/CONVERSATION_MEMORY_AND_ARCHIVE.md` синхронизированы.
- `FEATURE_REGISTRY.md` — единый список реализованного, частично проверенного и пока не реализованного. Перед новой разработкой сверяться с ним.
- Validate #1125 (run 48061871391) — success: 295 passed, 3 subtests passed. Живой Telegram-хост не обновлялся; APK не собирался.


## Следующий пакет — долговременная память SQLite (2026-12-08)

- В `tests/test_storage.py` добавлен `test_memory_survives_database_reopen_with_evidence_and_chat_boundaries`: запись структурированной памяти и источников, закрытие соединения, повторная `init_db()`, проверка восстановления, версий, поиска evidence IDs и изоляции личного/группового контекста.
- Коммит: `ed0a04d1c36f5685b3c5f170ee3b0bde9a9ac739`.
- `fetch_commit_workflow_runs` и combined status пока не вернули CI run/check для этого SHA. Не заявлять, что новый тест прошёл; перед дальнейшими изменениями проверить результат, если он появится. Не запускать workflow вручную и не делать повторные push ради проверки.
- Проверка моделирует восстановление через новое соединение и повторную инициализацию SQLite, но не реальный restart Android runtime. Следующий технический этап — тестировать миграции/повреждённую базу и интеграцию восстановления с Android runtime, только после подтверждения этого пакета.


## Дополнение к пакету SQLite — 2026-12-08
- tests/test_storage.py теперь также проверяет идемпотентность повторного init_db(), PRAGMA integrity_check и миграцию legacy person_profiles с сохранением старого профиля и корректной инициализацией новых полей.
- Коммит тестов: 96201b331cb25d54db78444926791565962df443.
- Для SHA не обнаружены workflow runs или status checks через GitHub API. CI-результат отсутствует, не запускать workflow вручную и не делать повторные push только ради получения результата.
- Следующий этап после подтверждения CI: покрыть остальные реально поддерживаемые legacy-схемы и изучить безопасный диагностический путь при повреждённой БД. Автоматический ремонт/удаление повреждённой базы не внедрять — можно потерять память.


## CI checkpoint — SQLite persistence, 2026-12-08
- Validate #1155 (run 48064725595) — success: 298 passed, 3 subtests passed. Проверены restart/reopen persistence, повторная инициализация, integrity_check и additive migration person_profiles.
- Добавлен следующий regression-тест старой таблицы messages: сохранение существующей записи и миграция person_analysed. Коммит a0ce1eeae39ca4654875a92ab6379687bb2eb637. Его результат ожидает штатного CI.
- Не запускать workflow вручную; использовать только естественный push-triggered run, если он появится.


## Панель владельца — исходники первого слоя, 2026-12-08
- Правильный репозиторий: RazbitandUnichtoshen/Perepiskaskaz, ветка main.
- Добавлен OwnerPanelActivity.java и вход в него с главного экрана; активность закрыта в Manifest.
- Добавлен owner_panel.py: app-private JSON IPC, список доступных личных контактов, проверка закреплённого owner ID, генерация черновика через общий ask_ai, подтверждение/отмена, журнал статусов, защита от повторной отправки.
- bot.py запускает фоновый обработчик панели; Gradle включает новый Python-модуль в APK.
- Добавлен tests/test_owner_panel.py для адресатов, owner gate, черновика и idempotent delivery.
- Validate #1168 (run 48065748784) — success: 302 passed, 3 subtests; Android Kotlin compile check #17 (run 48065693229) — success. Первый слой ещё не собран в APK и не проверен на Android. Не запускать сборку APK без отдельной просьбы владельца.
- Следующие этапы: реальные world-state events и планирование сообщений. Не утверждать, что они уже работают.



## SQLite migration and diagnostics — 2026-12-08
- Validate #1160 (48064946259): success, 298 passed, 3 subtests; legacy messages migration confirmed.
- Added read-only SQLite inspection in diagnostics.py (quick_check, integrity_check, file size, WAL/SHM presence; no create/repair/delete).
- Validate #1176 (48066148162): success, **302 passed, 3 subtests**. Added tests for missing, healthy WAL and corrupt DB cases.
- Android runtime/physical DB state remains unverified. No APK build or live Telegram test was performed.


## Android SQLite startup path — 2026-12-08
- Verified source path: BotRuntimeService passes getFilesDir()/skaz to android_entry.run_bot; Python sets SKAZ_DATA_DIR before importing bot; storage.DB uses that directory for group_chronicle.db.
- Added configure_runtime_paths() and a regression test that binds storage.DB to a simulated app-private files/skaz directory.
- bot.main() now runs a read-only SQLite health snapshot immediately after init_db(). Only operational metadata is logged; no database path or conversation content is emitted.
- Physical Android installation/restart and actual on-device database verification remain pending. No APK was built and no device service was started/stopped.


## Панель владельца — календарь и отложенная доставка, 2026-12-08
- В owner_panel_actions добавлены event_at, event_location и deliver_at с миграцией существующей SQLite-схемы.
- Добавлена owner_panel_events: отдельная календарная запись события, связанная с адресатом, временем, местом, статусом приглашения и вычисленным днём мира.
- Сюжетное приглашение содержит дату и место; после подтверждения событие сохраняется в календаре. При наступлении дня событие попадает в дневную летопись с явным уточнением, что факт встречи не подтверждён.
- Отложенные сообщения переходят в status=scheduled и доставляются фоновым циклом; отправка атомарно claim-ится, quiet/доступность проверяется повторно, отмена возможна до отправки. Просроченное приглашение не отправляется.
- Android OwnerPanelActivity получил системные date/time pickers для события и отложенной отправки; часовой пояс берётся с устройства, backend нормализует время в UTC.
- Добавлены тесты на сохранение события, доставку отложенного сообщения ровно один раз и наступление календарного события.
- CI для коммита 7e1c582d ещё выполнялся на момент записи; новый Android compile check для d553d4a0 и Validate для d553d4a0 ожидаются. APK не собирался и устройство не проверялось.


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


## SQLite connection lifecycle — 2026-12-08
- Found that Python's built-in `sqlite3.Connection` context manager commits or rolls back but does not close the connection. Since `storage.py` consistently uses `with connect() as c`, handles could remain open until garbage collection, increasing the risk of lingering file locks and resource use during repeated memory operations.
- Added a small connection subclass that preserves SQLite commit/rollback behavior and closes the handle in a `finally` block when the context exits. Direct callers of `connect()` still receive a normal connection-like object and may manage its lifetime explicitly.
- Added a regression test that forces an exception inside a transaction, verifies the handle is closed, and verifies the uncommitted DDL/data did not persist.
- This is a source-level fix with a CI regression test; Android runtime and device-specific lock behavior remain unverified.


## SQLite lifecycle and migration checkpoint — 2026-12-08
- Fixed the rollback regression test to explicitly begin a transaction before DDL; SQLite otherwise auto-commits schema creation before the later insert transaction.
- Added successful commit/close/reopen coverage and additive legacy migration fixtures for memory consent, NPC relationship/event, diary and artifact consultation columns.
- Validate #1244 (run `48070136043`) — success: **316 passed, 3 subtests passed**; Python compileall passed. No APK, device DB, or Telegram host was touched.
- Latest code commits: `29fc0baf` (connection lifecycle tests) and `a773dc78` (legacy world migration tests). Continue with replay/eval coverage and user-controlled Android restart validation; do not build APK or restart live services without explicit permission.


## Идемпотентность личного выбора Сказа — 2026-12-08
- В `storage.resolve_skaz_life_choice()` добавлен `BEGIN IMMEDIATE`: проверка pending → фиксация выбранного варианта теперь сериализована на уровне SQLite. Два параллельных callback не смогут оба прочитать pending и применить разные последствия.
- Добавлен regression-тест: первый выбор фиксируется, повторный противоположный выбор отклоняется, после чтения из базы сохраняются исходный ключ, последствие, проект и timestamp.
- Существующие daily adventures, NPC encounters/events и shop purchase уже используют уникальные ключи/транзакции для защиты от повторов; этот пакет закрывает найденную гонку именно в переходе life choice.
- Проверка относится к SQLite-коду и автоматическому CI. Поведение на Android-устройстве и восстановление после физического отключения питания не подтверждались.

## Personal memory durability checkpoint — 2026-12-08
- Analysis now marks only IDs from the batch it actually summarized. Older pending messages cannot be silently consumed when more than 100 accumulate; new arrivals during analysis also remain pending.
- Subprocess restart test verifies private profile, group-safe profile, structured continuity and revision snapshots after a fresh interpreter opens the same SQLite directory.
- Malformed model/persisted status values no longer crash memory processing or retrieval.
- Validate #1264 (`48071998571`) — success: **320 passed, 3 subtests passed**; compileall passed. No APK or live bot restart.


## NPC consequence atomicity — 2026-12-08
- Fixed a concurrency race in accepted meeting resolution: the waiting→met/missed transition now runs under `BEGIN IMMEDIATE`, and deeds/trust/life-ledger changes occur only after the conditional state update wins.
- Serialized meeting creation and promise completion before reading pending/open state. This prevents competing callbacks from applying divergent outcomes or duplicating relationship consequences.
- Added a lifecycle regression covering first encounter, accepted meeting, promise kept, conflicting duplicate outcome, repeated daily processing, and database reinitialization. CI result must be recorded only after the normal push workflow completes.
- No Android APK, device runtime, Telegram live host, or physical SQLite file was touched.


## NPC consequence atomicity — CI result (2026-12-08)
- Validate #1279 (`48073719656`) — success. Python compile step and SQLite storage test step completed successfully.
- The new regression covers the encounter → meeting → promise-kept chain, repeated processing, conflicting duplicate outcome, persisted trust/deed counts, life-ledger entries and repeated database initialization.
- No Android APK, physical device, Telegram live host, or physical power-loss behavior was tested.


## Контрольная точка — 2026-12-08
- HEAD: 86f6975. Диспетчер согласован с уже существующим ответом core_engine на «Как дела?»: offline только при наличии подтверждённого world state; без него — передача ИИ.
- Добавлены тесты с состоянием мира и без него. Validate #1283 (run 48074498008) — success, полный pytest и compileall прошли.
- TODO.md очищен от устаревших повторяющихся пунктов и содержит 18 активных задач. Реестр функций остаётся в FEATURE_REGISTRY.md.
- Следующий технический шаг: завершить аудит пересечений bot.py/core_engine.py и объединять только реальные дубли с тестами. Физический Android и живой Telegram не трогались.
