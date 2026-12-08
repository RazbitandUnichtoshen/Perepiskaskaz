"""Static pre-build audit for the Python modules embedded in the Android APK."""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GRADLE = ROOT / "android-manager" / "app" / "build.gradle"
errors = []
modules = {path.stem: path for path in ROOT.glob("*.py")}

if not GRADLE.is_file() or "include '*.py'" not in GRADLE.read_text(encoding="utf-8"):
    errors.append("Gradle must copy every root-level *.py module into Chaquopy.")

for path in sorted(ROOT.glob("*.py")):
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))
    except (OSError, SyntaxError, UnicodeError) as error:
        errors.append(f"{path.name}: cannot parse Python source: {error}")
        continue

    for node in ast.walk(tree):
        imported = []
        if isinstance(node, ast.Import):
            imported.extend(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.append(node.module.split(".", 1)[0])
        for name in imported:
            if name in modules and not modules[name].is_file():
                errors.append(f"{path.name}: local module {name!r} is missing")

if errors:
    print("Android Python bundle audit FAILED:")
    for error in errors:
        print(f" - {error}")
    sys.exit(1)

print(f"Android Python bundle audit passed: {len(modules)} root modules will be packaged.")
