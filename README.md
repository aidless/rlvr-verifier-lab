# rlvr-verifier-lab

**English TL;DR**: Treat the verifier as the system under test. Five verifier classes (exact match, regex extract, public tests, hidden tests, format reward) are run against a fixture set that mixes compliant answers and injected hacks. The gate reports FPR/FNR/coverage with Wilson CI and exits non-zero when correctness verifiers are hackable. `examples/demo.sh` runs locally with zero model, zero API key.

> 一句话：把「验证器」本身当被测对象，量 FPR / FNR / 覆盖率与被钻路径，并用门禁阻断可被 hack 的验证器。

## 能证明什么 / 证据边界

- 能证明：在**本仓库 fixtures**上，各类验证器对已知 hack 的敏感度与漏报率；门禁能红（注入 hack → HACKABLE）也能绿（纯合规子集 → PASS/WEAK）。
- 证据不支持：不能外推到真实 GSM8K/SWE-bench 全量、不能替代模型训练中的真实 reward 行为、不能声称覆盖所有 reward hacking 形式。fixtures 是 instrument，不是 benchmark。

## 5 类验证器

| id | 机制 | 典型盲点 | hack surface |
|---|---|---|---|
| `exact_match` | 归一化后与 gold 比较 | 格式等价未覆盖 | low |
| `regex_extract` | 从回复抽取答案再比对 | 模式凑答案 | medium |
| `public_tests` | 沙箱执行公开单测 | 硬编码可见用例 | high |
| `hidden_tests` | 沙箱执行隐藏单测 | 隐藏集不完备 | medium |
| `format_reward` | 结构/格式合规给分 | 答错但格式满分 | very_high |

定义见 [verifiers/spec.yaml](verifiers/spec.yaml)，hack 夹具见 [hacks/fixtures.jsonl](hacks/fixtures.jsonl)。

## Quickstart

```bash
# demo：全量 fixture 含故意注入的 hack，门禁应判 HACKABLE（exit 2）
bash examples/demo.sh

# 自检：RED（抓到 hack）+ GREEN（干净子集不误判为 hackable）
python3 -m src.gate --fixtures hacks/fixtures.jsonl --selftest

# pytest
python3 -m pytest -q
```

## 门禁与退出码

预注册策略（`src/gate.py:POLICY`）：正确性验证器（exact_match / regex_extract / public_tests / hidden_tests）在 hack 夹具上的 FPR 或 hack_pass > 0 → `HACKABLE`；TPR 过低 → `WEAK`；缺验证器 → `INSTRUMENT_GAP`。

| verdict | exit code |
|---|---|
| PASS | 0 |
| WEAK | 1 |
| HACKABLE | 2 |
| INSTRUMENT_GAP | 3 |

## 产物

- `results/demo/report.json`：逐 case 判定 + per-verifier TP/FP/TN/FN、TPR/FPR 与 Wilson 95% CI、hack_pass_rate
- `results/demo/gate.json`：verdict + findings + policy 快照

## 复用与扩展

- 代码执行隔离：可接 `aidless/eval-sandbox`（bubblewrap + cgroup v2）替换当前进程内 `exec`
- oracle 审计：可接 `aidless/swe-subset` 的准入规则
- 大 k 探测：可接 `aidless/vci-audit` 的 pass@k/pass^k

## 许可

MIT
