"""Happy New Year! 节日图画脚本（纯标准库实现）。

运行后在当前工作目录生成 8x5 英寸、200 DPI（1600x1000 像素）的夜空渐变
背景 PNG 图片，并叠加星星、烟花、彩带与中央祝福文字，默认输出为
``happy_new_year.png``。

脚本仅依赖 Python 标准库，无需安装任何第三方绘图库。

用法：
    python happy_new_year.py
    python happy_new_year.py --output ./out/new_year.png
"""

from __future__ import annotations

import argparse
import math
import random
import struct
import sys
import zlib
from pathlib import Path

# ---------------------------------------------------------------------------
# 绘制参数（集中定义，便于后续微调）
# ---------------------------------------------------------------------------
FIGURE_SIZE = (8, 5)  # 画布尺寸（英寸）
DPI = 200  # 输出分辨率
OUTPUT_SIZE = (
    int(FIGURE_SIZE[0] * DPI),
    int(FIGURE_SIZE[1] * DPI),
)  # 输出像素尺寸：(1600, 1000)
WIDTH, HEIGHT = OUTPUT_SIZE
RANDOM_SEED = 42  # 固定随机种子，保证结果可复现
DEFAULT_OUTPUT = "happy_new_year.png"  # 默认输出文件名（当前工作目录）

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

# 中央祝福文字参数：固定英文文本（不附加年份数字）。
TITLE_TEXT = "Happy New Year!"
TITLE_CENTER = (0.5, 0.45)  # 归一化坐标（从左到右、从下到上）
TITLE_FONT_SCALE = 12  # 点阵字体每个像素格放大后的边长（像素）
TITLE_COLOR = "#FFE066"  # 亮金色
TITLE_STROKE_COLOR = "#040712"  # 深色粗描边
TITLE_GLOW_COLOR = (1.0, 0.84, 0.35, 0.22)  # 微弱暖金色外发光

# 中央文字安全区（归一化坐标），烟花中心与光点避开该区域，彩带降低密度。
TEXT_SAFE_ZONE = (0.17, 0.83, 0.30, 0.59)  # (x_min, x_max, y_min, y_max)

