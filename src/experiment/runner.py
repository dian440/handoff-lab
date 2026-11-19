"""试验执行器：把"识别→抓取→递送→验证→恢复"编成可重复的试验协议。

这是整个研究的核心资产——协议先行，硬件后补。
同一套 run_trial 既喂 SimArm（蒙特卡洛仿真），也喂 MyCobotArm（真实台架）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from ..perception.grasp import estimate_grasp, perturb


@dataclass
class RecoveryPolicy:
    """失败恢复策略：一串依次尝试的位姿扰动 (dx_mm, dy_mm, dtheta_deg)。

    首项必须为 (0,0,0)——首次尝试不做扰动。
    策略设计的依据：抓空多因 1-3mm 级定位偏差与角度估计误差，
    因此扰动量级取 mm 级平移 + 5° 级旋转，而非大范围重搜。
    """
    perturbations: list = field(default_factory=lambda: [
        (0.0, 0.0, 0.0),
        (-3.0, 0.0, -5.0),
        (3.0, 0.0, 5.0),
        (0.0, -3.0, 10.0),
    ])

    @property
    def max_attempts(self) -> int:
        return len(self.perturbations)


def run_trial(arm, instr: dict, detection: dict, to_world: Callable,
              delivery: dict, policy: RecoveryPolicy | None = None) -> dict:
    """执行一次完整递送试验。

    arm:       ArmBase 实例（仿真或真机）
    instr:     instruments.yaml 单条器械配置
    detection: {'bbox': [...]} 或 {'mask_points': Nx2}
    to_world:  (u_px, v_px) -> (x_mm, y_mm) 像素到桌面坐标映射（来自手眼标定）
    delivery:  {'x_mm','y_mm','z_mm'} 交付位
    """
    policy = policy or RecoveryPolicy()
    t0 = arm.clock
    arm.set_target(instr["id"])

    pose = estimate_grasp(
        bbox=detection.get("bbox"),
        mask_points=detection.get("mask_points"),
        cfg=instr,
    )
    # 像素 -> 桌面 mm 的局部尺度（平面假设下为常数）
    _, _ = to_world(0.0, 0.0)
    x1_mm, _ = to_world(1.0, 0.0)
    px_per_mm = 1.0 / max(abs(x1_mm), 1e-9)

    attempts = []
    delivered = False
    for i, (dx, dy, dth) in enumerate(policy.perturbations, start=1):
        p = perturb(pose, dx, dy, dth, px_per_mm)
        gx_mm, gy_mm = to_world(p.x_px, p.y_px)
        rec = {"attempt": i, "perturb": [dx, dy, dth], "fail": None}

        arm.approach(gx_mm, gy_mm, p.angle_deg)
        arm.descend()
        if not arm.close_gripper():
            rec["fail"] = "grasp_empty"      # 抓空：夹爪闭合但无阻力反馈/视觉复核无器械
            attempts.append(rec)
            continue
        if not arm.lift():
            rec["fail"] = "slip_after_lift"  # 抬起滑脱
            attempts.append(rec)
            continue
        arm.deliver(delivery["x_mm"], delivery["y_mm"], delivery["z_mm"])
        delivered = arm.release()
        if not delivered:
            rec["fail"] = "delivery"         # 交付失败
        attempts.append(rec)
        if delivered:
            break

    return {
        "instrument": instr["id"],
        "n_attempts": len(attempts),
        "attempts": attempts,
        "first_attempt_success": attempts[0]["fail"] is None,
        "recovered": attempts[0]["fail"] is not None and delivered,
        "final_success": delivered,
        "time_s": round(arm.clock - t0, 2),
    }
