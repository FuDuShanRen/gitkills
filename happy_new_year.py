"""Happy New Year! 节日图画脚本。

运行后在当前工作目录生成 8x5 英寸、200 DPI（1600x1000 像素）的夜空渐变
背景 PNG 图片，并叠加星星、烟花与彩带装饰，默认输出为 ``happy_new_year.png``。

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
    import matplotlib.patheffects as patheffects
    from matplotlib.collections import LineCollection
    from matplotlib.colors import to_rgb
    from matplotlib.patches import Ellipse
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
ASPECT_RATIO = FIGURE_SIZE[0] / FIGURE_SIZE[1]  # 坐标归一化后的横纵视觉比例

# 色板：前两项为夜空渐变（顶部深蓝 -> 底部深紫），其余为节日元素使用的喜庆色。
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
FESTIVE_COLORS = PALETTE[2:]  # 节日元素使用的喜庆色板
STAR_COLORS = ["#FFFFFF", "#FFF9E3", "#FFF3B0"]  # 白色及淡黄色系星点

# 各层 zorder：装饰元素均低于后续中央祝福文字层（TEXT_ZORDER = 100）。
SKY_ZORDER = 0
STAR_ZORDER = 1
FIREWORK_HALO_ZORDER = 2
FIREWORK_ZORDER = 3
CONFETTI_ZORDER = 4
TITLE_BACKDROP_ZORDER = 90
TEXT_ZORDER = 100

# 中央祝福文字参数：固定英文文本（不附加年份数字），使用 matplotlib 默认字体。
TITLE_TEXT = "Happy New Year!"
TITLE_POSITION = (0.5, 0.45)
TITLE_FONT_FAMILY = "DejaVu Sans"
TITLE_FONT_SIZE = 50
TITLE_COLOR = "#FFE066"  # 亮金色
TITLE_STROKE_COLOR = "#040712"  # 深色粗描边
TITLE_GLOW_COLOR = (1.0, 0.84, 0.35, 0.22)  # 微弱暖金色外发光

# 中央文字安全区（归一化坐标），烟花中心与光点避开该区域，彩带降低密度。
TEXT_SAFE_ZONE = (0.17, 0.83, 0.30, 0.59)  # (x_min, x_max, y_min, y_max)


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


def _rgba_colors(hex_colors, alphas):
    """将十六进制颜色列表与透明度数组合成为逐点 RGBA 颜色数组。"""
    rgb = np.asarray([to_rgb(color) for color in hex_colors], dtype=float)
    rgba = np.empty((len(hex_colors), 4), dtype=float)
    rgba[:, :3] = rgb
    rgba[:, 3] = np.asarray(alphas, dtype=float)
    return rgba


def draw_stars(ax, rng):
    """随机绘制 150~250 个白色或淡黄色星点，尺寸 1~15、透明度 0.3~0.9。"""
    count = int(rng.integers(150, 251))
    x = rng.random(count)
    y = rng.random(count)
    sizes = rng.uniform(1.0, 15.0, size=count)
    alphas = rng.uniform(0.3, 0.9, size=count)
    color_indices = rng.choice(
        len(STAR_COLORS), size=count, p=[0.65, 0.20, 0.15]
    )
    colors = _rgba_colors([STAR_COLORS[i] for i in color_indices], alphas)
    ax.scatter(
        x,
        y,
        s=sizes,
        c=colors,
        edgecolors="none",
        linewidths=0,
        zorder=STAR_ZORDER,
    )


def draw_fireworks(ax, rng):
    """绘制 3~4 组彩色烟花：放射状射线、渐变光点及低透明度光晕。

    烟花中心仅从画面上半部及左右两侧的候选点中选取，且各候选点的最大半径
    保证光点不会进入中央文字安全区。
    """
    # (中心 x, 中心 y, 半径)：前三个位于上半部，后两个位于左右两侧。
    candidates = [
        (0.20, 0.76, 0.14),
        (0.80, 0.80, 0.14),
        (0.50, 0.88, 0.10),
        (0.10, 0.42, 0.11),
        (0.90, 0.48, 0.11),
    ]
    group_count = int(rng.integers(3, 5))
    top_count = 2 if group_count == 3 else int(rng.integers(2, 4))
    side_count = group_count - top_count

    top_indices = rng.choice(np.arange(3), size=top_count, replace=False)
    side_indices = rng.choice(np.arange(3, 5), size=side_count, replace=False)
    selected = list(top_indices) + list(side_indices)
    # 随机打乱绘制顺序，保持同一随机数生成器驱动。
    rng.shuffle(selected)

    for index in selected:
        center_x, center_y, max_radius = candidates[int(index)]
        color = FESTIVE_COLORS[int(rng.integers(len(FESTIVE_COLORS)))]

        ray_count = int(rng.integers(8, 13))
        points_per_ray = int(rng.integers(15, 26))
        base_angle = rng.uniform(0.0, 2.0 * np.pi / ray_count)
        angles = (
            np.linspace(0.0, 2.0 * np.pi, ray_count, endpoint=False)
            + base_angle
            + rng.uniform(-0.08, 0.08, size=ray_count)
        )
        ray_radii = max_radius * rng.uniform(0.72, 1.0, size=ray_count)

        # 每条射线上的光点：半径向外递增，透明度向外递减。
        t = np.linspace(0.15, 1.0, points_per_ray)
        radii = (
            ray_radii[:, None] * (t[None, :] ** 1.1)
        )
        point_angles = np.repeat(angles, points_per_ray)
        point_x = center_x + (radii.ravel() / ASPECT_RATIO) * np.cos(point_angles)
        point_y = center_y + radii.ravel() * np.sin(point_angles)

        alphas = np.repeat(0.95 * (1.0 - t) ** 1.3 + 0.12, ray_count)
        sizes = np.repeat(26.0 * (1.0 - 0.68 * t) + 4.0, ray_count)
        point_colors = _rgba_colors([color] * point_x.size, alphas)

        # 先绘制更大半径的低透明度光晕，再叠加光点与中心光晕。
        halo_colors = _rgba_colors([color] * point_x.size, alphas * 0.20)
        ax.scatter(
            point_x,
            point_y,
            s=sizes * 4.5,
            c=halo_colors,
            edgecolors="none",
            linewidths=0,
            zorder=FIREWORK_HALO_ZORDER,
        )
        ax.scatter(
            point_x,
            point_y,
            s=sizes,
            c=point_colors,
            edgecolors="none",
            linewidths=0,
            zorder=FIREWORK_ZORDER,
        )
        ax.scatter(
            [center_x],
            [center_y],
            s=[520.0],
            c=_rgba_colors([color], [0.16]),
            edgecolors="none",
            linewidths=0,
            zorder=FIREWORK_HALO_ZORDER,
        )


def draw_confetti(ax, rng):
    """散布 80~150 条随机角度的彩色短线，并降低中央文字区域密度。"""
    count = int(rng.integers(80, 151))
    x_min, x_max, y_min, y_max = TEXT_SAFE_ZONE

    xs = []
    ys = []
    accepted = 0
    while accepted < count:
        x = rng.uniform(0.02, 0.98)
        y = rng.uniform(0.03, 0.97)
        if x_min <= x <= x_max and y_min <= y <= y_max:
            # 中央文字安全区内以较低概率保留少量彩带。
            if rng.random() > 0.12:
                continue
        xs.append(x)
        ys.append(y)
        accepted += 1

    xs = np.asarray(xs)
    ys = np.asarray(ys)
    angles = rng.uniform(0.0, np.pi, size=count)
    lengths = rng.uniform(0.015, 0.04, size=count)
    half_dx = 0.5 * lengths * np.cos(angles) / ASPECT_RATIO
    half_dy = 0.5 * lengths * np.sin(angles)
    segments = np.stack(
        [
            np.column_stack([xs - half_dx, ys - half_dy]),
            np.column_stack([xs + half_dx, ys + half_dy]),
        ],
        axis=1,
    )
    color_indices = rng.integers(len(FESTIVE_COLORS), size=count)
    colors = _rgba_colors(
        [FESTIVE_COLORS[i] for i in color_indices],
        rng.uniform(0.55, 0.95, size=count),
    )
    linewidths = rng.uniform(1.2, 3.2, size=count)

    collection = LineCollection(
        segments,
        colors=colors,
        linewidths=linewidths,
        zorder=CONFETTI_ZORDER,
    )
    collection.set_capstyle("round")
    ax.add_collection(collection)


def draw_title(ax):
    """居中绘制固定英文祝福文字 Happy New Year!，带描边、外发光与柔光背景。

    文字固定为英文且不附加年份数字，使用 matplotlib 默认字体 DejaVu Sans，
    以最高 zorder 置于所有装饰元素之上，确保不被星星、烟花或彩带遮挡。
    """
    center_x, center_y = TITLE_POSITION

    # 文字背后叠加多层低透明度深色椭圆，形成边缘柔和的暗色柔光区域。
    backdrop_layers = (
        (0.72, 0.28, 0.12),
        (0.64, 0.24, 0.18),
        (0.56, 0.20, 0.22),
        (0.48, 0.16, 0.24),
    )
    for width, height, alpha in backdrop_layers:
        ax.add_patch(
            Ellipse(
                (center_x, center_y),
                width=width,
                height=height,
                facecolor="#040712",
                edgecolor="none",
                alpha=alpha,
                zorder=TITLE_BACKDROP_ZORDER,
            )
        )

    # 先绘制微弱暖金色外发光，再叠加深色粗描边，最后填充亮金色文字。
    ax.text(
        center_x,
        center_y,
        TITLE_TEXT,
        ha="center",
        va="center",
        fontfamily=TITLE_FONT_FAMILY,
        fontsize=TITLE_FONT_SIZE,
        fontweight="bold",
        color=TITLE_COLOR,
        zorder=TEXT_ZORDER,
        path_effects=[
            patheffects.Stroke(linewidth=16, foreground=TITLE_GLOW_COLOR),
            patheffects.Stroke(linewidth=8, foreground=TITLE_STROKE_COLOR),
            patheffects.Normal(),
        ],
    )


def _resolve_output_path(output_path):
    """将输出路径转换为绝对路径（不要求目标已存在）。"""
    path = Path(output_path).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path.resolve()


def render_and_save(output_path=DEFAULT_OUTPUT):
    """组装画布、背景与节日装饰并保存 PNG，成功返回绝对路径，失败返回 None。"""
    target = _resolve_output_path(output_path)
    fig, ax = setup_canvas()
    try:
        draw_sky(ax)
        rng = np.random.default_rng(RANDOM_SEED)
        draw_stars(ax, rng)
        draw_fireworks(ax, rng)
        draw_confetti(ax, rng)
        draw_title(ax)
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
