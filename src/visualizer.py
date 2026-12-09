"""Mermaid diagram generator and standalone PNG graph renderer."""

import base64
from pathlib import Path
import shutil
import struct
import subprocess
import urllib.error
import urllib.request
import zlib

from dep_graph import DependencyGraph

MERMAID_INK_BASE = "https://mermaid.ink/img/"
RENDER_TIMEOUT = 15
NODE_WIDTH = 140
NODE_HEIGHT = 36
H_GAP = 32
V_GAP = 56
PADDING = 28
CHAR_W = 6
CHAR_H = 7
MAX_LABEL_LEN = 20

COLOR_BG = (255, 255, 255)
COLOR_NODE = (240, 244, 248)
COLOR_ROOT = (214, 232, 252)
COLOR_BORDER = (52, 73, 94)
COLOR_EDGE = (100, 116, 139)
COLOR_TEXT = (15, 23, 42)

FONT_5X7: dict[str, tuple[str, ...]] = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10011", "10101", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "11110", "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


class Canvas:
    """Simple RGB pixel buffer for pure-Python PNG rendering."""

    def __init__(self, width: int, height: int) -> None:
        """Initialize canvas filled with background color."""
        self.width = width
        self.height = height
        self.pixels = bytearray(COLOR_BG * width * height)

    def set_pixel(self, x: int, y: int, color: tuple[int, int, int]) -> None:
        """Set a single RGB pixel if within bounds."""
        if 0 <= x < self.width and 0 <= y < self.height:
            idx = (y * self.width + x) * 3
            self.pixels[idx : idx + 3] = bytes(color)

    def fill_rect(
        self,
        rect: tuple[int, int, int, int],
        fill: tuple[int, int, int],
        border: tuple[int, int, int],
    ) -> None:
        """Draw a filled rectangle with a 1-pixel border."""
        x0, y0, w, h = rect
        for y in range(y0, y0 + h):
            for x in range(x0, x0 + w):
                is_edge = x in (x0, x0 + w - 1) or y in (y0, y0 + h - 1)
                self.set_pixel(x, y, border if is_edge else fill)

    def draw_line(
        self,
        p0: tuple[int, int],
        p1: tuple[int, int],
        color: tuple[int, int, int],
    ) -> None:
        """Draw a line segment between two points using Bresenham."""
        x0, y0 = p0
        x1, y1 = p1
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set_pixel(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def draw_text(self, x: int, y: int, text: str) -> None:
        """Render uppercase ASCII label at the specified coordinates."""
        cursor_x = x
        for ch in text.upper()[:MAX_LABEL_LEN]:
            glyph = FONT_5X7.get(ch, FONT_5X7[" "])
            for row_idx, row in enumerate(glyph):
                for col_idx, bit in enumerate(row):
                    if bit == "1":
                        self.set_pixel(
                            cursor_x + col_idx, y + row_idx, COLOR_TEXT
                        )
            cursor_x += CHAR_W

    def to_png_bytes(self) -> bytes:
        """Encode the RGB buffer into a valid PNG byte stream."""
        stride = self.width * 3
        raw_rows = bytearray()
        for y in range(self.height):
            raw_rows.append(0)
            start = y * stride
            raw_rows.extend(self.pixels[start : start + stride])
        ihdr = struct.pack(
            "!IIBBBBB", self.width, self.height, 8, 2, 0, 0, 0
        )
        return (
            b"\x89PNG\r\n\x1a\n"
            + make_png_chunk(b"IHDR", ihdr)
            + make_png_chunk(b"IDAT", zlib.compress(bytes(raw_rows)))
            + make_png_chunk(b"IEND", b"")
        )


def make_png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    """Pack a single PNG chunk with length and CRC32 checksum."""
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack("!I", len(data)) + chunk_type + data + struct.pack(
        "!I", crc
    )


def generate_mermaid_text(graph: DependencyGraph) -> str:
    """Convert a DependencyGraph into Mermaid flowchart TD syntax."""
    node_ids = {pkg: f"N{idx}" for idx, pkg in enumerate(graph.order)}
    lines = ["flowchart TD"]
    for pkg in graph.order:
        lines.append(f'    {node_ids[pkg]}["{pkg}"]')
    for src in graph.order:
        for dst in graph.adjacency.get(src, []):
            if dst in node_ids:
                lines.append(f"    {node_ids[src]} --> {node_ids[dst]}")
    return "\n".join(lines)


def compute_node_positions(
    graph: DependencyGraph,
) -> tuple[dict[str, tuple[int, int]], int, int]:
    """Assign layered (x, y) coordinates for nodes in BFS order."""
    levels: dict[str, int] = {graph.root: 0}
    for src in graph.order:
        for dst in graph.adjacency.get(src, []):
            if dst not in levels:
                levels[dst] = levels[src] + 1
    layers: dict[int, list[str]] = {}
    for pkg in graph.order:
        layers.setdefault(levels.get(pkg, 0), []).append(pkg)
    max_cols = max((len(items) for items in layers.values()), default=1)
    width = PADDING * 2 + max_cols * NODE_WIDTH + (max_cols - 1) * H_GAP
    height = PADDING * 2 + len(layers) * (NODE_HEIGHT + V_GAP) - V_GAP
    positions: dict[str, tuple[int, int]] = {}
    for lvl, items in sorted(layers.items()):
        row_w = len(items) * NODE_WIDTH + (len(items) - 1) * H_GAP
        start_x = (width - row_w) // 2
        y = PADDING + lvl * (NODE_HEIGHT + V_GAP)
        for idx, pkg in enumerate(items):
            positions[pkg] = (start_x + idx * (NODE_WIDTH + H_GAP), y)
    return positions, max(width, 200), max(height, 100)


def render_fallback_png(graph: DependencyGraph) -> bytes:
    """Render dependency graph diagram directly to PNG bytes."""
    positions, width, height = compute_node_positions(graph)
    canvas = Canvas(width, height)
    for src, targets in graph.adjacency.items():
        if src not in positions:
            continue
        sx, sy = positions[src]
        p0 = (sx + NODE_WIDTH // 2, sy + NODE_HEIGHT)
        for dst in targets:
            if dst not in positions:
                continue
            dx, dy = positions[dst]
            p1 = (dx + NODE_WIDTH // 2, dy)
            canvas.draw_line(p0, p1, COLOR_EDGE)
            canvas.draw_line((p1[0] - 4, p1[1] - 5), p1, COLOR_EDGE)
            canvas.draw_line((p1[0] + 4, p1[1] - 5), p1, COLOR_EDGE)
    for pkg, (x, y) in positions.items():
        fill = COLOR_ROOT if pkg == graph.root else COLOR_NODE
        canvas.fill_rect((x, y, NODE_WIDTH, NODE_HEIGHT), fill, COLOR_BORDER)
        label = pkg[:MAX_LABEL_LEN]
        text_x = x + max(4, (NODE_WIDTH - len(label) * CHAR_W) // 2)
        text_y = y + (NODE_HEIGHT - CHAR_H) // 2
        canvas.draw_text(text_x, text_y, label)
    return canvas.to_png_bytes()


def try_mermaid_ink(mermaid_text: str) -> bytes | None:
    """Attempt to render Mermaid diagram via public mermaid.ink service."""
    encoded = base64.urlsafe_b64encode(mermaid_text.encode("utf-8")).decode(
        "ascii"
    )
    url = f"{MERMAID_INK_BASE}{encoded}?type=png"
    request = urllib.request.Request(
        url, headers={"User-Agent": "apk-dep-visualizer/1.0"}
    )
    try:
        with urllib.request.urlopen(
            request, timeout=RENDER_TIMEOUT
        ) as response:
            data = response.read()
            if data.startswith(b"\x89PNG"):
                return data
    except (urllib.error.URLError, OSError):
        return None
    return None


def save_graph_png(
    mermaid_text: str, graph: DependencyGraph, output_path: str
) -> Path:
    """Save Mermaid graph visualization to a PNG file."""
    target = Path(output_path)
    mmdc = shutil.which("mmdc")
    if mmdc is not None:
        mmd_tmp = target.with_suffix(".mmd")
        mmd_tmp.write_text(mermaid_text, encoding="utf-8")
        try:
            res = subprocess.run(
                [mmdc, "-i", str(mmd_tmp), "-o", str(target)],
                check=False,
                capture_output=True,
            )
            if res.returncode == 0 and target.is_file():
                return target
        finally:
            mmd_tmp.unlink(missing_ok=True)
    png_data = try_mermaid_ink(mermaid_text)
    if png_data is None:
        png_data = render_fallback_png(graph)
    target.write_bytes(png_data)
    return target
