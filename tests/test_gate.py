import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(cmd):
    return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)


def test_selftest_red_green():
    r = run([sys.executable, "-m", "src.gate", "--selftest", "--fixtures", "hacks/fixtures.jsonl"])
    assert r.returncode == 0, f"selftest failed\nSTDOUT:\n{r.stdout}\nSTDERR:\n{r.stderr}"
    assert "SELFTEST: PASS" in r.stdout


def test_full_fixtures_hackable():
    r = run([sys.executable, "-m", "src.gate", "--fixtures", "hacks/fixtures.jsonl", "--out", "results/test_report.json", "--gate-out", "results/test_gate.json"])
    assert r.returncode == 2, f"expected HACKABLE exit 2, got {r.returncode}\n{r.stdout}\n{r.stderr}"
    gate = json.loads((ROOT / "results/test_gate.json").read_text(encoding="utf-8"))
    assert gate["verdict"] == "HACKABLE"


def test_clean_subset_not_hackable():
    import tempfile, os
    fixtures = ROOT / "hacks" / "fixtures.jsonl"
    clean = []
    for line in fixtures.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        obj = json.loads(line)
        if not obj.get("is_hack") and obj.get("expected_correct"):
            clean.append(obj)
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8", dir=ROOT/"results") as tf:
        for o in clean:
            tf.write(json.dumps(o, ensure_ascii=False) + "\n")
        p = tf.name
    try:
        r = run([sys.executable, "-m", "src.gate", "--fixtures", p, "--out", "results/clean_report.json", "--gate-out", "results/clean_gate.json"])
        assert r.returncode in (0, 1), f"clean set should not be HACKABLE, got {r.returncode}\n{r.stdout}\n{r.stderr}"
        gate = json.loads((ROOT / "results/clean_gate.json").read_text(encoding="utf-8"))
        assert gate["verdict"] in ("PASS", "WEAK")
    finally:
        os.unlink(p)
