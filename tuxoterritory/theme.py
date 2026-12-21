"""Pastel Antarctic Tuxo theme, fonts, and layout constants."""
from __future__ import annotations

import os
import pygame

WIDTH, HEIGHT = 1280, 760
MIN_WIDTH, MIN_HEIGHT = 1024, 640
FPS = 60
TILE_SIZE = 32
SIDEBAR_WIDTH = 340
HOTBAR_HEIGHT = 46

# Pastel Antarctic / Tuxo palette
BG_TOP = (232, 244, 255)
BG_BOTTOM = (212, 234, 252)
VIEWPORT_BG = (24, 34, 52)
FOG_UNEXPLORED = (22, 30, 48)
FOG_EXPLORED_ALPHA = 135

PANEL_BG = (248, 251, 255)
PANEL_CARD = (255, 255, 255)
PANEL_BORDER = (196, 214, 238)
PANEL_SHADOW = (176, 196, 224)

TEXT = (44, 50, 82)
TEXT_SOFT = (104, 116, 152)
TEXT_LIGHT = (240, 247, 255)
WHITE = (255, 255, 255)

ACCENT_BLUE = (76, 148, 236)
ACCENT_TEAL = (54, 178, 176)
ACCENT_MINT = (68, 194, 134)
ACCENT_GOLD = (234, 172, 52)
ACCENT_ORANGE = (236, 132, 64)
ACCENT_CORAL = (232, 82, 104)
ACCENT_PURPLE = (146, 114, 224)

GOOD = (46, 168, 112)
WARN = (226, 148, 42)
BAD = (224, 72, 96)
INFO = (64, 132, 218)

# Button color pairs (face, border/shadow)
BTN_MINT = ((102, 212, 156), (48, 156, 106))
BTN_BLUE = ((112, 182, 255), (62, 128, 212))
BTN_PURPLE = ((176, 142, 255), (124, 92, 212))
BTN_ORANGE = ((255, 172, 108), (218, 118, 56))
BTN_PINK = ((255, 138, 168), (212, 86, 122))
BTN_TEAL = ((94, 206, 210), (46, 152, 158))
BTN_GREY = ((216, 222, 236), (166, 176, 202))
BTN_YELLOW = ((255, 214, 112), (214, 162, 46))

FONT_DIR = os.path.join(os.path.dirname(__file__), "assets", "fonts")
_FONT_CACHE: dict[tuple[str, int], pygame.font.Font] = {}


def get_font(size: int, weight: str = "medium") -> pygame.font.Font:
    """Return cached Baloo 2 font (medium, bold, extrabold)."""
    key = (weight, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    fname_map = {
        "medium": "Baloo2-Medium.ttf",
        "bold": "Baloo2-Bold.ttf",
        "extrabold": "Baloo2-ExtraBold.ttf",
    }
    path = os.path.join(FONT_DIR, fname_map.get(weight, "Baloo2-Medium.ttf"))
    if os.path.isfile(path):
        font = pygame.font.Font(path, size)
    else:
        font = pygame.font.SysFont("dejavusans", size, bold=(weight != "medium"))
    _FONT_CACHE[key] = font
    return font


def draw_rounded_button(
    surface: pygame.Surface,
    rect: pygame.Rect,
    label: str,
    colors: tuple[tuple[int, int, int], tuple[int, int, int]],
    font: pygame.font.Font,
    *,
    hovered: bool = False,
    active: bool = False,
    text_color: tuple[int, int, int] = WHITE,
    radius: int = 10,
) -> None:
    face, edge = colors
    if hovered:
        face = tuple(min(255, c + 14) for c in face)
    if active:
        edge = ACCENT_GOLD
    shadow_rect = rect.move(0, 3)
    pygame.draw.rect(surface, edge, shadow_rect, border_radius=radius)
    pygame.draw.rect(surface, face, rect, border_radius=radius)
    pygame.draw.rect(surface, edge, rect, width=2, border_radius=radius)
    txt = font.render(label, True, text_color)
    surface.blit(txt, txt.get_rect(center=rect.center))
