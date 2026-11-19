# handoff-lab

低成本手术器械递送具身智能助手 —— 研究代码库。

对标 ICRA 2026《Give me scissors》（双臂 83.33%）与 J Robot Surg 2026 语音器械护士（π0.5，81%）。
本工作增量：**低成本单臂平台上的「感知—抓取—递送」闭环 + 失败恢复的定量实验**——前人将其明确列为待办、仅做了定性描述。

## 为什么值得看

- 前人方案依赖双臂（Franka ×2，40 万+）与 4090 工作站；本项目探索 ¥5000 以内单臂台架能否完成同一任务，并给出可复现的定量口径。
- 手眼标定用纯 numpy 实现 DLT 单应，合成数据自检通过；仿真试验器以论文实测失败率驱动蒙特卡洛，5 类器械 × 30 次 = 150 次试验，指标口径与论文对齐，可直接横向对比。
- 明确区分「已验证」与「待验证」，不把仿真结果包装成真机结论。

## 目录

```
configs/instruments.yaml   器械清单（物理属性 + 论文实测失败率标定）
src/calibration/handeye.py 平面手眼标定（像素 <-> 桌面 mm，DLT 单应）
src/perception/detect.py   YOLO 检测封装（ultralytics）
src/perception/grasp.py    抓取位姿估计（2.5D 平面版 + 恢复扰动）
src/arm/interface.py       机械臂抽象层（SimArm 仿真 / MyCobotArm 真机）
src/experiment/runner.py   试验执行器（识别→抓取→递送→验证→恢复）
src/experiment/analysis.py 指标统计（口径与论文对齐）
src/experiment/demo_sim.py 蒙特卡洛仿真（用论文实测失败率演练全链路）
logs/                      试验日志（JSONL，150 条仿真记录）
docs/                      复现作战手册（逐层映射 + 失败模式对照）
```

## 快速开始

环境：Python 3.10+，依赖 `numpy opencv-python pyyaml`（见 requirements.txt）。

```bash
# 1. 手眼标定自检（纯 numpy，无需相机）
python -m src.calibration.handeye

# 2. 仿真演练：按论文实测失败率跑 5 类器械 x 30 次 = 150 次试验
python -m src.experiment.demo_sim --trials 30 --seed 7

# 3. 换 seed 重跑，观察指标波动（小样本波动本身就是论文素材）
python -m src.experiment.demo_sim --trials 30 --seed 42
```

## 当前状态（诚实标注）

- [x] 试验协议与统计管线（仿真验证）
- [x] 手眼标定数学（合成数据自检）
- [ ] YOLO 检测基线（待装 ultralytics + 选数据集）
- [ ] 真机接口（待 myCobot 到货）
- [ ] 语音指令层（POC 后启用）

## 背景与引用

参考工作：
- ICRA 2026, *Give me scissors* (arXiv:2603.02553) — 双臂递械 83.33%
- J Robot Surg 2026 — 语音器械护士（π0.5，81%），将 quantitative recovery testing 列为 future work

本仓库只发布作者本人编写的代码与实验设计；参考工作的数据仅用于标定仿真失败率，来源在 `docs/复现作战手册_v0.1.md` 中逐项标注。

## 一句话

作为智能医学工程本科生，我关注的问题不是「机器人能不能递器械」，而是「它在什么条件下可靠、什么条件下会失败、失败后能不能自己恢复」——并用可复现的实验回答它。
