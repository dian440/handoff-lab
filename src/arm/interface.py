"""机械臂抽象层：真机与仿真共用同一接口，试验协议与硬件解耦。

两套实现：
- SimArm     失败可注入的仿真臂（硬件到位前，用论文实测失败率跑蒙特卡洛）
- MyCobotArm 真机封装（pymycobot，硬件到位后启用）

所有动作耗时计入虚拟时钟 clock：仿真不累加真实耗时，跑 1000 次试验也只要几秒。
"""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np


class ArmBase(ABC):
    @abstractmethod
    def home(self) -> None: ...

    @abstractmethod
    def approach(self, x_mm: float, y_mm: float, angle_deg: float, z_mm: float = 40.0) -> None: ...

    @abstractmethod
    def descend(self, z_mm: float = 5.0) -> None: ...

    @abstractmethod
    def close_gripper(self) -> bool:
        """闭合夹爪。True=夹持到物体，False=抓空。"""

    @abstractmethod
    def lift(self, z_mm: float = 60.0) -> bool:
        """抬起。True=抬起后仍夹持（未滑脱）。"""

    @abstractmethod
    def deliver(self, x_mm: float, y_mm: float, z_mm: float = 80.0) -> None: ...

    @abstractmethod
    def release(self) -> bool:
        """松开夹爪。True=器械留在交付位。"""

    @property
    @abstractmethod
    def clock(self) -> float:
        """虚拟时间（秒），用于统计每次试验耗时。"""


class SimArm(ArmBase):
    """失败可注入的仿真臂。

    grasp_prob:      {器械id: 首次抓取成功率}（可用论文实测值标定）
    delivery_prob:   交付成功率
    lift_slip_prob:  抬起后滑脱概率
    recovery_decay:  每多一次尝试，成功率乘此系数
    """

    def __init__(self, grasp_prob: dict, delivery_prob: float = 0.97,
                 lift_slip_prob: float = 0.03, recovery_decay: float = 0.95,
                 seed: int = 42):
        self.grasp_prob = dict(grasp_prob)
        self.delivery_prob = delivery_prob
        self.lift_slip_prob = lift_slip_prob
        self.recovery_decay = recovery_decay
        self._rng = np.random.default_rng(seed)
        self._clock = 0.0
        self._target: str | None = None
        self._attempt = 0
        self._holding = False

    def set_target(self, instrument_id: str) -> None:
        self._target = instrument_id
        self._attempt = 0

    def _elapse(self, s: float) -> None:
        self._clock += s

    @property
    def clock(self) -> float:
        return self._clock

    def home(self) -> None:
        self._elapse(1.5)
        self._holding = False

    def approach(self, x_mm: float, y_mm: float, angle_deg: float, z_mm: float = 40.0) -> None:
        self._attempt += 1
        self._elapse(0.8)

    def descend(self, z_mm: float = 5.0) -> None:
        self._elapse(0.5)

    def close_gripper(self) -> bool:
        p = self.grasp_prob.get(self._target, 0.8) * (self.recovery_decay ** max(self._attempt - 1, 0))
        self._holding = bool(self._rng.random() < p)
        self._elapse(0.4)
        return self._holding

    def lift(self, z_mm: float = 60.0) -> bool:
        self._elapse(0.6)
        if self._holding and self._rng.random() < self.lift_slip_prob:
            self._holding = False
        return self._holding

    def deliver(self, x_mm: float, y_mm: float, z_mm: float = 80.0) -> None:
        self._elapse(1.2)

    def release(self) -> bool:
        ok = self._holding and bool(self._rng.random() < self.delivery_prob)
        self._holding = False
        self._elapse(0.4)
        return ok


class MyCobotArm(ArmBase):
    """真机封装（myCobot 280 级，pymycobot）。硬件到位后填实。"""

    def __init__(self, port: str = "COM3", baud: int = 115200):
        try:
            from pymycobot import MyCobot280
        except ImportError:
            raise SystemExit("未安装 pymycobot：uv pip install --python .venv/Scripts/python.exe pymycobot")
        self.mc = MyCobot280(port, baud)
        self._clock = 0.0
        raise NotImplementedError("真机接口待硬件到位后实现：坐标系对齐 + 夹爪行程标定 + 限位")
