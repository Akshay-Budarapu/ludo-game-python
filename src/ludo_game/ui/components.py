"""Styled, keyboard-accessible Tkinter UI components for Ludo Royale.

Created and owned by Akshay Budarapu (https://github.com/Akshay-Budarapu).
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

from ludo_game.ui.theme import FONTS, PALETTE, ThemePalette


class CardFrame(tk.Frame):
    """Elevated surface container with a subtle border."""

    def __init__(
        self,
        master: tk.Misc,
        padding: int = 12,
        palette: ThemePalette = PALETTE,
        **kwargs,
    ) -> None:
        super().__init__(
            master,
            bg=palette.surface,
            highlightbackground=palette.border,
            highlightthickness=1,
            bd=0,
            **kwargs,
        )
        self.inner = tk.Frame(self, bg=palette.surface)
        self.inner.pack(fill="both", expand=True, padx=padding, pady=padding)


class ActionButton(tk.Button):
    """Flat, hover- and focus-aware button supporting keyboard Return activation."""

    def __init__(
        self,
        master: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        variant: str = "primary",
        padx: int = 14,
        pady: int = 7,
        palette: ThemePalette = PALETTE,
        **kwargs,
    ) -> None:
        variants = {
            "primary": (palette.accent, palette.accent_hover, palette.button_text),
            "secondary": (palette.accent_secondary, palette.accent_secondary_hover, palette.text),
            "subtle": (palette.bg_secondary, palette.surface_hover, palette.text),
            "danger": (palette.error, "#FCA5A5", palette.button_text),
            "success": (palette.success, "#86EFAC", palette.button_text),
        }
        bg, hover_bg, fg = variants.get(variant, variants["primary"])
        self._bg = bg
        self._hover_bg = hover_bg
        super().__init__(
            master,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover_bg,
            activeforeground=fg,
            disabledforeground=palette.text_muted,
            font=FONTS["body_bold"],
            relief="flat",
            bd=0,
            padx=padx,
            pady=pady,
            cursor="hand2",
            takefocus=1,
            highlightthickness=1,
            highlightbackground=bg,
            highlightcolor=palette.accent,
            **kwargs,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<Return>", self._on_key_activate)

    def _on_enter(self, _event: tk.Event) -> None:
        if str(self.cget("state")) != "disabled":
            self.configure(bg=self._hover_bg)

    def _on_leave(self, _event: tk.Event) -> None:
        self.configure(bg=self._bg)

    def _on_key_activate(self, _event: tk.Event) -> None:
        if str(self.cget("state")) != "disabled":
            self.invoke()


class StatusBanner(tk.Frame):
    """Inline notification bar for info, success, warning, and error messages."""

    def __init__(
        self,
        master: tk.Misc,
        initial_text: str = "",
        palette: ThemePalette = PALETTE,
    ) -> None:
        super().__init__(
            master,
            bg=palette.bg_secondary,
            highlightbackground=palette.border,
            highlightthickness=1,
        )
        self._palette = palette
        self._colors = {
            "info": palette.accent_secondary,
            "success": palette.success,
            "warning": palette.warning,
            "error": palette.error,
        }
        self._indicator = tk.Frame(self, bg=palette.accent_secondary, width=4)
        self._indicator.pack(side="left", fill="y")
        self._label = tk.Label(
            self,
            text=initial_text,
            bg=palette.bg_secondary,
            fg=palette.text_secondary,
            font=FONTS["caption"],
            anchor="w",
            padx=10,
            pady=6,
        )
        self._label.pack(side="left", fill="x", expand=True)

    @property
    def message(self) -> str:
        return str(self._label.config_state.get("text", "")) if hasattr(self._label, "config_state") else str(self._label.cget("text"))

    def set_status(self, message: str, level: str = "info") -> None:
        color = self._colors.get(level, self._palette.accent_secondary)
        self._indicator.configure(bg=color)
        fg = (
            self._palette.text
            if level in ("success", "warning", "error")
            else self._palette.text_secondary
        )
        self._label.configure(text=message, fg=fg)


class AppHeader(tk.Frame):
    """Application header with title, subtitle, and badge."""

    def __init__(
        self,
        master: tk.Misc,
        title: str,
        subtitle: str,
        badge: str | None = None,
        palette: ThemePalette = PALETTE,
    ) -> None:
        super().__init__(master, bg=palette.bg)
        top_row = tk.Frame(self, bg=palette.bg)
        top_row.pack(fill="x")

        tk.Label(
            top_row,
            text=title,
            bg=palette.bg,
            fg=palette.text,
            font=FONTS["title"],
            anchor="w",
        ).pack(side="left")

        if badge:
            tk.Label(
                top_row,
                text=badge,
                bg=palette.surface,
                fg=palette.accent,
                font=FONTS["badge"],
                padx=8,
                pady=3,
            ).pack(side="right", pady=4)

        tk.Label(
            self,
            text=subtitle,
            bg=palette.bg,
            fg=palette.text_secondary,
            font=FONTS["subtitle"],
            anchor="w",
            wraplength=880,
            justify="left",
        ).pack(fill="x", pady=(3, 0))
