"""Tabletop design system and color themes for Ludo Royale — Strategy Board Game.

Created and owned by Akshay Budarapu (https://github.com/Akshay-Budarapu).
"""

from __future__ import annotations

import platform
from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    """Color tokens for a tabletop board-game visual theme."""

    name: str = "Royal Indigo"
    bg: str = "#0E121D"
    bg_secondary: str = "#161C2E"
    surface: str = "#1E263D"
    surface_hover: str = "#283350"
    border: str = "#324063"
    board_cell: str = "#182034"
    accent: str = "#E29B58"
    accent_hover: str = "#EEAD6F"
    accent_secondary: str = "#8B78D6"
    accent_secondary_hover: str = "#A08EE5"
    text: str = "#F1F5F9"
    text_secondary: str = "#94A3B8"
    text_muted: str = "#64748B"
    success: str = "#4ADE80"
    warning: str = "#FBBF24"
    error: str = "#F87171"
    button_text: str = "#0E121D"
    red_token: str = "#E05A5A"
    green_token: str = "#46B881"
    yellow_token: str = "#E2A04A"
    blue_token: str = "#6B82E8"


THEMES: dict[str, ThemePalette] = {
    "Royal Indigo": ThemePalette(
        name="Royal Indigo",
        bg="#0E121D",
        bg_secondary="#161C2E",
        surface="#1E263D",
        surface_hover="#283350",
        border="#324063",
        board_cell="#182034",
        accent="#E29B58",
        accent_hover="#EEAD6F",
        accent_secondary="#8B78D6",
        accent_secondary_hover="#A08EE5",
        text="#F1F5F9",
        text_secondary="#94A3B8",
        text_muted="#64748B",
        success="#4ADE80",
        warning="#FBBF24",
        error="#F87171",
        button_text="#0E121D",
        red_token="#E05A5A",
        green_token="#46B881",
        yellow_token="#E2A04A",
        blue_token="#6B82E8",
    ),
    "Warm Parchment": ThemePalette(
        name="Warm Parchment",
        bg="#F5F0E6",
        bg_secondary="#EAE2D3",
        surface="#FDFBF7",
        surface_hover="#E2D9C5",
        border="#C8BCA6",
        board_cell="#EFE8D8",
        accent="#B85D19",
        accent_hover="#CC6B22",
        accent_secondary="#4B5563",
        accent_secondary_hover="#374151",
        text="#1F2937",
        text_secondary="#4B5563",
        text_muted="#6B7280",
        success="#15803D",
        warning="#B45309",
        error="#B91C1C",
        button_text="#FFFFFF",
        red_token="#C83E3E",
        green_token="#25855A",
        yellow_token="#C27D28",
        blue_token="#3B59C8",
    ),
    "High Contrast Obsidian": ThemePalette(
        name="High Contrast Obsidian",
        bg="#000000",
        bg_secondary="#0D0D0D",
        surface="#171717",
        surface_hover="#262626",
        border="#FFFFFF",
        board_cell="#121212",
        accent="#FFD700",
        accent_hover="#FFE44D",
        accent_secondary="#00FFFF",
        accent_secondary_hover="#66FFFF",
        text="#FFFFFF",
        text_secondary="#E5E5E5",
        text_muted="#B3B3B3",
        success="#00FF7F",
        warning="#FFB300",
        error="#FF4D4D",
        button_text="#000000",
        red_token="#FF4D4D",
        green_token="#00E676",
        yellow_token="#FFD600",
        blue_token="#40C4FF",
    ),
}

PALETTE: ThemePalette = THEMES["Royal Indigo"]


def get_palette(theme_name: str = "Royal Indigo") -> ThemePalette:
    return THEMES.get(theme_name, THEMES["Royal Indigo"])


def get_font_family() -> str:
    system = platform.system()
    if system == "Windows":
        return "Segoe UI"
    if system == "Darwin":
        return "SF Pro Text"
    return "DejaVu Sans"


def get_mono_family() -> str:
    system = platform.system()
    if system == "Windows":
        return "Consolas"
    if system == "Darwin":
        return "Menlo"
    return "DejaVu Sans Mono"


FONTS: dict[str, tuple[str, int, str]] = {
    "title": (get_font_family(), 20, "bold"),
    "subtitle": (get_font_family(), 11, "normal"),
    "heading": (get_font_family(), 14, "bold"),
    "subheading": (get_font_family(), 12, "bold"),
    "body": (get_font_family(), 10, "normal"),
    "body_bold": (get_font_family(), 10, "bold"),
    "caption": (get_font_family(), 9, "normal"),
    "badge": (get_font_family(), 8, "bold"),
    "mono": (get_mono_family(), 11, "normal"),
    "mono_lg": (get_mono_family(), 16, "bold"),
    "display": (get_mono_family(), 42, "bold"),
}


def center_window(window, width: int, height: int) -> None:
    window.update_idletasks()
    screen_w = window.winfo_screenwidth()
    screen_h = window.winfo_screenheight()
    x = max(0, (screen_w - width) // 2)
    y = max(0, (screen_h - height) // 2)
    window.geometry(f"{width}x{height}+{x}+{y}")


def apply_ttk_theme(root, theme_name: str = "Royal Indigo") -> ThemePalette:
    from tkinter import ttk

    palette = get_palette(theme_name)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    root.configure(bg=palette.bg)
    style.configure(".", background=palette.bg, foreground=palette.text, font=FONTS["body"])
    style.configure("TFrame", background=palette.bg)
    style.configure("Secondary.TFrame", background=palette.bg_secondary)
    style.configure("Card.TFrame", background=palette.surface)
    style.configure("TLabel", background=palette.bg, foreground=palette.text, font=FONTS["body"])
    style.configure(
        "TCombobox",
        fieldbackground=palette.bg_secondary,
        background=palette.surface,
        foreground=palette.text,
        arrowcolor=palette.accent,
        bordercolor=palette.border,
        lightcolor=palette.border,
        darkcolor=palette.border,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", palette.bg_secondary)],
        selectbackground=[("readonly", palette.surface_hover)],
        selectforeground=[("readonly", palette.text)],
    )
    style.configure(
        "Treeview",
        background=palette.bg_secondary,
        fieldbackground=palette.bg_secondary,
        foreground=palette.text,
        bordercolor=palette.border,
        rowheight=28,
        font=FONTS["body"],
    )
    style.configure(
        "Treeview.Heading",
        background=palette.surface,
        foreground=palette.accent,
        font=FONTS["body_bold"],
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", palette.surface_hover)],
        foreground=[("selected", palette.text)],
    )
    return palette
