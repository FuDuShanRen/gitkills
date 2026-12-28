"""Happy New Year! 节日图画脚本（最小骨架）。

运行后在当前工作目录生成 8x5 英寸、200 DPI（1600x1000 像素）的夜空渐变
背景 PNG 图片，默认输出为 ``happy_new_year.png``。

依赖：
    pip install matplotlib
    （安装 matplotlib 时会自动安装其依赖 numpy）

用法：
    python happy_new_year.py
    python happy_new_year.py --output ./out/new_year.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import matplotlib

    # 必须在导入 pyplot 之前设置无界面后端，保证在无 DISPLAY 的环境可运行。
    matplotlib.use("Agg")

    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.colors import to_rgb
except ImportError:
    print(
        "错误：缺少绘图依赖 matplotlib。\n"
        "请先安装依赖后再运行：pip install matplotlib",
        file=sys.stderr,
    )
    raise SystemExit(1)


# ---------------------------------------------------------------------------
# 绘制参数（集中定义，便于后续微调）
# ---------------------------------------------------------------------------
FIGURE_SIZE = (8, 5)  # 画布尺寸（英寸）
DPI = 200  # 输出分辨率
OUTPUT_SIZE = (
    int(FIGURE_SIZE[0] * DPI),
    int(FIGURE_SIZE[1] * DPI),
)  # 输出像素尺寸：(1600, 1000)
RANDOM_SEED = 42  # 固定随机种子，保证结果可复现
DEFAULT_OUTPUT = "happy_new_year.png"  # 默认输出文件名（当前工作目录）
GRADIENT_STEPS = 256  # 竖直渐变采样行数

# 色板：前两项为夜空渐变（顶部深蓝 -> 底部深紫），其余为后续节日元素预留的喜庆色。
PALETTE = [
    "#0b1026",  # 夜空顶部深蓝
    "#1a1038",  # 夜空底部深紫
    "#FFD700",  # 金黄
    "#FF6B35",  # 橙红
    "#FF4D8D",  # 玫红
    "#4FC3F7",  # 青蓝
    "#B388FF",  # 紫
    "#69F0AE",  # 绿
]
SKY_TOP_COLOR = PALETTE[0]
SKY_BOTTOM_COLOR = PALETTE[1]


def parse_args(argv=None):
    """解析命令行参数，支持可选的 --output，默认当前工作目录下的 happy_new_year.png。"""
    parser = argparse.ArgumentParser(
        description="绘制 Happy New Year! 节日夜空背景并保存为 PNG 图片。"
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT,
        help=f"输出 PNG 图片路径（默认：当前工作目录下的 {DEFAULT_OUTPUT}）",
    )
    return parser.parse_args(argv)


def setup_canvas():
    """创建 8x5 英寸、200 DPI、坐标范围 [0,1]x[0,1] 且隐藏坐标轴的画布。"""
    fig = plt.figure(figsize=FIGURE_SIZE, dpi=DPI, facecolor=SKY_BOTTOM_COLOR)
    # 让坐标区铺满整张画布，保证背景渐变全幅覆盖。
    ax = fig.add_axes((0.0, 0.0, 1.0, 1.0))
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.0, 1.0)
    ax.set_axis_off()
    return fig, ax


def draw_sky(ax):
    """用 imshow 绘制由深蓝 #0b1026 到深紫 #1a1038 的竖直渐变夜空背景。"""
    top = np.asarray(to_rgb(SKY_TOP_COLOR), dtype=float)
    bottom = np.asarray(to_rgb(SKY_BOTTOM_COLOR), dtype=float)

    # 行 0 为画面顶部（深蓝），最后一行为画面底部（深紫）。
    t = np.linspace(0.0, 1.0, GRADIENT_STEPS)[:, None, None]
    gradient = top[None, None, :] * (1.0 - t) + bottom[None, None, :] * t

    ax.imshow(
        gradient,
        extent=(0.0, 1.0, 0.0, 1.0),
        origin="upper",
        aspect="auto",
        interpolation="bilinear",
        zorder=0,
    )


def _resolve_output_path(output_path):
    """将输出路径转换为绝对路径（不要求目标已存在）。"""
    path = Path(output_path).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path.resolve()


def render_and_save(output_path=DEFAULT_OUTPUT):
    """组装画布与夜空背景并保存 PNG，成功返回绝对路径，失败返回 None。"""
    target = _resolve_output_path(output_path)
    fig, ax = setup_canvas()
    try:
        draw_sky(ax)
        try:
            # 目标目录不存在时自动创建。
            target.parent.mkdir(parents=True, exist_ok=True)
            fig.savefig(
                target,
                dpi=DPI,
                format="png",
                facecolor=SKY_BOTTOM_COLOR,
            )
        except (OSError, ValueError) as exc:
            print(
                f"错误：输出路径不可写或无效，无法保存图片到 {target}（{exc}）。\n"
                "请检查目标目录是否存在并具有写入权限后重试。",
                file=sys.stderr,
            )
            return None
    finally:
        plt.close(fig)
    return target


def main(argv=None):
    """入口：解析参数 -> 渲染保存 -> 打印输出文件绝对路径与图片尺寸。"""
    args = parse_args(argv)
    output = render_and_save(args.output)
    if output is None:
        return 1

    width, height = OUTPUT_SIZE
    print(f"图片已保存：{output}")
    print(
        f"图片尺寸：{width}x{height} 像素"
        f"（{FIGURE_SIZE[0]}x{FIGURE_SIZE[1]} 英寸 @ {DPI} DPI）"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
