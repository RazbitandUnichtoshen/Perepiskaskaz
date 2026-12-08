"""Console smoke test for the frozen Windows runtime bundle.

This is built separately from the GUI executable so CI can capture import
tracebacks instead of silently losing them in a --windowed process.
"""
from __future__ import annotations

import os
import sys
import traceback
from pathlib import Path

app_dir = Path(sys.executable).resolve().parent
data_dir = app_dir / "SkazData"
data_dir.mkdir(parents=True, exist_ok=True)
report = data_dir / "bundle-self-test.txt"

os.environ.update({
    "SKAZ_DATA_DIR": str(data_dir),
    "SKAZ_LORE_DIR": str(app_dir / "_internal" / "lore"),
    "SKAZ_OPENROUTER_ENABLED": "0",
})

try:
    import storage
    import bot
    import owner_panel
    import ai_orchestrator
    import core_engine

    modules = {
        "storage": storage,
        "bot": bot,
        "owner_panel": owner_panel,
        "ai_orchestrator": ai_orchestrator,
        "core_engine": core_engine,
    }
    details = []
    for name, module in modules.items():
        module_path = getattr(module, "__file__", None)
        if not module_path:
            raise RuntimeError(f"{name} imported without __file__")
        details.append(f"{name}: {module_path}")
    if not callable(getattr(bot, "main", None)):
        raise RuntimeError("bot.main is missing or not callable")
    if not getattr(bot, "CREATIVE_DOCS", None):
        raise RuntimeError("Creative workshop files are missing from the frozen bundle")
    details.append(f"creative workshop documents: {len(bot.CREATIVE_DOCS)}")
    report.write_text("OK\n" + "\n".join(details), encoding="utf-8")
    print(report.read_text(encoding="utf-8"))
except BaseException:
    failure = "FAILED\n" + traceback.format_exc()
    report.write_text(failure, encoding="utf-8")
    print(failure, file=sys.stderr)
    raise
