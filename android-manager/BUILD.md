# История Android-сборок и текущая готовность

## Подготовка следующей тестовой версии

- Следующая версия: 1.4.2 (versionCode 7), включает Qwen toggle, LiteRT recovery и обновлённую обработку контекста локального чата.
- APK для 1.4.2 ещё не собран; сборку запускать после merge изменений и успешной Android Gradle validation.

## Последняя успешная сборка

- App version: 1.4.1 (versionCode 6).
- Сборка run: [#48482435092](https://github.com/RazbitandUnichtoshen/Perepiskaskaz/actions/runs/48482435092).
- Успешны: Python bundle audit, Android lint, unit tests, debug APK, signed release APK и upload artifacts.
- Release APK подписан постоянным Android signing key; версия повышена с 1.4.0 (versionCode 5), чтобы обновление поверх предыдущей установки не блокировалось одинаковым versionCode.
- APK собран с кода после PR #53 (единый local-chat bootstrap для Windows/Android).
- Сборка/подпись не доказывают работу на физическом телефоне; реальный device smoke test ещё нужен.

## Текущая рабочая ветка

- PR #53 merged в main: общий local-chat bootstrap, Telegram-free Windows/Android startup и регрессионные тесты.
- APK 1.4.1 собран в отдельном одноразовом build workflow на ветке `build/android-test-20261210`; в ней кроме версии находился только временный триггер сборки.
- Обычные APK/Gradle builds по-прежнему запускаются вручную; временный push-триггер не включён в main.

## Границы проверки

CI может подтвердить Python-код, Android bundle audit, Kotlin/Java compile, APK packaging и подпись только если соответствующий workflow был действительно запущен и завершился успешно. Он не устанавливает APK на телефон и не подтверждает живой Telegram/OpenRouter. Не смешивать эти статусы.
