"""Text and SVG visualization without any third-party plotting library."""
from __future__ import annotations

import html
import math

from .validation import validate_samples
from .waveform import Waveform


def ascii_waveform(waveform: Waveform, width: int = 80, height: int = 11) -> str:
    if width < 10 or height < 3:
        raise ValueError("width >= 10 and height >= 3")
    samples = waveform.samples
    bucket = max(1, len(samples) // width)
    columns = []
    for i in range(width):
        chunk = samples[i * bucket:(i + 1) * bucket]
        columns.append(max(chunk, key=abs) if chunk else 0.0)
    peak = max(abs(c) for c in columns) or 1.0
    mid = height // 2
    rows = []
    for r in range(height):
        level = (mid - r) / mid if mid else 0
        line = []
        for c in columns:
            value = c / peak
            if r == mid:
                line.append("+" if abs(value) < 0.08 else "*")
            elif (level > 0 and 0 < value and value >= level - 1 / height) or \
                 (level < 0 and value < 0 and value <= level + 1 / height):
                line.append("*")
            else:
                line.append(" ")
        rows.append("".join(line))
    return "\n".join(rows)


def ascii_histogram(values, bins: int = 10, width: int = 50) -> str:
    data = validate_samples(values)
    if bins < 1: raise ValueError("bins >= 1")
    lo, hi = min(data), max(data)
    if lo == hi: hi = lo + 1
    counts = [0] * bins
    for v in data:
        idx = min(bins - 1, int((v - lo) / (hi - lo) * bins))
        counts[idx] += 1
    top = max(counts) or 1
    lines = []
    for i, count in enumerate(counts):
        edge = lo + i * (hi - lo) / bins
        bar = "#" * int(count / top * width)
        lines.append(f"{edge:8.2f} | {bar:<{width}} {count}")
    return "\n".join(lines)


def ascii_map(events, width: int = 72, height: int = 18) -> str:
    """Crude equirectangular event map; symbol size grows with magnitude."""
    grid = [["." for _ in range(width)] for _ in range(height)]
    for event in events:
        x = int((event.longitude + 180) / 360 * (width - 1))
        y = int((90 - event.latitude) / 180 * (height - 1))
        symbol = "o" if event.magnitude < 5 else "O" if event.magnitude < 7 else "@"
        grid[y][x] = symbol
    return "\n".join("".join(row) for row in grid)


def svg_line_chart(series, width: int = 800, height: int = 300,
                   title: str = "Series", stroke: str = "#2563eb") -> str:
    data = validate_samples(series)
    if width < 100 or height < 80: raise ValueError("chart too small")
    lo, hi = min(data), max(data)
    if lo == hi: hi = lo + 1
    pad = 40
    points = []
    for i, v in enumerate(data):
        x = pad + i / max(1, len(data) - 1) * (width - 2 * pad)
        y = height - pad - (v - lo) / (hi - lo) * (height - 2 * pad)
        points.append(f"{x:.1f},{y:.1f}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="white"/>'
            f'<text x="{pad}" y="24" font-family="sans-serif" font-size="16">{html.escape(title)}</text>'
            f'<line x1="{pad}" y1="{height-pad}" x2="{width-pad}" y2="{height-pad}" stroke="#999"/>'
            f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{height-pad}" stroke="#999"/>'
            f'<polyline fill="none" stroke="{stroke}" stroke-width="2" points="{" ".join(points)}"/>'
            f'<text x="{pad}" y="{height-10}" font-family="sans-serif" font-size="11">min {lo:.3g} max {hi:.3g}</text></svg>')


def svg_event_map(events, width: int = 900, height: int = 450, title: str = "Seismic events") -> str:
    circles = []
    for e in events:
        x = (e.longitude + 180) / 360 * width
        y = (90 - e.latitude) / 180 * height
        r = max(2.0, (e.magnitude - 2) * 2.2)
        colour = "#dc2626" if e.magnitude >= 7 else "#ea580c" if e.magnitude >= 5.5 else "#2563eb"
        circles.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="{colour}" fill-opacity="0.65">'
                       f'<title>{html.escape(e.event_id)} M{e.magnitude} {html.escape(e.region)}</title></circle>')
    grid = "".join(f'<line x1="{x}" y1="0" x2="{x}" y2="{height}" stroke="#e5e7eb"/>'
                   for x in range(0, width + 1, width // 12))
    grid += "".join(f'<line x1="0" y1="{y}" x2="{width}" y2="{y}" stroke="#e5e7eb"/>'
                    for y in range(0, height + 1, height // 6))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="#f8fafc"/>'
            f'{grid}<text x="16" y="26" font-family="sans-serif" font-size="18">{html.escape(title)}</text>'
            f'{"".join(circles)}</svg>')


def magnitude_depth_scatter_text(events) -> list[dict]:
    return [{"event_id": e.event_id, "magnitude": e.magnitude, "depth_km": e.depth_km,
             "log_energy": round(1.5 * e.magnitude + 4.8, 3)} for e in events]
