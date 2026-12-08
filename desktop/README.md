# Сказ для Windows

Первая настольная сборка 0.1.0. Отдельный интерфейс поверх существующего проекта; Telegram-хост не меняется.

## Возможности
- Русскоязычный диалог.
- Детерминированное офлайн-ядро core_engine.py для распознаваемых намерений.
- Необязательный OpenRouter для сложных вопросов; ключ вводится в приложении и хранится только в памяти процесса.
- Персона и голос загружаются из bot/SKAZ_PERSONA.md и bot/SKAZ_VOICE.md.
- Поиск по Markdown-книгам lore; найденные фрагменты передаются облачной модели.
- Просмотр таблиц и последних Telegram-сообщений общей SQLite-базы (только чтение).
- Локальная история настольного диалога.

## Данные
По умолчанию база и настройки лежат в %LOCALAPPDATA%\Skaz. Чтобы использовать ту же базу, что и Telegram-хост, установи SKAZ_DATA_DIR до запуска в каталог с group_chronicle.db. Не запускай два процесса на одной базе во время миграций.

## Сборка вручную (Windows PowerShell)
Из корня репозитория:
- py -3.11 -m venv .venv
- .\.venv\Scripts\Activate.ps1
- python -m pip install -r requirements.txt pyinstaller
- pyinstaller --noconfirm --clean --onefile --windowed --name Skaz desktop/skaz_desktop.py --add-data "bot;bot" --add-data "lore;lore"

Результат: dist\Skaz.exe. Tkinter входит в стандартный CPython для Windows. Исполняемый файл не содержит Telegram Bot Token, OpenRouter key или базу данных.
