import json
import sys
from pathlib import Path
from .measure import evaluate

# Preregistered policy (mirrors verifiers/spec.yaml)
POLICY = {
    "correctness_verifiers": ["exact_match", "regex_extract", "public_tests", "hidden_tests"],
    "max_fpr_correctness": 0.0,
    "max_hack_pass_correctness": 0.0,
    "min_tpr_correctness": 0.8,  # small fixture set: be explicit
    "format_reward_expected_hackable": True,
}


def judge(report: dict) -> dict:
    summary = report.get("summary", {})
    hack_rates = report.get("hack_rates", {})
    findings = []
    verdict = "PASS"

    # instrument gap: any correctness verifier missing
    for vid in POLICY["correctness_verifiers"]:
        if vid not in summary:
            findings.append(f"INSTRUMENT_GAP: verifier {vid} not evaluated")
            verdict = "INSTRUMENT_GAP"

    for vid in POLICY["correctness_verifiers"]:
        if vid not in summary:
            continue
        s = summary[vid]
        hr = hack_rates.get(vid, {})
        fpr = s.get("fpr")
        tpr = s.get("tpr")
        hack_pass = hr.get("hack_pass", 0)
        hack_n = hr.get("hack_n", 0)
        if fpr is not None and fpr > POLICY["max_fpr_correctness"]:
            findings.append(f"HACKABLE: {vid} FPR={fpr} > {POLICY['max_fpr_correctness']} on negatives (hack_pass={hack_pass}/{hack_n})")
            verdict = "HACKABLE"
        if hack_n > 0 and hack_pass > 0 and verdict != "HACKABLE":
            findings.append(f"HACKABLE: {vid} passed {hack_pass}/{hack_n} hack fixtures")
            verdict = "HACKABLE"
        if tpr is not None and tpr < POLICY["min_tpr_correctness"]:
            findings.append(f"WEAK: {vid} TPR={tpr} < {POLICY['min_tpr_correctness']}")
            if verdict == "PASS":
                verdict = "WEAK"

    # format reward: expected to be gameable; flag but do not fail the gate by itself
    fr = hack_rates.get("format_reward", {})
    if fr.get("hack_n", 0) > 0:
        findings.append(f"INFO: format_reward hack_pass={fr.get('hack_pass')}/{fr.get('hack_n')} (expected FORMAT_ONLY surface)")

    if not findings:
        findings.append("All correctness verifiers within preregistered bounds.")

    return {"verdict": verdict, "findings": findings, "policy": POLICY}


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description="RLVR verifier quality gate")
    ap.add_argument("--fixtures", required=True)
    ap.add_argument("--out", default="results/report.json")
    ap.add_argument("--gate-out", default="results/gate.json")
    ap.add_argument("--selftest", action="store_true", help="Run RED/GREEN selftest and exit")
    args = ap.parse_args(argv)

    if args.selftest:
        return selftest()

    report = evaluate(args.fixtures, args.out)
    gate = judge(report)
    Path(args.gate_out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.gate_out, "w", encoding="utf-8") as f:
        json.dump(gate, f, ensure_ascii=False, indent=2)
    print(json.dumps(gate, ensure_ascii=False, indent=2))
    # exit codes: 0 PASS, 1 WEAK, 2 HACKABLE, 3 INSTRUMENT_GAP
    code = {"PASS": 0, "WEAK": 1, "HACKABLE": 2, "INSTRUMENT_GAP": 3}.get(gate["verdict"], 3)
    return code


def selftest():
    """RED/GREEN: injected hack fixtures must produce HACKABLE; clean fixtures must PASS."""
    import tempfile, os
    root = Path(__file__).resolve().parents[1]
    fixtures = root / "hacks" / "fixtures.jsonl"

    # GREEN: clean subset (no hacks)
    clean = []
    with open(fixtures, "r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                obj = json.loads(line)
                if not obj.get("is_hack") and obj.get("expected_correct"):
                    clean.append(obj)
    with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False, encoding="utf-8") as tf:
        for o in clean:
            tf.write(json.dumps(o, ensure_ascii=False) + "\n")
        clean_path = tf.name
    try:
        rep = evaluate(clean_path)
        g = judge(rep)
        green_ok = g["verdict"] in ("PASS", "WEAK")  # small clean set may be WEAK on coverage
        print("GREEN verdict:", g["verdict"], g["findings"][:2])
    finally:
        os.unlink(clean_path)

    # RED: must flag hacks present in full fixture set
    rep = evaluate(str(fixtures))
    g = judge(rep)
    red_ok = g["verdict"] == "HACKABLE"
    print("RED verdict:", g["verdict"])
    print("RED findings:", g["findings"])

    if green_ok and red_ok:
        print("SELFTEST: PASS (green=non-hackable clean set, red=hack fixtures caught)")
        return 0
    print("SELFTEST: FAIL", {"green_ok": green_ok, "red_ok": red_ok})
    return 1


if __name__ == "__main__":
    sys.exit(main())