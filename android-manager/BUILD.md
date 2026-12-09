# История Android-сборок и текущая готовность

## Последняя известная успешная сборка (историческая)

- App version: 1.4.0 (versionCode 5).
- Сборка run: [#48242673642](https://github.com/RazbitandUnichtoshen/Perepiskaskaz/actions/runs/48242673642).
- Успешны: Python bundle audit, Android lint, unit tests, debug APK, signed release APK и upload artifacts.
- Эта сборка относится к предыдущему коду и не является сборкой текущей рабочей ветки. Не считать её APK проверкой последних изменений.
- Успешная сборка/подпись не доказывает работу на физическом телефоне.

## Текущая рабочая ветка

- Ветка: fix/local-chat-runtime-and-creative-retrieval.
- В ней меняется единый обработчик локального диалога Windows/Android, SQLite-история, миграция старого Android JSON, локальный запуск без Telegram и проверки паритета.
- Текущая ветка намеренно не собиралась в APK и не запускалась на физическом Android.
- APK/Gradle workflow теперь запускается только вручную после явного разрешения владельца.
- Python Validate проверяет синтаксис, bundle wiring и тесты; это не Android compile/package check.

## Границы проверки

CI может подтвердить Python-код, Android bundle audit, Kotlin/Java compile, APK packaging и подпись только если соответствующий workflow был действительно запущен и завершился успешно. Он не устанавливает APK на телефон и не подтверждает живой Telegram/OpenRouter. Не смешивать эти статусы.
