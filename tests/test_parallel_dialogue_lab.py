import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "tools" / "skaz_parallel_dialogue_lab.py"


def test_parallel_runner_executes_isolated_dialogue_sessions(tmp_path):
    scenarios = [
        {
            "id": "parallel_greeting",
            "expected_ai_calls": 0,
            "turns": [
                {
                    "message": "Привет!",
                    "expected_any": ["Привет", "Здравствуй"],
                    "must_not_call_ai": True,
                }
            ],
        },
        {
            "id": "parallel_wellbeing",
            "expected_ai_calls": 0,
            "turns": [
                {
                    "message": "Как дела?",
                    "expected_any": ["жив-здоров"],
                    "must_not_call_ai": True,
                }
            ],
        },
    ]
    scenario_file = tmp_path / "scenarios.json"
    scenario_file.write_text(json.dumps(scenarios, ensure_ascii=False), encoding="utf-8")
    completed = subprocess.run(
        [
            sys.executable,
            str(RUNNER),
            "--workers",
            "2",
            "--scenarios",
            str(scenario_file),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr or completed.stdout
    report = json.loads(completed.stdout)
    assert report["workers"] == 2
    assert report["total"] == 2
    assert report["passed"] == 2
    assert report["failed"] == []
    assert report["real_telegram"] is False
    assert report["real_ai_provider"] is False
