"""抓取位姿估计：检测结果 -> 抓取点 + 夹爪闭合方向（2.5D 平面版）

不追求 6D 位姿：桌面平面 + 顶视相机的条件下，抓取只需要
    (x, y) 抓取点 + angle 器械长轴方向 + closure 夹爪闭合方向（长轴+90°）
这就是"平面假设"换来的工程简化——本科台架够用，且失败可分析。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class GraspPose:
    x_px: float
    y_px: float
    angle_deg: float     # 器械长轴方向（图像坐标系，度）
    closure_deg: float   # 夹爪闭合方向 = 长轴 + 90°
    source: str          # 'mask' | 'bbox'
    notes: list = field(default_factory=list)


def estimate_grasp(bbox=None, mask_points=None, cfg: dict | None = None) -> GraspPose:
    """从检测框或掩码估计抓取位姿。

    bbox: [x1, y1, x2, y2]
    mask_points: Nx2 像素点集（有掩码时用 minAreaRect，更准）
    cfg: instruments.yaml 中的单条器械配置（含 grasp_zone）
    """
    notes = []
    if mask_points is not None:
        import cv2  # 延迟导入，无掩码场景不强依赖
        (cx, cy), (w, h), ang = cv2.minAreaRect(mask_points)
        if w >= h:
            angle, length = ang, w
        else:
            angle, length = ang + 90.0, h
        source = "mask"
    elif bbox is not None:
        x1, y1, x2, y2 = bbox
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        w, h = x2 - x1, y2 - y1
        if w >= h:
            angle, length = 0.0, w
        else:
            angle, length = 90.0, h
        source = "bbox"
        notes.append("仅 bbox：细长器械斜放时角度误差可达 45°，建议上掩码或旋转框")
    else:
        raise ValueError("bbox 与 mask_points 至少给一个")

    # 沿长轴把抓取点从几何中心平移到可抓区间中点（避开刀尖/钳尖）
    zone = (cfg or {}).get("grasp_zone", [0.4, 0.6])
    mid = (zone[0] + zone[1]) / 2
    shift = (mid - 0.5) * length
    rad = math.radians(angle)
    gx = cx + shift * math.cos(rad)
    gy = cy + shift * math.sin(rad)

    return GraspPose(
        x_px=gx, y_px=gy,
        angle_deg=angle % 180.0,          # 器械无方向性时折到 [0,180)
        closure_deg=(angle + 90.0) % 180.0,
        source=source, notes=notes,
    )


def perturb(pose: GraspPose, dx_mm: float, dy_mm: float, dtheta_deg: float,
            px_per_mm: float) -> GraspPose:
    """恢复策略的位姿扰动：平移（mm 换算 px）+ 角度微调。"""
    return GraspPose(
        x_px=pose.x_px + dx_mm * px_per_mm,
        y_px=pose.y_px + dy_mm * px_per_mm,
        angle_deg=(pose.angle_deg + dtheta_deg) % 180.0,
        closure_deg=(pose.closure_deg + dtheta_deg) % 180.0,
        source=pose.source, notes=list(pose.notes),
    )
