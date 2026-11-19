"""平面手眼标定（eye-to-hand，固定顶视相机）

核心假设：桌面是平面，相机固定俯视。
则 像素坐标 p=[u,v,1] 与 桌面坐标 q=[X,Y,1](mm) 之间只差一个 3x3 单应矩阵 H：q ∝ H p。
用 >=4 组人工拾取的对应点做 DLT 最小二乘标定。

自检：
    python -m src.calibration.handeye
"""
from __future__ import annotations

import numpy as np


def _dlt(pixel: np.ndarray, world: np.ndarray) -> np.ndarray:
    """直接线性变换求 pixel -> world 的单应矩阵。"""
    A = []
    for (u, v), (X, Y) in zip(pixel, world):
        A.append([-u, -v, -1.0, 0.0, 0.0, 0.0, X * u, X * v, X])
        A.append([0.0, 0.0, 0.0, -u, -v, -1.0, Y * u, Y * v, Y])
    _, _, Vt = np.linalg.svd(np.asarray(A, dtype=float))
    H = Vt[-1].reshape(3, 3)
    return H / H[2, 2]


def pixel_to_world(H: np.ndarray, u: float, v: float) -> tuple[float, float]:
    p = H @ np.array([u, v, 1.0])
    return float(p[0] / p[2]), float(p[1] / p[2])


def world_to_pixel(H: np.ndarray, X: float, Y: float) -> tuple[float, float]:
    q = np.linalg.inv(H) @ np.array([X, Y, 1.0])
    return float(q[0] / q[2]), float(q[1] / q[2])


def reprojection_errors(H: np.ndarray, pixel_pts, world_pts) -> np.ndarray:
    est = np.array([pixel_to_world(H, u, v) for u, v in pixel_pts])
    return np.linalg.norm(est - np.asarray(world_pts, dtype=float), axis=1)


def calibrate(pixel_pts, world_pts) -> tuple[np.ndarray, float, float]:
    """返回 (H, 平均误差mm, 最大误差mm)。误差 >5mm 说明拾点有误或相机畸变未校正。"""
    pixel = np.asarray(pixel_pts, dtype=float)
    world = np.asarray(world_pts, dtype=float)
    if len(pixel) < 4:
        raise ValueError("至少需要 4 组对应点")
    H = _dlt(pixel, world)
    errs = reprojection_errors(H, pixel, world)
    return H, float(errs.mean()), float(errs.max())


def _selftest() -> None:
    rng = np.random.default_rng(7)
    # 合成真值：尺度 2 px/mm，旋转 3°，平移 (40, 25)
    th = np.deg2rad(3.0)
    s = 2.0
    H_true = np.array([
        [s * np.cos(th), -s * np.sin(th), 40.0],
        [s * np.sin(th), s * np.cos(th), 25.0],
        [0.0, 0.0, 1.0],
    ])  # world -> pixel
    world = rng.uniform(20, 280, size=(9, 2))
    pixel = np.array([
        (lambda p: (p[0] / p[2], p[1] / p[2]))(H_true @ np.array([X, Y, 1.0]))
        for X, Y in world
    ]) + rng.normal(0, 0.5, size=(9, 2))  # 0.5px 拾点噪声

    H, mean_err, max_err = calibrate(pixel, world)
    print(f"标定点数=9  平均重投影误差={mean_err:.3f} mm  最大={max_err:.3f} mm")
    assert mean_err < 0.5, "自检失败：误差异常大"
    # 随机点往返一致性
    u, v = 320.0, 240.0
    X, Y = pixel_to_world(H, u, v)
    u2, v2 = world_to_pixel(H, X, Y)
    assert abs(u - u2) < 1e-6 and abs(v - v2) < 1e-6
    print(f"往返一致性通过：({u},{v}) -> ({X:.1f},{Y:.1f})mm -> ({u2:.1f},{v2:.1f})")
    print("handeye 自检全部通过")


if __name__ == "__main__":
    _selftest()