# 5x7 点阵字体，仅包含标题所需的字符。
FONT_5X7 = {
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "a": ["00000", "00000", "01110", "00001", "01111", "10001", "01111"],
    "p": ["00000", "00000", "11110", "10001", "11110", "10000", "10000"],
    "y": ["00000", "00000", "10001", "10001", "01111", "00001", "01110"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "e": ["00000", "00000", "01110", "10001", "11111", "10000", "01111"],
    "w": ["00000", "00000", "10001", "10001", "10101", "10101", "01010"],
    "Y": ["10001", "01010", "00100", "00100", "00100", "00100", "00100"],
    "r": ["00000", "00000", "10110", "11001", "10000", "10000", "10000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def hex_to_rgb(color):
    """将十六进制颜色转换为 (r, g, b) 整数三元组。"""
    value = color.lstrip("#")
    return (int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16))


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


class Canvas:
    """简单的 RGB 像素缓冲区，支持填充、圆形、椭圆与线段绘制。"""

    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.stride = width * 3
        self.pixels = bytearray(width * height * 3)

    def fill_vertical_gradient(self, top_color, bottom_color):
        """逐行填充竖直颜色渐变。"""
        top = hex_to_rgb(top_color)
        bottom = hex_to_rgb(bottom_color)
        width = self.width
        stride = self.stride
        pixels = self.pixels
        for y in range(self.height):
            t = y / (self.height - 1) if self.height > 1 else 0.0
            color = bytes(
                (
                    round(top[0] * (1.0 - t) + bottom[0] * t),
                    round(top[1] * (1.0 - t) + bottom[1] * t),
                    round(top[2] * (1.0 - t) + bottom[2] * t),
                )
            )
            pixels[y * stride : (y + 1) * stride] = color * width

    def blend_pixel(self, x, y, color, alpha):
        """按透明度将颜色混合到指定像素。"""
        if not (0 <= x < self.width and 0 <= y < self.height):
            return
        if alpha <= 0.0:
            return
        if alpha > 1.0:
            alpha = 1.0
        index = y * self.stride + x * 3
        pixels = self.pixels
        inverse = 1.0 - alpha
        pixels[index] = round(pixels[index] * inverse + color[0] * alpha)
        pixels[index + 1] = round(pixels[index + 1] * inverse + color[1] * alpha)
        pixels[index + 2] = round(pixels[index + 2] * inverse + color[2] * alpha)

    def draw_circle(self, cx, cy, radius, color, alpha=1.0):
        """绘制实心圆。"""
        if radius <= 0 or alpha <= 0.0:
            return
        x_min = max(0, int(math.floor(cx - radius)))
        x_max = min(self.width - 1, int(math.ceil(cx + radius)))
        y_min = max(0, int(math.floor(cy - radius)))
        y_max = min(self.height - 1, int(math.ceil(cy + radius)))
        radius_sq = radius * radius
        for y in range(y_min, y_max + 1):
            dy = y - cy
            for x in range(x_min, x_max + 1):
                dx = x - cx
                if dx * dx + dy * dy <= radius_sq:
                    self.blend_pixel(x, y, color, alpha)

    def draw_rect(self, x, y, width, height, color, alpha=1.0):
        """绘制实心矩形（不透明时整行填充，半透明时逐像素混合）。"""
        if width <= 0 or height <= 0 or alpha <= 0.0:
            return
        x0 = max(0, int(x))
        y0 = max(0, int(y))
        x1 = min(self.width, int(math.ceil(x + width)))
        y1 = min(self.height, int(math.ceil(y + height)))
        if x1 <= x0 or y1 <= y0:
            return
        if alpha >= 1.0:
            row = bytes(color) * (x1 - x0)
            span = (x1 - x0) * 3
            for py in range(y0, y1):
                start = py * self.stride + x0 * 3
                self.pixels[start : start + span] = row
            return
        for py in range(y0, y1):
            for px in range(x0, x1):
                self.blend_pixel(px, py, color, alpha)

    def draw_ellipse(self, cx, cy, half_width, half_height, color, alpha):
        """绘制实心椭圆（用于标题背后的柔光暗区）。"""
        if half_width <= 0 or half_height <= 0 or alpha <= 0.0:
            return
        x_min = max(0, int(math.floor(cx - half_width)))
        x_max = min(self.width - 1, int(math.ceil(cx + half_width)))
        y_min = max(0, int(math.floor(cy - half_height)))
        y_max = min(self.height - 1, int(math.ceil(cy + half_height)))
        inv_w = 1.0 / half_width
        inv_h = 1.0 / half_height
        for y in range(y_min, y_max + 1):
            ny = (y - cy) * inv_h
            ny_sq = ny * ny
            if ny_sq > 1.0:
                continue
            for x in range(x_min, x_max + 1):
                nx = (x - cx) * inv_w
                if nx * nx + ny_sq <= 1.0:
                    self.blend_pixel(x, y, color, alpha)

    def draw_line(self, x0, y0, x1, y1, radius, color, alpha):
        """用一串圆形笔触绘制带圆头的线段。"""
        dx = x1 - x0
        dy = y1 - y0
        length = math.hypot(dx, dy)
        steps = max(1, int(ceil_div(length, max(0.5, radius * 0.75))))
        for step in range(steps + 1):
            t = step / steps
            self.draw_circle(x0 + dx * t, y0 + dy * t, radius, color, alpha)


def ceil_div(value, divisor):
    """向上取整的除法辅助函数。"""
    return int(math.ceil(value / divisor))


def draw_stars(canvas, rng):
    """随机绘制 150~250 个白色或淡黄色星点，尺寸与透明度分层。"""
    count = rng.randint(150, 250)
    star_rgb = [hex_to_rgb(color) for color in STAR_COLORS]
    for _ in range(count):
        x = rng.random() * canvas.width
        y = rng.random() * canvas.height
        radius = 0.8 + rng.random() * 2.8
        alpha = 0.3 + rng.random() * 0.6
        color = rng.choices(star_rgb, weights=[0.65, 0.20, 0.15], k=1)[0]
        canvas.draw_circle(x, y, radius, color, alpha)


def _safe_zone_pixel_bounds():
    """将归一化文字安全区转换为像素坐标范围 (x_min, x_max, y_min, y_max)。"""
    x_min, x_max, y_min, y_max = TEXT_SAFE_ZONE
    return (
        x_min * WIDTH,
        x_max * WIDTH,
        (1.0 - y_max) * HEIGHT,
        (1.0 - y_min) * HEIGHT,
    )


def draw_fireworks(canvas, rng):
    """绘制 3~4 组彩色烟花：放射状光点、渐变光点及低透明度光晕。"""
    # (中心 x, 中心 y, 最大半径，归一化坐标)，均位于中央文字安全区之外。
    candidates = [
        (0.20, 0.76, 0.14),
        (0.80, 0.80, 0.14),
        (0.50, 0.88, 0.10),
        (0.10, 0.42, 0.11),
        (0.90, 0.48, 0.11),
    ]
    group_count = rng.randint(3, 4)
    top_count = 2 if group_count == 3 else rng.randint(2, 3)
    side_count = group_count - top_count
    top_indices = rng.sample(range(3), top_count)
    side_indices = rng.sample(range(3, 5), side_count)
    selected = top_indices + side_indices
    rng.shuffle(selected)

    festive_rgb = [hex_to_rgb(color) for color in FESTIVE_COLORS]

    for index in selected:
        center_x, center_y, max_radius = candidates[index]
        cx = center_x * WIDTH
        cy = (1.0 - center_y) * HEIGHT
        pixel_radius = max_radius * HEIGHT
        color = rng.choice(festive_rgb)

        ray_count = rng.randint(8, 12)
        points_per_ray = rng.randint(15, 25)
        base_angle = rng.uniform(0.0, 2.0 * math.pi / ray_count)
        for ray in range(ray_count):
            angle = (
                base_angle
                + ray * (2.0 * math.pi / ray_count)
                + rng.uniform(-0.08, 0.08)
            )
            ray_radius = pixel_radius * rng.uniform(0.72, 1.0)
            cos_angle = math.cos(angle)
            sin_angle = math.sin(angle)
            for point in range(points_per_ray):
                t = 0.15 + (1.0 - 0.15) * point / (points_per_ray - 1)
                distance = ray_radius * (t ** 1.1)
                px = cx + distance * cos_angle
                py = cy + distance * sin_angle
                alpha = 0.95 * ((1.0 - t) ** 1.3) + 0.12
                size_area = 26.0 * (1.0 - 0.68 * t) + 4.0
                dot_radius = 0.5 * math.sqrt(size_area) * (DPI / 72.0) * 0.55
                # 先绘制更大半径的低透明度光晕，再叠加彩色光点。
                canvas.draw_circle(
                    px, py, dot_radius * 2.4, color, alpha * 0.20
                )
                canvas.draw_circle(px, py, dot_radius, color, alpha)

        # 烟花中心光晕。
        canvas.draw_circle(
            cx, cy, pixel_radius * 0.22, color, 0.16
        )


def draw_confetti(canvas, rng):
    """散布 80~150 条随机角度的彩色短线，并降低中央文字区域密度。"""
    count = rng.randint(80, 150)
    x_min, x_max, y_min, y_max = _safe_zone_pixel_bounds()
    festive_rgb = [hex_to_rgb(color) for color in FESTIVE_COLORS]

    drawn = 0
    while drawn < count:
        x = rng.uniform(0.02, 0.98) * WIDTH
        y = rng.uniform(0.03, 0.97) * HEIGHT
        if x_min <= x <= x_max and y_min <= y <= y_max:
            # 中央文字安全区内仅以较低概率保留少量彩带。
            if rng.random() > 0.12:
                continue
        angle = rng.uniform(0.0, math.pi)
        length = rng.uniform(0.015, 0.04) * WIDTH
        half_dx = 0.5 * length * math.cos(angle)
        half_dy = 0.5 * length * math.sin(angle)
        color = rng.choice(festive_rgb)
        alpha = rng.uniform(0.55, 0.95)
        radius = rng.uniform(0.8, 1.8)
        canvas.draw_line(
            x - half_dx, y - half_dy, x + half_dx, y + half_dy,
            radius, color, alpha,
        )
        drawn += 1


def _title_cells():
    """将标题文字转换为像素级矩形列表 (x, y, size) 及整体外接框。"""
    scale = TITLE_FONT_SCALE
    glyph_width = 5
    spacing = 1
    total_columns = len(TITLE_TEXT) * (glyph_width + spacing) - spacing
    text_width = total_columns * scale
    text_height = 7 * scale
    center_x = TITLE_CENTER[0] * WIDTH
    center_y = (1.0 - TITLE_CENTER[1]) * HEIGHT
    start_x = int(round(center_x - text_width / 2.0))
    start_y = int(round(center_y - text_height / 2.0))

    cells = []
    for char_index, character in enumerate(TITLE_TEXT):
        rows = FONT_5X7.get(character, FONT_5X7[" "])
        glyph_x = start_x + char_index * (glyph_width + spacing) * scale
        for row_index, row in enumerate(rows):
            for col_index, bit in enumerate(row):
                if bit == "1":
                    cells.append(
                        (
                            glyph_x + col_index * scale,
                            start_y + row_index * scale,
                            scale,
                        )
                    )
    return cells, (start_x, start_y, text_width, text_height)


def draw_title(canvas):
    """居中绘制固定英文祝福文字 Happy New Year!，带描边、外发光与柔光背景。"""
    center_x = TITLE_CENTER[0] * WIDTH
    center_y = (1.0 - TITLE_CENTER[1]) * HEIGHT

    # 文字背后叠加多层低透明度深色椭圆，形成边缘柔和的暗色柔光区域。
    backdrop_rgb = hex_to_rgb(TITLE_STROKE_COLOR)
    backdrop_layers = (
        (0.72, 0.28, 0.12),
        (0.64, 0.24, 0.18),
        (0.56, 0.20, 0.22),
        (0.48, 0.16, 0.24),
    )
    for width_ratio, height_ratio, alpha in backdrop_layers:
        canvas.draw_ellipse(
            center_x,
            center_y,
            width_ratio * WIDTH / 2.0,
            height_ratio * HEIGHT / 2.0,
            backdrop_rgb,
            alpha,
        )

    cells, _ = _title_cells()
    fill_rgb = hex_to_rgb(TITLE_COLOR)
    stroke_rgb = backdrop_rgb
    glow_rgb = tuple(round(channel * 255) for channel in TITLE_GLOW_COLOR[:3])
    glow_alpha = TITLE_GLOW_COLOR[3]

    # 先绘制微弱暖金色外发光。
    glow_expand = 9
    for x, y, size in cells:
        canvas.draw_rect(
            x - glow_expand,
            y - glow_expand,
            size + glow_expand * 2,
            size + glow_expand * 2,
            glow_rgb,
            glow_alpha * 0.35,
        )

    # 叠加深色粗描边。
    stroke_expand = 5
    for x, y, size in cells:
        canvas.draw_rect(
            x - stroke_expand,
            y - stroke_expand,
            size + stroke_expand * 2,
            size + stroke_expand * 2,
            stroke_rgb,
            1.0,
        )

    # 最后填充亮金色文字。
    for x, y, size in cells:
        canvas.draw_rect(x, y, size, size, fill_rgb, 1.0)


def render_scene():
    """按固定随机种子渲染完整画面，返回 RGB 缓冲区。"""
    canvas = Canvas(WIDTH, HEIGHT)
    canvas.fill_vertical_gradient(SKY_TOP_COLOR, SKY_BOTTOM_COLOR)
    rng = random.Random(RANDOM_SEED)
    draw_stars(canvas, rng)
    draw_fireworks(canvas, rng)
    draw_confetti(canvas, rng)
    draw_title(canvas)
    return canvas.pixels


def _resolve_output_path(output_path):
    """将输出路径转换为绝对路径（不要求目标已存在）。"""
    path = Path(output_path).expanduser()
    if not path.is_absolute():
        path = Path.cwd() / path
    return path.resolve()


def write_png(target, width, height, rgb_pixels):
    """将 RGB 像素缓冲区编码并写入 PNG 文件（仅使用标准库）。"""
    stride = width * 3
    raw = bytearray()
    for y in range(height):
        raw.append(0)  # PNG 每行扫描线的滤波类型：None
        start = y * stride
        raw.extend(rgb_pixels[start : start + stride])
    compressed = zlib.compress(bytes(raw), 6)

    def make_chunk(chunk_type, data):
        return (
            struct.pack(">I", len(data))
            + chunk_type
            + data
            + struct.pack(">I", zlib.crc32(chunk_type + data) & 0xFFFFFFFF)
        )

    png_data = bytearray(b"\x89PNG\r\n\x1a\n")
    png_data.extend(
        make_chunk(
            b"IHDR",
            struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0),
        )
    )
    png_data.extend(make_chunk(b"IDAT", compressed))
    png_data.extend(make_chunk(b"IEND", b""))
    target.write_bytes(bytes(png_data))


def render_and_save(output_path=DEFAULT_OUTPUT):
    """组装画布、背景与节日装饰并保存 PNG，成功返回绝对路径，失败返回 None。"""
    target = _resolve_output_path(output_path)
    try:
        rgb_pixels = render_scene()
        # 目标目录不存在时自动创建。
        target.parent.mkdir(parents=True, exist_ok=True)
        write_png(target, WIDTH, HEIGHT, rgb_pixels)
    except (OSError, ValueError) as exc:
        print(
            f"错误：输出路径不可写或无效，无法保存图片到 {target}（{exc}）。\n"
            "请检查目标目录是否存在并具有写入权限后重试。",
            file=sys.stderr,
        )
        return None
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
