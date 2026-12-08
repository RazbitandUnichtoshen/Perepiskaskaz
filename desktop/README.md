# Сказ — Windows runtime

Windows-пульт запускает тот же Python runtime, что и Android: bot.py, ai_orchestrator.py, storage.py, owner_panel.py, Telegram handlers, память, мир, инициативные циклы, архивы и диагностику. Это не отдельный чат с другой личностью.

## Запуск
1. Останови службу Сказа на Android. Один Telegram Bot Token нельзя одновременно обслуживать двумя polling-процессами.
2. Установи Ollama (необязательно) и загрузи модель: ollama pull qwen2.5:3b.
3. Открой Skaz.exe, введи Telegram Bot Token и при необходимости OpenRouter API Key / GitHub token.
4. Сохрани настройки, подтверди, что Android runtime остановлен, и нажми запуск.
5. Сказ продолжит отвечать людям в Telegram через тот же бот-аккаунт; Windows-пульт управляет тем же runtime.

## Секреты
Секреты защищаются Windows DPAPI и доступны текущей учётной записи Windows на этом компьютере. Они не вшиваются в EXE, не отправляются в репозиторий и не записываются в журнал. Android Keystore и GitHub Actions Secrets не позволяют автоматически извлечь ключи; токены нужно один раз ввести в Windows-пульт. Пустое поле при сохранении удаляет соответствующий секрет.

## ИИ
OpenRouter — основной облачный провайдер, если включён. Ollama — локальный fallback (например Qwen 2.5 3B). core_engine.py — автономное ядро. Если OpenRouter отключён, работает локальный путь и автономное ядро. Модель Android LiteRT-LM не переносится в Windows; на ПК используется Ollama.

## Данные
По умолчанию данные Windows находятся в %LOCALAPPDATA%\Skaz. При включённом GitHub sync существующий runtime отправляет архивы и диагностику в приватный репозиторий. Архивы сжаты gzip, но не зашифрованы — ограничь доступ к репозиторию. Локальная SQLite-база Windows отдельная от Android; двустороннее слияние SQLite между устройствами пока не реализовано.

## Сборка
Windows workflow создаёт Skaz.exe и zip-артефакт с ресурсами. Сборка выполняется в GitHub Actions на Windows runner.
