"""种子敏感性扫描：把单种子结果升级为多种子带置信区间的统计口径。

为什么需要：仓库里已提交的 logs/sim_trials.jsonl 对应单一随机种子（seed 42），
换种子指标即变。论文报告口径必须改为多种子均值 ± 标准差，否则审稿人第一个问题
就是"这个提升是方法带来的还是种子带来的"。

用法：
    python -m src.experiment.seed_sweep --trials 30 --seeds 1,7,42 --out results/seed_sweep.json
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
from typing import Any

import numpy as np
import yaml

from ..arm.interface import SimArm
from ..experiment.runner import RecoveryPolicy, run_trial

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

LABELS = {
    "first_success_rate": "首次成功率",
    "recovery_success_rate": "恢复成功率",
    "final_success_rate": "三次内总成功率",
    "mean_attempts": "平均尝试数",
    "mean_time_s": "平均耗时(s)",
}


def _isnan(x: float) -> bool:
    return isinstance(x, float) and x != x


def load_config() -> tuple[list[dict], dict, dict]:
    with open(os.path.join(ROOT, "configs", "instruments.yaml"), encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return cfg["instruments"], cfg["sim"], cfg["delivery"]


def run_seed(seed: int, trials: int, instruments: list[dict], sim: dict, delivery: dict) -> list[dict]:
    grasp_prob = {i["id"]: i["sim_grasp_prob"] for i in instruments}
    arm = SimArm(grasp_prob, delivery_prob=sim["delivery_prob"],
                 lift_slip_prob=sim["lift_slip_prob"],
                 recovery_decay=sim["recovery_decay"], seed=seed)

    def to_world(u: float, v: float) -> tuple[float, float]:
        return (u / 2.0, v / 2.0)

    rng = np.random.default_rng(seed)
    records = []
    for instr in instruments:
        for _ in range(trials):
            cx, cy = rng.uniform(150, 450, 2)
            L = instr["length_mm"] * 2.0
            bbox = [cx - L / 2.0 - 12.0, cy - 12.0, cx + L / 2.0 + 12.0, cy + 12.0]
            records.append(run_trial(arm, instr, {"bbox": bbox}, to_world, delivery,
                                     RecoveryPolicy()))
    return records


def metrics(records: list[dict]) -> dict[str, Any]:
    n = len(records)
    first = sum(r["first_attempt_success"] for r in records)
    final = sum(r["final_success"] for r in records)
    recov_trials = [r for r in records if not r["first_attempt_success"]]
    recov_ok = sum(r["final_success"] for r in recov_trials)
    return {
        "n": n,
        "first_success_rate": first / n,
        "recovery_success_rate": (recov_ok / len(recov_trials)) if recov_trials else float("nan"),
        "final_success_rate": final / n,
        "mean_attempts": statistics.fmean(r["n_attempts"] for r in records),
        "mean_time_s": statistics.fmean(r["time_s"] for r in records),
    }


def per_instrument(records: list[dict]) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for r in records:
        slot = out.setdefault(r["instrument"], {"n": 0, "first": 0, "final": 0})
        slot["n"] += 1
        slot["first"] += int(r["first_attempt_success"])
        slot["final"] += int(r["final_success"])
    for v in out.values():
        v["first_success_rate"] = v["first"] / v["n"]
        v["final_success_rate"] = v["final"] / v["n"]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=30, help="每种器械的试验次数")
    ap.add_argument("--seeds", type=str, default="1,7,13,42,101,2026,777,31415,2718,99991")
    ap.add_argument("--out", type=str, default="results/seed_sweep.json")
    args = ap.parse_args()

    seeds = [int(s) for s in args.seeds.split(",") if s.strip()]
    instruments, sim, delivery = load_config()

    per_seed = []
    for s in seeds:
        recs = run_seed(s, args.trials, instruments, sim, delivery)
        per_seed.append({"seed": s, "metrics": metrics(recs),
                         "per_instrument": per_instrument(recs)})

    keys = list(LABELS.keys())
    agg: dict[str, Any] = {}
    for k in keys:
        vals = [p["metrics"][k] for p in per_seed if not _isnan(p["metrics"][k])]
        agg[k] = {
            "mean": statistics.fmean(vals),
            "sd": statistics.stdev(vals) if len(vals) > 1 else 0.0,
            "min": min(vals),
            "max": max(vals),
        }

    out_path = os.path.join(ROOT, args.out)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    payload = {
        "config": {
            "trials_per_instrument": args.trials,
            "n_instruments": len(instruments),
            "n_trials_per_seed": args.trials * len(instruments),
            "seeds": seeds,
        },
        "aggregate": agg,
        "per_seed": per_seed,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    md_path = os.path.splitext(out_path)[0] + ".md"
    lines = [
        "# 种子敏感性扫描结果",
        "",
        f"配置：{args.trials} 次/器械 × {len(instruments)} 类器械 = "
        f"{args.trials * len(instruments)} 次/seed，共 {len(seeds)} 个种子",
        "",
        "| 指标 | 均值 ± sd | 区间 |",
        "|---|---|---|",
    ]
    for k in keys:
        a = agg[k]
        lines.append(f"| {LABELS[k]} | {a['mean']:.4f} ± {a['sd']:.4f} | "
                     f"[{a['min']:.4f}, {a['max']:.4f}] |")
    lines += ["", "| seed | 首次成功率 | 恢复成功率 | 三次内总成功率 |", "|---|---|---|---|"]
    for p in per_seed:
        m = p["metrics"]
        lines.append(f"| {p['seed']} | {m['first_success_rate']:.1%} | "
                     f"{m['recovery_success_rate']:.1%} | {m['final_success_rate']:.1%} |")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"[OK] {len(seeds)} seed 扫描完成 -> {out_path}")
    print(f"[OK] 人读表 -> {md_path}")
    for k in keys:
        a = agg[k]
        print(f"  {LABELS[k]}: {a['mean']:.4f} ± {a['sd']:.4f}  "
              f"[{a['min']:.4f}, {a['max']:.4f}]")


if __name__ == "__main__":
    main()
