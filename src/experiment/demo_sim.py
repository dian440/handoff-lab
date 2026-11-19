"""蒙特卡洛仿真：用论文实测失败率验证试验协议与统计管线。

硬件到位前的端到端演练——协议、日志、统计全链路先跑通，
等真机到货只需把 SimArm 换成 MyCobotArm，协议一行不改。

用法：
    python -m src.experiment.demo_sim --trials 30 --seed 7
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import yaml

from ..arm.interface import SimArm
from ..experiment.runner import RecoveryPolicy, run_trial
from ..experiment.analysis import summarize

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=30, help="每种器械的试验次数（论文为 15）")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    with open(os.path.join(ROOT, "configs", "instruments.yaml"), encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    instruments = cfg["instruments"]
    sim = cfg["sim"]
    delivery = cfg["delivery"]

    grasp_prob = {i["id"]: i["sim_grasp_prob"] for i in instruments}
    arm = SimArm(grasp_prob, delivery_prob=sim["delivery_prob"],
                 lift_slip_prob=sim["lift_slip_prob"],
                 recovery_decay=sim["recovery_decay"], seed=args.seed)

    # 台架坐标：桌面 300x300mm，标定尺度 2 px/mm
    def to_world(u: float, v: float) -> tuple[float, float]:
        return (u / 2.0, v / 2.0)

    rng = np.random.default_rng(args.seed)
    records = []
    for instr in instruments:
        for _ in range(args.trials):
            # 模拟检测输出：器械随机摆放在视场内，bbox 按器械长度生成
            cx, cy = rng.uniform(150, 450, 2)
            L = instr["length_mm"] * 2.0   # px
            w = 24.0
            bbox = [cx - L / 2, cy - w / 2, cx + L / 2, cy + w / 2]
            records.append(run_trial(arm, instr, {"bbox": bbox}, to_world, delivery,
                                     RecoveryPolicy()))

    out = os.path.join(ROOT, "logs", "sim_trials.jsonl")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"完成 {len(records)} 次仿真试验 -> {out}\n")
    print(summarize(records))


if __name__ == "__main__":
    main()
