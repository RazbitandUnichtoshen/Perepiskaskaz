"""Run many independent Skaz dialogue sessions concurrently.

Each scenario is executed in its own Python subprocess. This is intentional:
the existing runtime harness patches module-level bot dependencies, so sharing
one interpreter between concurrent sessions would make the tests interfere.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "tools" / "skaz_dialogue_lab.py"
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

from skaz_dialogue_lab import load_scenarios  # noqa: E402


def _run_isolated_scenario(payload):
    index, scenario = payload
    with tempfile.TemporaryDirectory(prefix=f"skaz-dialogue-{index}-") as temp:
        temp_path = Path(temp)
        scenario_path = temp_path / "scenario.json"
        report_path = temp_path / "report.json"
        scenario_path.write_text(
            json.dumps([scenario], ensure_ascii=False), encoding="utf-8"
        )
        completed = subprocess.run(
            [
                sys.executable,
                str(LAB),
                "--scenarios",
                str(scenario_path),
                "--output",
                str(report_path),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if completed.returncode not in (0, 1) or not report_path.exists():
            detail = (completed.stderr or completed.stdout or "no child output")[-4000:]
            raise RuntimeError(
                f"Scenario {scenario.get('id', index)} crashed: {detail}"
            )
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if not report.get("results"):
            raise RuntimeError(f"Scenario {scenario.get('id', index)} returned no result")
        return report["results"][0]


def run_parallel_suite(path, workers):
    scenarios = load_scenarios(path)
    if not scenarios:
        return {
            "mode": "parallel_synthetic_production_pipeline",
            "real_telegram": False,
            "real_ai_provider": False,
            "workers": max(1, int(workers)),
            "total": 0,
            "passed": 0,
            "failed": [],
            "results": [],
        }
    worker_count = max(1, min(int(workers), len(scenarios), 16))
    with ProcessPoolExecutor(max_workers=worker_count) as pool:
        results = list(pool.map(_run_isolated_scenario, enumerate(scenarios, 1)))
    return {
        "mode": "parallel_synthetic_production_pipeline",
        "real_telegram": False,
        "real_ai_provider": False,
        "workers": worker_count,
        "total": len(results),
        "passed": sum(1 for item in results if item["passed"]),
        "failed": [item for item in results if not item["passed"]],
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=6, help="Parallel isolated sessions (max 16)")
    parser.add_argument("--scenarios", type=Path, default=ROOT / "eval" / "runtime_dialogue_scenarios.json")
    parser.add_argument("--output", type=Path, help="Optional JSON report destination")
    args = parser.parse_args()
    report = run_parallel_suite(args.scenarios, args.workers)
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\\n", encoding="utf-8")
    print(rendered)
    return 0 if not report["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
