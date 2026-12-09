"""Static pre-build audit for the Python modules embedded in the Android APK."""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GRADLE = ROOT / "android-manager" / "app" / "build.gradle"
CREATIVE = ROOT / "creative"
errors = []
modules = {path.stem: path for path in ROOT.glob("*.py")}
third_party = {"aiohttp", "dotenv", "telegram", "java"}

if not GRADLE.is_file() or "include '*.py'" not in GRADLE.read_text(encoding="utf-8"):
    errors.append("Gradle must copy every root-level *.py module into Chaquopy.")
gradle_source = GRADLE.read_text(encoding="utf-8") if GRADLE.is_file() else ""
if not CREATIVE.is_dir() or "copySkazCreative" not in gradle_source:
    errors.append("Android APK must package creative/ Markdown into app assets for the runtime.")
creative_docs = sorted(path for path in CREATIVE.rglob("*") if path.is_file() and path.suffix.casefold() == ".md") if CREATIVE.is_dir() else []
if not creative_docs:
    errors.append("The creative workshop must contain at least one Markdown document.")
if 'include "**/*.md"' not in gradle_source:
    errors.append("Android creative asset task must include nested Markdown documents.")
service_path = ROOT / "android-manager" / "app" / "src" / "main" / "java" / "com" / "skaz" / "manager" / "BotRuntimeService.java"
chat_path = service_path.with_name("ChatActivity.java")
entry_path = ROOT / "android_entry.py"
bot_path = ROOT / "bot.py"
if service_path.is_file():
    service_source = service_path.read_text(encoding="utf-8")
    if 'copyAssetTree("creative", creative)' not in service_source and 'replaceAssetTree("creative", creative)' not in service_source:
        errors.append("Android runtime must copy the packaged creative workshop into app-private storage.")
    if '"run_local_chat"' not in service_source:
        errors.append("Android service must expose the Telegram-independent local chat entrypoint.")
if chat_path.is_file():
    chat_source = chat_path.read_text(encoding="utf-8")
    if "ACTION_LOCAL_CHAT" not in chat_source or 'CredentialStore.get(this, "telegram_token")' in chat_source:
        errors.append("Opening ChatActivity must start local chat without requiring a Telegram token.")
if entry_path.is_file():
    entry_source = entry_path.read_text(encoding="utf-8")
    if 'os.environ["TELEGRAM_BOT_TOKEN"] = ""' not in entry_source or "serve_local_chat(bot, data)" not in entry_source:
        errors.append("Local Android chat entrypoint must clear Telegram credentials and serve only local chat IPC.")
if bot_path.is_file():
    bot_source = bot_path.read_text(encoding="utf-8")
    if "from creative_context import relevant_creative, refresh_creative_docs" not in bot_source:
        errors.append("Bot startup must import the creative workshop refresh function.")
    if "creative_docs = refresh_creative_docs()" not in bot_source:
        errors.append("Bot startup must refresh creative documents before reporting their count.")

trees = {}
for path in sorted(ROOT.glob("*.py")):
    try:
        source = path.read_text(encoding="utf-8")
        compile(source, str(path), "exec")
        trees[path.stem] = ast.parse(source, filename=str(path))
    except (OSError, SyntaxError, UnicodeError) as error:
        errors.append(f"{path.name}: cannot compile Python source: {error}")

# Walk the actual Android startup import graph, not merely a manually maintained list.
pending = ["android_entry", "bot"]
visited = set()
while pending:
    module = pending.pop()
    if module in visited:
        continue
    visited.add(module)
    path = modules.get(module)
    tree = trees.get(module)
    if path is None or tree is None:
        errors.append(f"Android startup imports missing local module: {module}.py")
        continue
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names.extend(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.append(node.module.split(".", 1)[0])
        for name in names:
            if name in modules:
                pending.append(name)
            elif name not in sys.stdlib_module_names and name not in third_party:
                errors.append(f"{path.name}: unresolved import {name!r} in Android runtime graph")

if errors:
    print("Android Python bundle audit FAILED:")
    for error in sorted(set(errors)):
        print(f" - {error}")
    sys.exit(1)

print(
    f"Android Python bundle audit passed: {len(modules)} root modules packaged; "
    f"{len(visited)} modules reachable from Android startup checked."
)
