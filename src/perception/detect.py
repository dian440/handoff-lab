"""YOLO 检测封装：输出统一的检测结果结构，供 grasp / runner 消费。

用法：
    python -m src.perception.detect <weights.pt> <image.jpg>
未安装 ultralytics 时会给出明确提示，不会静默失败。
"""
from __future__ import annotations

import sys


class Detector:
    def __init__(self, weights: str, conf: float = 0.25):
        try:
            from ultralytics import YOLO
        except ImportError:
            raise SystemExit(
                "未安装 ultralytics。先执行：\n"
                "  uv pip install --python .venv/Scripts/python.exe ultralytics\n"
                "（torch 建议装 CPU 版：--index-url https://download.pytorch.org/whl/cpu）"
            )
        self.model = YOLO(weights)
        self.conf = conf

    def __call__(self, image) -> list[dict]:
        """返回 [{'cls': str, 'conf': float, 'bbox': [x1,y1,x2,y2]}, ...] 按置信度降序。"""
        results = self.model.predict(image, conf=self.conf, verbose=False)
        out = []
        for r in results:
            names = r.names
            for box in r.boxes:
                out.append({
                    "cls": names[int(box.cls)],
                    "conf": float(box.conf),
                    "bbox": [float(v) for v in box.xyxy[0].tolist()],
                })
        return sorted(out, key=lambda d: -d["conf"])


def main(argv: list[str]) -> None:
    if len(argv) < 3:
        print("用法: python -m src.perception.detect <weights.pt> <image.jpg>")
        return
    det = Detector(argv[1])
    for d in det(argv[2]):
        print(f"{d['cls']:>15s}  conf={d['conf']:.3f}  bbox={[round(v,1) for v in d['bbox']]}")


if __name__ == "__main__":
    main(sys.argv)
