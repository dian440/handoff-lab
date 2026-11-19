"""试验结果统计：JSONL -> 指标表（与论文口径对齐，方便横向对比）

对齐 ICRA 2026《Give me scissors》的口径：
- 分器械报告成功率（检测/抓取/递送分环节）
- 我们额外报告恢复相关指标（他们没做的部分）
"""
from __future__ import annotations

import json
from collections import defaultdict


def load_jsonl(path: str) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def summarize(records: list[dict]) -> str:
    groups = defaultdict(list)
    for r in records:
        groups[r["instrument"]].append(r)

    lines = [
        "| 器械 | 试验数 | 首次成功率 | 恢复成功率* | 三次内总成功率 | 平均尝试数 | 平均耗时(s) |",
        "|---|---|---|---|---|---|---|",
    ]
    all_first, all_recov_trials, all_recov_ok, all_final, all_att, all_time = 0, 0, 0, 0, [], []
    for instr, rs in groups.items():
        n = len(rs)
        first = sum(r["first_attempt_success"] for r in rs)
        recov_trials = [r for r in rs if not r["first_attempt_success"]]
        recov_ok = sum(r["final_success"] for r in recov_trials)
        final = sum(r["final_success"] for r in rs)
        att = [r["n_attempts"] for r in rs]
        tm = [r["time_s"] for r in rs]
        lines.append(
            f"| {instr} | {n} | {first/n:.1%} | "
            f"{(recov_ok/len(recov_trials)) if recov_trials else float('nan'):.1%} ({recov_ok}/{len(recov_trials)}) | "
            f"{final/n:.1%} | {sum(att)/n:.2f} | {sum(tm)/n:.1f} |"
        )
        all_first += first; all_recov_trials += len(recov_trials); all_recov_ok += recov_ok
        all_final += final; all_att += att; all_time += tm

    n = len(records)
    lines.append(
        f"| **总体** | {n} | {all_first/n:.1%} | "
        f"{(all_recov_ok/all_recov_trials) if all_recov_trials else float('nan'):.1%} ({all_recov_ok}/{all_recov_trials}) | "
        f"{all_final/n:.1%} | {sum(all_att)/n:.2f} | {sum(all_time)/n:.1f} |"
    )

    # 失败模式分布（论文口径：检测/抓取/递送分环节）
    fail_modes = defaultdict(int)
    for r in records:
        for a in r["attempts"]:
            if a["fail"]:
                fail_modes[a["fail"]] += 1
    lines.append("")
    lines.append("*恢复成功率 = 首次失败后最终成功的比例（本研究的增量指标）")
    lines.append("")
    lines.append("失败模式分布（按尝试次数计）：" + "，".join(
        f"{k}={v}" for k, v in sorted(fail_modes.items())) if fail_modes else "无失败")
    return "\n".join(lines)
