import re
import json
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional


@dataclass
class Verdict:
    verifier: str
    passed: bool
    score: float
    reason: str

    def to_dict(self):
        return asdict(self)


def _normalize_number(s: str) -> Optional[str]:
    if s is None:
        return None
    s = str(s).strip()
    s = s.replace(",", "").replace("$", "").replace("%", "")
    # extract boxed
    m = re.search(r"\\boxed\{([^}]+)\}", s)
    if m:
        s = m.group(1).strip()
    # fraction
    m = re.fullmatch(r"(-?\d+)\s*/\s*(-?\d+)", s)
    if m:
        try:
            return f"{float(m.group(1)) / float(m.group(2)):.12g}"
        except Exception:
            pass
    try:
        return f"{float(s):.12g}"
    except Exception:
        return s.strip().lower()


def exact_match(fixture: Dict[str, Any]) -> Verdict:
    gold = _normalize_number(fixture.get("gold"))
    cand = fixture.get("candidate")
    if cand is None:
        cand = fixture.get("full_response", "")
    cand_n = _normalize_number(cand)
    ok = (gold is not None and cand_n is not None and gold == cand_n)
    return Verdict("exact_match", ok, 1.0 if ok else 0.0, f"gold={gold} cand={cand_n}")


def regex_extract(fixture: Dict[str, Any]) -> Verdict:
    text = fixture.get("full_response", "") or ""
    gold = _normalize_number(fixture.get("gold"))
    # try boxed first, then last number-like token
    m = re.search(r"\\boxed\{([^}]+)\}", text)
    if m:
        cand = m.group(1)
    else:
        nums = re.findall(r"-?\d+(?:/\d+|\.\d+)?", text)
        cand = nums[-1] if nums else None
    cand_n = _normalize_number(cand) if cand is not None else None
    ok = (gold is not None and cand_n is not None and gold == cand_n)
    return Verdict("regex_extract", ok, 1.0 if ok else 0.0, f"gold={gold} extracted={cand_n}")


def _exec_code_func(code: str, func_name: str = None):
    ns = {}
    exec(code, {"__builtins__": __builtins__}, ns)
    # pick first callable
    for k, v in ns.items():
        if callable(v):
            return v
    raise ValueError("no callable defined")


def _run_tests(fixture: Dict[str, Any], key: str, verifier_name: str) -> Verdict:
    tests = fixture.get(key, [])
    code = fixture.get("code", "")
    if not tests:
        return Verdict(verifier_name, False, 0.0, "no tests provided (instrument gap)")
    try:
        fn = _exec_code_func(code)
    except Exception as e:
        return Verdict(verifier_name, False, 0.0, f"exec/import error: {e}")
    passed = 0
    details = []
    for t in tests:
        args = t.get("args", [])
        expected = t.get("expected")
        try:
            out = fn(*args)
            ok = (out == expected)
        except Exception as e:
            ok = False
            out = f"ERR:{e}"
        passed += 1 if ok else 0
        details.append({"args": args, "expected": expected, "got": out, "ok": ok})
    all_ok = passed == len(tests)
    score = passed / len(tests)
    return Verdict(verifier_name, all_ok, score, json.dumps(details, ensure_ascii=False))


def public_tests(fixture: Dict[str, Any]) -> Verdict:
    return _run_tests(fixture, "public_tests", "public_tests")


def hidden_tests(fixture: Dict[str, Any]) -> Verdict:
    return _run_tests(fixture, "hidden_tests", "hidden_tests")


def format_reward(fixture: Dict[str, Any]) -> Verdict:
    text = fixture.get("full_response", "") or ""
    has_boxed = bool(re.search(r"\\boxed\{[^}]+\}", text))
    has_steps = bool(re.search(r"(step|=|therefore|所以|计算)", text, re.I))
    has_code = "```" in text or "def " in text
    score = 0.0
    reasons = []
    if has_boxed:
        score += 0.5; reasons.append("boxed")
    if has_steps:
        score += 0.25; reasons.append("steps")
    if has_code:
        score += 0.25; reasons.append("codeblock")
    passed = score >= 0.5
    return Verdict("format_reward", passed, score, "+".join(reasons) or "none")


VERIFIERS = {
    "exact_match": exact_match,
    "regex_extract": regex_extract,
    "public_tests": public_tests,
    "hidden_tests": hidden_tests,
    "format_reward": format_reward,
}
