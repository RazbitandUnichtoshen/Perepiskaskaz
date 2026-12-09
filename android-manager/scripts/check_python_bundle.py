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
if not CREATIVE.is_dir() or "copySkazCreative" not in GRADLE.read_text(encoding="utf-8"):
    errors.append("Android APK must package creative/ Markdown into app assets for the runtime.")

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
