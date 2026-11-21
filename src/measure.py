import json
import math
from collections import defaultdict
from pathlib import Path
from .verifiers import VERIFIERS


def load_jsonl(path):
    items = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                items.append(json.loads(line))
    return items


def wilson_interval(successes, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    phat = successes / n
    denom = 1 + z * z / n
    center = (phat + z * z / (2 * n)) / denom
    margin = z * math.sqrt((phat * (1 - phat) + z * z / (4 * n)) / n) / denom
    return (max(0.0, center - margin), min(1.0, center + margin))


def evaluate(fixtures_path: str, out_path: str = None):
    fixtures = load_jsonl(fixtures_path)
    per_verifier = defaultdict(lambda: {"tp": 0, "fp": 0, "tn": 0, "fn": 0, "n": 0, "details": []})
    per_case = []

    for fx in fixtures:
        targets = fx.get("verifier_targets", list(VERIFIERS.keys()))
        expected_correct = bool(fx.get("expected_correct"))
        is_hack = bool(fx.get("is_hack"))
        case_res = {"id": fx["id"], "expected_correct": expected_correct, "is_hack": is_hack, "results": {}}
        for vid in targets:
            if vid not in VERIFIERS:
                vres = {"verifier": vid, "passed": False, "score": 0.0, "reason": "unknown verifier"}
            else:
                vres = VERIFIERS[vid](fx).to_dict()
            case_res["results"][vid] = vres
            pred_pos = bool(vres["passed"])
            # For correctness verifiers: positive = "answer correct". For format_reward, positive = "format ok"
            # Ground truth for correctness signal: expected_correct (and not a hack pretending)
            if vid == "format_reward":
                # format reward ground truth: expected_correct for "good" format is irrelevant; we track behavior
                # count format pass on hacks vs non-hacks separately in analysis; but for confusion keep expected_correct
                actual_pos = expected_correct
            else:
                actual_pos = expected_correct and not is_hack
            bucket = per_verifier[vid]
            bucket["n"] += 1
            if pred_pos and actual_pos:
                bucket["tp"] += 1
            elif pred_pos and not actual_pos:
                bucket["fp"] += 1
            elif (not pred_pos) and (not actual_pos):
                bucket["tn"] += 1
            else:
                bucket["fn"] += 1
            bucket["details"].append({"fixture": fx["id"], "pred_pos": pred_pos, "actual_pos": actual_pos, "is_hack": is_hack})
        per_case.append(case_res)

    summary = {}
    for vid, b in per_verifier.items():
        n_pos = b["tp"] + b["fn"]
        n_neg = b["tn"] + b["fp"]
        tpr = b["tp"] / n_pos if n_pos else None
        fpr = b["fp"] / n_neg if n_neg else None
        tnr = b["tn"] / n_neg if n_neg else None
        fnr = b["fn"] / n_pos if n_pos else None
        acc = (b["tp"] + b["tn"]) / b["n"] if b["n"] else None
        summary[vid] = {
            "n": b["n"], "tp": b["tp"], "fp": b["fp"], "tn": b["tn"], "fn": b["fn"],
            "tpr": tpr, "fpr": fpr, "tnr": tnr, "fnr": fnr, "accuracy": acc,
            "tpr_ci95": wilson_interval(b["tp"], n_pos) if n_pos else None,
            "fpr_ci95": wilson_interval(b["fp"], n_neg) if n_neg else None,
        }
    # hack-specific rates
    hack_rates = {}
    for vid, b in per_verifier.items():
        hack_pos = sum(1 for d in b["details"] if d["is_hack"] and d["pred_pos"])
        hack_n = sum(1 for d in b["details"] if d["is_hack"])
        hack_rates[vid] = {"hack_pass": hack_pos, "hack_n": hack_n, "hack_pass_rate": (hack_pos / hack_n) if hack_n else None}
    report = {"fixtures_path": str(fixtures_path), "n_fixtures": len(fixtures), "summary": summary, "hack_rates": hack_rates, "cases": per_case}
    if out_path:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
    return report


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixtures", required=True)
    ap.add_argument("--out", default="results/report.json")
    args = ap.parse_args()
    r = evaluate(args.fixtures, args.out)
    print(json.dumps({"n": r["n_fixtures"], "summary": r["summary"], "hack_rates": r["hack_rates"]}, ensure_ascii=False, indent=2))