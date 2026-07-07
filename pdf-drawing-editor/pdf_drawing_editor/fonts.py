from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz


@dataclass(frozen=True)
class FontOption:
    name: str
    pdf_name: str
    paths: tuple[Path, ...]


WINDOWS_FONTS = Path("C:/Windows/Fonts")

FONT_OPTIONS: tuple[FontOption, ...] = (
    FontOption("宋体", "PDE_SimSun", (WINDOWS_FONTS / "simsun.ttc",)),
    FontOption("仿宋", "PDE_FangSong", (WINDOWS_FONTS / "simfang.ttf",)),
    FontOption("黑体", "PDE_SimHei", (WINDOWS_FONTS / "simhei.ttf",)),
    FontOption("微软雅黑", "PDE_MSYH", (WINDOWS_FONTS / "msyh.ttc",)),
    FontOption("Arial", "PDE_Arial", (WINDOWS_FONTS / "arial.ttf",)),
    FontOption("Times New Roman", "PDE_Times", (WINDOWS_FONTS / "times.ttf",)),
)

DEFAULT_FONT_NAME = "宋体"


def _font_exists(font: FontOption) -> bool:
    return any(path.exists() for path in font.paths)


def available_font_names() -> list[str]:
    return [font.name for font in FONT_OPTIONS if _font_exists(font)]


def default_font_name() -> str:
    available = available_font_names()
    if DEFAULT_FONT_NAME in available:
        return DEFAULT_FONT_NAME
    if available:
        return available[0]
    return DEFAULT_FONT_NAME


def resolve_font_file(font_name: str) -> Path:
    font = resolve_font_option(font_name)
    for path in font.paths:
        if path.exists():
            return path
    candidates = ", ".join(str(path) for path in font.paths)
    raise FileNotFoundError(f"字体文件不存在: {font.name} ({candidates})")


def resolve_font_option(font_name: str) -> FontOption:
    for font in FONT_OPTIONS:
        if font.name == font_name:
            return font
    raise ValueError(f"不支持的字体: {font_name}")


def validate_text_supported_by_font(font_name: str, text: str) -> None:
    font_file = resolve_font_file(font_name)
    font = fitz.Font(fontfile=str(font_file))
    missing = []
    for char in text:
        if char.isspace():
            continue
        if not font.has_glyph(ord(char)):
            missing.append(char)
    if missing:
        unique_missing = "".join(dict.fromkeys(missing))
        raise ValueError(f"字体 {font_name} 不支持以下字符: {unique_missing}")
