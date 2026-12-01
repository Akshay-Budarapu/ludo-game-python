"""Multi-view Tkinter Canvas desktop interface for Ludo Royale — Strategy Board Game.

Views included:
1. Main Board Arena (15x15 Ludo board, dice panel, turn phase indicator, move hint, match log, keyboard & mouse token control)
2. Match Setup & Rules (2–4 players, custom player names, AI difficulty per seat, optional blockade rules, reproducible RNG seed)
3. Match History & Replay (Completed match summaries, lifetime statistics, deterministic replay verification, JSON match export)
4. Rules Guide & Settings / About (Tabletop rules reference, theme switcher, colorblind accessibility symbols, AI delay, Akshay Budarapu attribution)

Created and owned by Akshay Budarapu (https://github.com/Akshay-Budarapu).
"""

from __future__ import annotations

import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from ludo_game.config import (
    APP_SHORT_TITLE,
    APP_TITLE,
    APP_VERSION,
    AUTHOR,
    COPYRIGHT_LINE,
    DEFAULT_HISTORY_PATH,
    DEFAULT_SAVE_PATH,
    DEFAULT_SETTINGS_PATH,
    GITHUB_URL,
    REPO_URL,
    LudoSettings,
    load_settings,
    save_settings,
)
from ludo_game.core.ai import get_move_hint
from ludo_game.core.engine import (
    COLOR_ACCESSIBILITY_SYMBOLS,
    HOME_COLUMN_START,
    HOME_FINISH,
    SAFE_SQUARES,
    START_INDICES,
    AIDifficulty,
    LudoBoard,
    LudoGame,
    LudoRuleset,
    PlayerColor,
)
from ludo_game.services.history import (
    MatchHistoryStore,
    replay_match_from_record,
)
from ludo_game.services.persistence import (
    load_match_from_file,
    save_match_to_file,
)
from ludo_game.ui.components import (
    ActionButton,
    AppHeader,
    CardFrame,
    StatusBanner,
)
from ludo_game.ui.theme import (
    FONTS,
    THEMES,
    apply_ttk_theme,
    center_window,
)

# 52-cell clockwise outer path on a 15x15 grid (row, col)
MAIN_TRACK_COORDS: list[tuple[int, int]] = [
    (6, 1), (6, 2), (6, 3), (6, 4), (6, 5),
    (5, 6), (4, 6), (3, 6), (2, 6), (1, 6), (0, 6),
    (0, 7), (0, 8),
    (1, 8), (2, 8), (3, 8), (4, 8), (5, 8),
    (6, 9), (6, 10), (6, 11), (6, 12), (6, 13), (6, 14),
    (7, 14), (8, 14),
    (8, 13), (8, 12), (8, 11), (8, 10), (8, 9),
    (9, 8), (10, 8), (11, 8), (12, 8), (13, 8), (14, 8),
    (14, 7), (14, 6),
    (13, 6), (12, 6), (11, 6), (10, 6), (9, 6),
    (8, 5), (8, 4), (8, 3), (8, 2), (8, 1), (8, 0),
    (7, 0), (6, 0),
]

HOME_COLUMN_COORDS: dict[PlayerColor, list[tuple[int, int]]] = {
    PlayerColor.RED: [(7, 1), (7, 2), (7, 3), (7, 4), (7, 5)],
    PlayerColor.GREEN: [(1, 7), (2, 7), (3, 7), (4, 7), (5, 7)],
    PlayerColor.YELLOW: [(7, 13), (7, 12), (7, 11), (7, 10), (7, 9)],
    PlayerColor.BLUE: [(13, 7), (12, 7), (11, 7), (10, 7), (9, 7)],
}

YARD_TOKEN_COORDS: dict[PlayerColor, list[tuple[float, float]]] = {
    PlayerColor.RED: [(1.8, 1.8), (1.8, 4.2), (4.2, 1.8), (4.2, 4.2)],
    PlayerColor.GREEN: [(1.8, 10.8), (1.8, 13.2), (4.2, 10.8), (4.2, 13.2)],
    PlayerColor.YELLOW: [(10.8, 10.8), (10.8, 13.2), (13.2, 10.8), (13.2, 13.2)],
    PlayerColor.BLUE: [(10.8, 1.8), (10.8, 4.2), (13.2, 1.8), (13.2, 4.2)],
}

FINISH_COORDS: dict[PlayerColor, tuple[float, float]] = {
    PlayerColor.RED: (7.5, 6.4),
    PlayerColor.GREEN: (6.4, 7.5),
    PlayerColor.YELLOW: (7.5, 8.6),
    PlayerColor.BLUE: (8.6, 7.5),
}

PRESET_MODES: dict[str, list[tuple[PlayerColor, str, bool, AIDifficulty]]] = {
    "2 Players (You vs AI)": [
        (PlayerColor.RED, "Red (You)", False, AIDifficulty.STANDARD),
        (PlayerColor.YELLOW, "Yellow (AI)", True, AIDifficulty.STANDARD),
    ],
    "2 Players (Local Hot-Seat)": [
        (PlayerColor.RED, "Player 1 (Red)", False, AIDifficulty.STANDARD),
        (PlayerColor.YELLOW, "Player 2 (Yellow)", False, AIDifficulty.STANDARD),
    ],
    "4 Players (You + 3 AI)": [
        (PlayerColor.RED, "Red (You)", False, AIDifficulty.STANDARD),
        (PlayerColor.GREEN, "Green (AI)", True, AIDifficulty.BEGINNER),
        (PlayerColor.YELLOW, "Yellow (AI)", True, AIDifficulty.STANDARD),
        (PlayerColor.BLUE, "Blue (AI)", True, AIDifficulty.ADVANCED),
    ],
    "4 Players (Local Hot-Seat)": [
        (PlayerColor.RED, "Red", False, AIDifficulty.STANDARD),
        (PlayerColor.GREEN, "Green", False, AIDifficulty.STANDARD),
        (PlayerColor.YELLOW, "Yellow", False, AIDifficulty.STANDARD),
        (PlayerColor.BLUE, "Blue", False, AIDifficulty.STANDARD),
    ],
}


class LudoApp:
    """Ludo Royale main controller with generation-tagged race-safe AI callbacks and multi-view navigation."""

    CELL_SIZE = 38
    BOARD_PX = CELL_SIZE * 15

    def __init__(
        self,
        root: tk.Tk,
        save_path: Path = DEFAULT_SAVE_PATH,
        history_path: Path = DEFAULT_HISTORY_PATH,
        settings_path: Path = DEFAULT_SETTINGS_PATH,
        show_dialogs: bool = True,
    ) -> None:
        self.root = root
        self.save_path = Path(save_path)
        self.history_store = MatchHistoryStore(history_path)
        self.settings_path = Path(settings_path)
        self.settings: LudoSettings = load_settings(self.settings_path)
        self.show_dialogs = show_dialogs

        self.root.title(f"{APP_TITLE} v{APP_VERSION}")
        self.root.minsize(1020, 740)
        self.palette = apply_ttk_theme(self.root, theme_name=self.settings.theme_name)
        center_window(self.root, 1100, 780)

        self.mode_var = tk.StringVar(value="2 Players (You vs AI)")
        self.ai_difficulty_var = tk.StringVar(value=self.settings.default_ai_difficulty)
        self.blockades_var = tk.BooleanVar(value=False)
        self.exact_home_var = tk.BooleanVar(value=True)
        self.triple_six_var = tk.BooleanVar(value=True)
        self.seed_var = tk.StringVar(value="")

        # Race-safety generation counter: incremented on every new game, restart, load, or close
        self._match_generation: int = 0
        self.ai_job: str | None = None
        self._match_start_monotonic: float = time.monotonic()
        self.token_hitboxes: list[tuple[float, float, float, PlayerColor, int]] = []

        self.game = LudoGame(PRESET_MODES[self.mode_var.get()])
        self._views: dict[str, tk.Frame] = {}
        self._nav_buttons: dict[str, ActionButton] = {}
        self.active_view_name: str = "board"

        self._build_ui()
        self._bind_shortcuts()
        self._redraw_board()
        self._refresh_sidebar()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _color_hex(self, color: PlayerColor) -> str:
        mapping = {
            PlayerColor.RED: self.palette.red_token,
            PlayerColor.GREEN: self.palette.green_token,
            PlayerColor.YELLOW: self.palette.yellow_token,
            PlayerColor.BLUE: self.palette.blue_token,
        }
        return mapping[color]

    # ------------------------------------------------------------------
    # Multi-View Navigation & Layout
    # ------------------------------------------------------------------
    def _build_ui(self) -> None:
        for child in self.root.winfo_children():
            child.destroy()
        self._views.clear()
        self._nav_buttons.clear()

        self.container = tk.Frame(self.root, bg=self.palette.bg)
        self.container.pack(fill="both", expand=True, padx=20, pady=14)

        AppHeader(
            self.container,
            title=APP_TITLE,
            subtitle=f"Tactical 2–4 player Ludo board game with multi-tier heuristic AI, replay history, and save protection — Created by {AUTHOR}",
            badge=f"v{APP_VERSION}",
            palette=self.palette,
        ).pack(fill="x", pady=(0, 8))

        nav_card = CardFrame(self.container, padding=8, palette=self.palette)
        nav_card.pack(fill="x", pady=(0, 10))
        nav_row = nav_card.inner

        for key, label in (
            ("board", "1. Board Arena"),
            ("setup", "2. Match Setup & Rules"),
            ("history", "3. Match History & Replay"),
            ("settings", "4. Rules Guide, Settings & About"),
        ):
            btn = ActionButton(
                nav_row,
                label,
                command=lambda k=key: self.switch_view(k),
                variant="primary" if key == self.active_view_name else "subtle",
                padx=12,
                pady=5,
                palette=self.palette,
            )
            btn.pack(side="left", padx=(0, 8))
            self._nav_buttons[key] = btn

        self.phase_badge_label = tk.Label(
            nav_row,
            text="PHASE: WAITING FOR ROLL",
            bg=self.palette.surface,
            fg=self.palette.accent,
            font=FONTS["body_bold"],
        )
        self.phase_badge_label.pack(side="right", padx=(8, 4))

        self.deck = tk.Frame(self.container, bg=self.palette.bg)
        self.deck.pack(fill="both", expand=True, pady=(0, 8))

        for key in ("board", "setup", "history", "settings"):
            self._views[key] = tk.Frame(self.deck, bg=self.palette.bg)

        self._build_board_view(self._views["board"])
        self._build_setup_view(self._views["setup"])
        self._build_history_view(self._views["history"])
        self._build_settings_view(self._views["settings"])

        self.status_banner = StatusBanner(
            self.container,
            "Roll the dice (Space / R) to begin. Rolling a 6 deploys a token from the yard.",
            palette=self.palette,
        )
        self.status_banner.pack(fill="x")
        self.switch_view(self.active_view_name)

    def switch_view(self, view_name: str) -> None:
        if view_name not in self._views:
            return
        for name, frame in self._views.items():
            frame.pack_forget()
            if name in self._nav_buttons:
                is_active = name == view_name
                self._nav_buttons[name].configure(
                    bg=self.palette.accent if is_active else self.palette.bg_secondary,
                    fg=self.palette.button_text if is_active else self.palette.text,
                )
        self.active_view_name = view_name
        self._views[view_name].pack(fill="both", expand=True)
        if view_name == "history":
            self._refresh_history_view()

    # ------------------------------------------------------------------
    # View 1: Main Board Arena
    # ------------------------------------------------------------------
    def _build_board_view(self, parent: tk.Frame) -> None:
        body = tk.Frame(parent, bg=self.palette.bg)
        body.pack(fill="both", expand=True)

        board_card = CardFrame(body, padding=8, palette=self.palette)
        board_card.pack(side="left", fill="y", padx=(0, 14))
        self.canvas = tk.Canvas(
            board_card.inner,
            width=self.BOARD_PX,
            height=self.BOARD_PX,
            bg=self.palette.bg_secondary,
            highlightthickness=0,
        )
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._on_board_click)
        self.canvas.bind("<Motion>", self._on_board_motion)

        side = tk.Frame(body, bg=self.palette.bg)
        side.pack(side="left", fill="both", expand=True)

        # Quick Match Bar
        setup_card = CardFrame(side, padding=10, palette=self.palette)
        setup_card.pack(fill="x", pady=(0, 8))
        tk.Label(setup_card.inner, text="QUICK MODE & PERSISTENCE", bg=self.palette.surface, fg=self.palette.text_muted, font=FONTS["badge"], anchor="w").pack(fill="x", pady=(0, 4))
        mode_cb = ttk.Combobox(setup_card.inner, textvariable=self.mode_var, values=list(PRESET_MODES.keys()), state="readonly")
        mode_cb.pack(fill="x", pady=(0, 6))

        btn_row = tk.Frame(setup_card.inner, bg=self.palette.surface)
        btn_row.pack(fill="x")
        ActionButton(btn_row, "New Game", command=self._start_new_game, variant="primary", padx=10, pady=5, palette=self.palette).pack(side="left", expand=True, fill="x", padx=(0, 6))
        ActionButton(btn_row, "Restart", command=self._restart_game, variant="subtle", padx=10, pady=5, palette=self.palette).pack(side="left", expand=True, fill="x")

        save_row = tk.Frame(setup_card.inner, bg=self.palette.surface)
        save_row.pack(fill="x", pady=(6, 0))
        ActionButton(save_row, "Save Match [Ctrl+S]", command=self._save_match, variant="subtle", padx=10, pady=4, palette=self.palette).pack(side="left", expand=True, fill="x", padx=(0, 6))
        ActionButton(save_row, "Load Match [Ctrl+L]", command=self._load_match, variant="subtle", padx=10, pady=4, palette=self.palette).pack(side="left", expand=True, fill="x")

        # Active Turn & Dice Card
        turn_card = CardFrame(side, padding=10, palette=self.palette)
        turn_card.pack(fill="x", pady=(0, 8))
        tk.Label(turn_card.inner, text="ACTIVE TURN & TACTICAL HINT", bg=self.palette.surface, fg=self.palette.text_muted, font=FONTS["badge"], anchor="w").pack(fill="x")
        self.turn_label = tk.Label(turn_card.inner, text="Red (You)", bg=self.palette.surface, fg=self.palette.accent, font=FONTS["heading"], anchor="w")
        self.turn_label.pack(fill="x", pady=(2, 6))

        dice_row = tk.Frame(turn_card.inner, bg=self.palette.surface)
        dice_row.pack(fill="x", pady=(0, 6))
        self.dice_canvas = tk.Canvas(dice_row, width=72, height=72, bg=self.palette.surface, highlightthickness=0)
        self.dice_canvas.pack(side="left", padx=(0, 12))
        self._draw_dice(None)

        right_dice = tk.Frame(dice_row, bg=self.palette.surface)
        right_dice.pack(side="left", fill="both", expand=True)
        self.roll_btn = ActionButton(right_dice, "Roll Dice [Space / R]", command=self._handle_roll, variant="secondary", pady=8, palette=self.palette)
        self.roll_btn.pack(fill="x", pady=(0, 6))

        tok_btn_row = tk.Frame(right_dice, bg=self.palette.surface)
        tok_btn_row.pack(fill="x")
        self.token_buttons: list[ActionButton] = []
        for tid in range(4):
            tbtn = ActionButton(
                tok_btn_row,
                f"#{tid + 1}",
                command=lambda t=tid: self._on_token_shortcut(t),
                variant="subtle",
                padx=8,
                pady=4,
                palette=self.palette,
            )
            tbtn.pack(side="left", expand=True, fill="x", padx=(0 if tid == 0 else 4, 0))
            self.token_buttons.append(tbtn)

        self.hint_label = tk.Label(
            turn_card.inner,
            text="Hint: Roll the dice to evaluate tactical options.",
            bg=self.palette.surface,
            fg=self.palette.text_secondary,
            font=FONTS["caption"],
            anchor="w",
            justify="left",
            wraplength=360,
        )
        self.hint_label.pack(fill="x")

        # Player Standings Card
        scores_card = CardFrame(side, padding=10, palette=self.palette)
        scores_card.pack(fill="x", pady=(0, 8))
        tk.Label(scores_card.inner, text="PLAYER STANDINGS", bg=self.palette.surface, fg=self.palette.text_muted, font=FONTS["badge"], anchor="w").pack(fill="x", pady=(0, 4))
        self.progress_frame = tk.Frame(scores_card.inner, bg=self.palette.surface)
        self.progress_frame.pack(fill="x")

        # Match Event Log Card
        log_card = CardFrame(side, padding=10, palette=self.palette)
        log_card.pack(fill="both", expand=True)
        tk.Label(log_card.inner, text="MATCH EVENT LOG", bg=self.palette.surface, fg=self.palette.text_muted, font=FONTS["badge"], anchor="w").pack(fill="x", pady=(0, 4))
        self.log_list = tk.Listbox(
            log_card.inner,
            bg=self.palette.bg_secondary,
            fg=self.palette.text_secondary,
            font=FONTS["caption"],
            relief="flat",
            bd=0,
            highlightthickness=0,
        )
        self.log_list.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # View 2: Custom Match Setup & Ruleset Configuration
    # ------------------------------------------------------------------
    def _build_setup_view(self, parent: tk.Frame) -> None:
        card = CardFrame(parent, padding=16, palette=self.palette)
        card.pack(fill="both", expand=True)
        inner = card.inner

        tk.Label(inner, text="CUSTOM MATCH & RULESET CONFIGURATION", bg=self.palette.surface, fg=self.palette.accent, font=FONTS["heading"], anchor="w").pack(fill="x", pady=(0, 10))

        row1 = tk.Frame(inner, bg=self.palette.surface)
        row1.pack(fill="x", pady=(0, 10))
        tk.Label(row1, text="Preset Seat Template:", bg=self.palette.surface, fg=self.palette.text, font=FONTS["body_bold"], width=22, anchor="w").pack(side="left")
        ttk.Combobox(row1, textvariable=self.mode_var, values=list(PRESET_MODES.keys()), state="readonly", width=28).pack(side="left")

        row2 = tk.Frame(inner, bg=self.palette.surface)
        row2.pack(fill="x", pady=(0, 10))
        tk.Label(row2, text="AI Heuristic Difficulty:", bg=self.palette.surface, fg=self.palette.text, font=FONTS["body_bold"], width=22, anchor="w").pack(side="left")
        ttk.Combobox(row2, textvariable=self.ai_difficulty_var, values=["beginner", "standard", "advanced"], state="readonly", width=28).pack(side="left")

        row3 = tk.Frame(inner, bg=self.palette.surface)
        row3.pack(fill="x", pady=(0, 10))
        tk.Label(row3, text="Optional RNG Seed (int):", bg=self.palette.surface, fg=self.palette.text, font=FONTS["body_bold"], width=22, anchor="w").pack(side="left")
        self.seed_entry = tk.Entry(row3, textvariable=self.seed_var, width=30, bg=self.palette.bg_secondary, fg=self.palette.text, insertbackground=self.palette.accent, relief="flat")
        self.seed_entry.pack(side="left", ipady=4)

        tk.Checkbutton(
            inner,
            text="Enable Friendly Double-Token Blockades (Tournament Variant: 2 friendly tokens on a non-safe square block opponents)",
            variable=self.blockades_var,
            bg=self.palette.surface,
            fg=self.palette.text,
            selectcolor=self.palette.bg_secondary,
            activebackground=self.palette.surface,
            activeforeground=self.palette.text,
            font=FONTS["body"],
        ).pack(anchor="w", pady=(4, 4))

        tk.Checkbutton(
            inner,
            text="Require Exact Roll to Enter Center Home (56)",
            variable=self.exact_home_var,
            bg=self.palette.surface,
            fg=self.palette.text,
            selectcolor=self.palette.bg_secondary,
            activebackground=self.palette.surface,
            activeforeground=self.palette.text,
            font=FONTS["body"],
        ).pack(anchor="w", pady=(2, 4))

        tk.Checkbutton(
            inner,
            text="Forfeit Turn on Three Consecutive 6s",
            variable=self.triple_six_var,
            bg=self.palette.surface,
            fg=self.palette.text,
            selectcolor=self.palette.bg_secondary,
            activebackground=self.palette.surface,
            activeforeground=self.palette.text,
            font=FONTS["body"],
        ).pack(anchor="w", pady=(2, 14))

        ActionButton(
            inner,
            "Launch Configured Match",
            command=lambda: (self._start_new_game(confirm=False), self.switch_view("board")),
            variant="primary",
            palette=self.palette,
        ).pack(anchor="w")

    # ------------------------------------------------------------------
    # View 3: Match History, Aggregate Statistics & Deterministic Replay
    # ------------------------------------------------------------------
    def _build_history_view(self, parent: tk.Frame) -> None:
        card = CardFrame(parent, padding=14, palette=self.palette)
        card.pack(fill="both", expand=True)
        inner = card.inner

        top_h = tk.Frame(inner, bg=self.palette.surface)
        top_h.pack(fill="x", pady=(0, 8))
        tk.Label(top_h, text="COMPLETED MATCH HISTORY & REPLAY ARCHIVE", bg=self.palette.surface, fg=self.palette.accent, font=FONTS["heading"]).pack(side="left")

        ActionButton(top_h, "Clear History", command=self._clear_match_history, variant="danger", padx=10, pady=4, palette=self.palette).pack(side="right", padx=(6, 0))
        ActionButton(top_h, "Export Selected JSON", command=self._export_selected_match_json, variant="subtle", padx=10, pady=4, palette=self.palette).pack(side="right", padx=(6, 0))
        ActionButton(top_h, "Verify & Replay Selected Match", command=self._replay_selected_match, variant="secondary", padx=10, pady=4, palette=self.palette).pack(side="right")

        self.history_stats_label = tk.Label(
            inner,
            text="Total Matches: 0 | Human Wins: 0 | AI Wins: 0 | Total Captures: 0",
            bg=self.palette.surface,
            fg=self.palette.text_secondary,
            font=FONTS["body_bold"],
            anchor="w",
        )
        self.history_stats_label.pack(fill="x", pady=(0, 8))

        cols = ("id", "timestamp", "winner", "seat", "turns", "captures", "duration")
        self.history_tree = ttk.Treeview(inner, columns=cols, show="headings", height=12)
        for col, label, w in (
            ("id", "Match ID", 110),
            ("timestamp", "Completed At", 170),
            ("winner", "Winner", 150),
            ("seat", "Seat Type", 100),
            ("turns", "Total Turns", 95),
            ("captures", "Captures", 95),
            ("duration", "Duration (s)", 100),
        ):
            self.history_tree.heading(col, text=label)
            self.history_tree.column(col, width=w, anchor="center")
        self.history_tree.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # View 4: Rules Reference, Settings & About (Akshay Budarapu)
    # ------------------------------------------------------------------
    def _build_settings_view(self, parent: tk.Frame) -> None:
        row = tk.Frame(parent, bg=self.palette.bg)
        row.pack(fill="both", expand=True)

        left = CardFrame(row, padding=16, palette=self.palette)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        l_in = left.inner

        tk.Label(l_in, text="PREFERENCES & ACCESSIBILITY", bg=self.palette.surface, fg=self.palette.accent, font=FONTS["heading"], anchor="w").pack(fill="x", pady=(0, 10))

        self.theme_var = tk.StringVar(value=self.settings.theme_name)
        tk.Label(l_in, text="Tabletop Visual Theme:", bg=self.palette.surface, fg=self.palette.text, font=FONTS["body_bold"], anchor="w").pack(fill="x")
        ttk.Combobox(l_in, textvariable=self.theme_var, values=list(THEMES.keys()), state="readonly").pack(fill="x", pady=(4, 10))

        self.delay_var = tk.IntVar(value=self.settings.ai_delay_ms)
        tk.Label(l_in, text="AI Thinking Delay (ms):", bg=self.palette.surface, fg=self.palette.text, font=FONTS["body_bold"], anchor="w").pack(fill="x")
        ttk.Combobox(l_in, textvariable=self.delay_var, values=[100, 250, 420, 700, 1000], state="readonly").pack(fill="x", pady=(4, 10))

        self.hints_var = tk.BooleanVar(value=self.settings.show_move_hints)
        tk.Checkbutton(
            l_in,
            text="Show Tactical Move Hints on Human Turns",
            variable=self.hints_var,
            bg=self.palette.surface,
            fg=self.palette.text,
            selectcolor=self.palette.bg_secondary,
            activebackground=self.palette.surface,
            font=FONTS["body"],
        ).pack(anchor="w", pady=(2, 6))

        self.cb_badges_var = tk.BooleanVar(value=self.settings.show_colorblind_badges)
        tk.Checkbutton(
            l_in,
            text="Show Colorblind Shape+Letter Token Badges (R▲, G■, Y●, B◆)",
            variable=self.cb_badges_var,
            bg=self.palette.surface,
            fg=self.palette.text,
            selectcolor=self.palette.bg_secondary,
            activebackground=self.palette.surface,
            font=FONTS["body"],
        ).pack(anchor="w", pady=(2, 12))

        ActionButton(l_in, "Apply & Save Preferences", command=self._apply_settings, variant="primary", palette=self.palette).pack(anchor="w")

        right = CardFrame(row, padding=16, palette=self.palette)
        right.pack(side="left", fill="both", expand=True)
        r_in = right.inner

        tk.Label(r_in, text="ABOUT & RULES REFERENCE", bg=self.palette.surface, fg=self.palette.accent, font=FONTS["heading"], anchor="w").pack(fill="x", pady=(0, 8))
        about_info = (
            f"{APP_TITLE} ({APP_SHORT_TITLE})\n"
            f"Version: {APP_VERSION}\n"
            f"Created by: {AUTHOR}\n"
            f"Sole Owner & Maintainer: {AUTHOR}\n"
            f"GitHub: {GITHUB_URL}\n"
            f"Repository: {REPO_URL}\n"
            f"{COPYRIGHT_LINE} (MIT License)\n\n"
            "Official Ludo Royale Rules Summary:\n"
            "• Yard Exit: Roll a 6 to deploy a token from its corner yard onto index 0.\n"
            "• Safe Squares: 8 star squares {0, 8, 13, 21, 26, 34, 39, 47} protect tokens from capture.\n"
            "• Captures: Landing on an opponent token on a non-safe square sends it back to its yard (-1) and awards a bonus roll.\n"
            "• Extra Turns: Awarded on rolling a 6, capturing an opponent, or bringing a token home (56).\n"
            "• Triple-Six Rule: Rolling three consecutive 6s immediately forfeits the turn.\n"
            "• Exact Finish: Tokens in the home stretch (51..55) require an exact roll to enter the center triangle (56).\n"
            "• Optional Blockades: Enable Friendly Blockades in Match Setup so 2 friendly tokens block opponent passage."
        )
        tk.Label(
            r_in,
            text=about_info,
            bg=self.palette.surface,
            fg=self.palette.text_secondary,
            font=FONTS["body"],
            justify="left",
            anchor="nw",
            wraplength=450,
        ).pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # Keyboard Shortcuts & Race-Safe AI Lifecycle
    # ------------------------------------------------------------------
    def _shortcut_allowed(self, event: tk.Event) -> bool:
        """Ignore board shortcuts when typing inside text inputs or viewing other tabs."""
        if self.active_view_name != "board":
            return False
        widget = getattr(event, "widget", None)
        if widget is getattr(self, "seed_entry", None):
            return False
        input_types = tuple(
            cls
            for cls in (
                getattr(tk, "Entry", None),
                getattr(ttk, "Entry", None),
                getattr(ttk, "Combobox", None),
            )
            if cls is not None and not issubclass(type(self.root), cls)
        )
        return not (input_types and isinstance(widget, input_types))

    def _bind_shortcuts(self) -> None:
        self.root.bind("<space>", lambda e: self._handle_roll() if self._shortcut_allowed(e) else None)
        self.root.bind("<r>", lambda e: self._handle_roll() if self._shortcut_allowed(e) else None)
        self.root.bind("<R>", lambda e: self._handle_roll() if self._shortcut_allowed(e) else None)
        self.root.bind("1", lambda e: self._on_token_shortcut(0) if self._shortcut_allowed(e) else None)
        self.root.bind("2", lambda e: self._on_token_shortcut(1) if self._shortcut_allowed(e) else None)
        self.root.bind("3", lambda e: self._on_token_shortcut(2) if self._shortcut_allowed(e) else None)
        self.root.bind("4", lambda e: self._on_token_shortcut(3) if self._shortcut_allowed(e) else None)
        self.root.bind("<Control-s>", lambda _e: self._save_match())
        self.root.bind("<Control-S>", lambda _e: self._save_match())
        self.root.bind("<Control-l>", lambda _e: self._load_match())
        self.root.bind("<Control-L>", lambda _e: self._load_match())
        self.root.bind("<Control-n>", lambda _e: self._start_new_game())
        self.root.bind("<Control-N>", lambda _e: self._start_new_game())

    def _cancel_ai(self) -> None:
        self._match_generation += 1
        if self.ai_job is not None:
            try:
                self.root.after_cancel(self.ai_job)
            except Exception:
                pass
            self.ai_job = None

    def _build_configured_players(self) -> list[tuple[PlayerColor, str, bool, AIDifficulty]]:
        base = PRESET_MODES.get(self.mode_var.get(), PRESET_MODES["2 Players (You vs AI)"])
        selected_diff = AIDifficulty(self.ai_difficulty_var.get() or "standard")
        return [
            (color, name, is_ai, selected_diff if is_ai else diff)
            for color, name, is_ai, diff in base
        ]

    def _start_new_game(self, confirm: bool = True) -> None:
        if (
            confirm
            and self.show_dialogs
            and self.settings.confirm_before_new_game
            and self.game.turn_counter > 0
            and self.game.winner is None
        ):
            if not messagebox.askyesno(
                "Confirm New Match",
                "An active match is in progress. Start a new match and discard current board progress?",
            ):
                return

        self._cancel_ai()
        seed_text = self.seed_var.get().strip()
        seed_val = int(seed_text) if seed_text.lstrip("-").isdigit() else None
        ruleset = LudoRuleset(
            exact_home_roll=bool(self.exact_home_var.get()),
            triple_six_forfeit=bool(self.triple_six_var.get()),
            friendly_blockades=bool(self.blockades_var.get()),
        )
        self.game = LudoGame(
            player_configs=self._build_configured_players(),
            seed=seed_val,
            ruleset=ruleset,
        )
        self._match_start_monotonic = time.monotonic()
        self.log_list.delete(0, "end")
        self._log(f"Started: {self.mode_var.get()} (AI: {self.ai_difficulty_var.get()})")
        self._draw_dice(None)
        self._redraw_board()
        self._refresh_sidebar()
        self.status_banner.set_status("New match started. Roll the dice to begin.", "info")
        self._maybe_trigger_ai()

    def _restart_game(self) -> None:
        self._cancel_ai()
        self.game.reset()
        self._match_start_monotonic = time.monotonic()
        self.log_list.delete(0, "end")
        self._log("Match restarted.")
        self._draw_dice(None)
        self._redraw_board()
        self._refresh_sidebar()
        self.status_banner.set_status("Match reset to initial yard positions.", "info")
        self._maybe_trigger_ai()

    def _log(self, text: str) -> None:
        self.log_list.insert(0, text)
        if self.log_list.size() > 60:
            self.log_list.delete(60, "end")

    def _draw_dice(self, value: int | None) -> None:
        c = self.dice_canvas
        c.delete("all")
        c.create_rectangle(4, 4, 68, 68, fill=self.palette.bg_secondary, outline=self.palette.accent, width=2)
        if value is None:
            c.create_text(36, 36, text="?", fill=self.palette.text_muted, font=FONTS["title"])
            return
        pips = {
            1: [(36, 36)],
            2: [(20, 20), (52, 52)],
            3: [(20, 20), (36, 36), (52, 52)],
            4: [(20, 20), (52, 20), (20, 52), (52, 52)],
            5: [(20, 20), (52, 20), (36, 36), (20, 52), (52, 52)],
            6: [(20, 18), (52, 18), (20, 36), (52, 36), (20, 54), (52, 54)],
        }
        for x, y in pips[value]:
            c.create_oval(x - 5, y - 5, x + 5, y + 5, fill=self.palette.text, outline="")

    def _handle_roll(self, allow_ai: bool = False) -> None:
        if self.game.winner is not None or self.game.current_roll is not None:
            return
        player = self.game.current_player
        if player.is_ai and not allow_ai:
            return
        value, legal, triple_six = self.game.roll_dice()
        self._draw_dice(value)

        if triple_six:
            self._log(f"{player.name} rolled three 6s — turn forfeited.")
            self.status_banner.set_status(f"{player.name} rolled three consecutive 6s! Turn forfeited.", "warning")
        elif not legal:
            reasons = [
                self.game.explain_move_unavailable(t, value)
                for t in player.tokens
                if not t.is_finished
            ]
            sample_reason = reasons[0] if reasons and reasons[0] else "All tokens blocked or need 6."
            self._log(f"{player.name} rolled {value} — no legal moves.")
            self.status_banner.set_status(f"{player.name} rolled {value} — no legal moves ({sample_reason})", "info")
        else:
            self._log(f"{player.name} rolled {value}.")
            if len(legal) == 1 and not player.is_ai:
                self._execute_move(legal[0])
                return
            legal_labels = ", ".join(f"#{tid + 1}" for tid in legal)
            self.status_banner.set_status(
                f"{player.name} rolled {value}. Click highlighted token ({legal_labels}) or press 1-4.",
                "info",
            )

        self._redraw_board()
        self._refresh_sidebar()
        self._maybe_trigger_ai()

    def _on_token_shortcut(self, token_id: int) -> None:
        if (
            self.game.winner is not None
            or self.game.current_player.is_ai
            or self.game.current_roll is None
        ):
            return
        player = self.game.current_player
        token = player.tokens[token_id]
        reason = self.game.explain_move_unavailable(token, self.game.current_roll)
        if reason is not None:
            self.status_banner.set_status(reason, "warning")
            return
        self._execute_move(token_id)

    def _execute_move(self, token_id: int) -> None:
        player = self.game.current_player
        result = self.game.move_token(token_id)
        if result.captured:
            cap_text = ", ".join(f"{c.value}#{tid + 1}" for c, tid in result.captured)
            self._log(f"{player.name} captured {cap_text}!")
            self.status_banner.set_status(f"{player.name} captured {cap_text} and earned an extra turn!", "success")
        elif result.reached_home:
            self._log(f"{player.name} brought Token #{token_id + 1} home!")
            self.status_banner.set_status(f"{player.name} reached home and earned an extra turn!", "success")
        elif result.extra_turn:
            self._log(f"{player.name} moved Token #{token_id + 1} and gets a bonus roll for 6.")
            self.status_banner.set_status(f"{player.name} rolled a 6 and gets another turn!", "info")
        else:
            self._log(f"{player.name} moved Token #{token_id + 1} ({result.old_progress} -> {result.new_progress}).")

        self._redraw_board()
        self._refresh_sidebar()

        if result.winner is not None:
            elapsed = max(0.0, time.monotonic() - self._match_start_monotonic)
            rec = self.history_store.record_completed_match(self.game, duration_seconds=elapsed)
            self._log(f"WINNER: {player.name} ({rec.total_turns} turns)!")
            self.status_banner.set_status(
                f"{player.name} won the match in {rec.total_turns} turns (Captures: {player.captures_made})!",
                "success",
            )
            if self.show_dialogs:
                messagebox.showinfo(
                    "Ludo Royale Winner",
                    (
                        f"Champion: {player.name}\n"
                        f"Total Turns: {rec.total_turns}\n"
                        f"Total Match Captures: {rec.total_captures}\n"
                        f"Duration: {rec.duration_seconds:.1f}s"
                    ),
                )
            return

        self._maybe_trigger_ai()

    def _maybe_trigger_ai(self) -> None:
        if self.ai_job is not None:
            try:
                self.root.after_cancel(self.ai_job)
            except Exception:
                pass
            self.ai_job = None
        if self.game.winner is not None:
            return
        if self.game.current_player.is_ai:
            expected_gen = self._match_generation
            expected_player_idx = self.game.current_player_index
            delay = 20 if self.settings.reduced_motion else self.settings.ai_delay_ms
            self.ai_job = self.root.after(
                delay,
                lambda g=expected_gen, p=expected_player_idx: self._run_ai_step(g, p),
            )

    def _run_ai_step(self, scheduled_generation: int, scheduled_player_index: int) -> None:
        self.ai_job = None
        # Strict race-safety check: abort if match generation or active player changed since scheduling
        if scheduled_generation != self._match_generation:
            return
        if self.game.winner is not None:
            return
        if self.game.current_player_index != scheduled_player_index:
            return
        if not self.game.current_player.is_ai:
            return

        if self.game.current_roll is None:
            self._handle_roll(allow_ai=True)
            return
        choice = self.game.choose_ai_move()
        if choice is not None:
            self._execute_move(choice)

    def _on_board_motion(self, event: tk.Event) -> None:
        if (
            self.game.winner is not None
            or self.game.current_player.is_ai
            or self.game.current_roll is None
        ):
            self.canvas.configure(cursor="")
            return
        legal = set(self.game.get_legal_moves())
        for cx, cy, radius, color, tid in reversed(self.token_hitboxes):
            if color == self.game.current_player.color and tid in legal:
                if (event.x - cx) ** 2 + (event.y - cy) ** 2 <= (radius + 6) ** 2:
                    self.canvas.configure(cursor="hand2")
                    return
        self.canvas.configure(cursor="")

    def _on_board_click(self, event: tk.Event) -> None:
        if (
            self.game.winner is not None
            or self.game.current_player.is_ai
            or self.game.current_roll is None
        ):
            return
        legal = set(self.game.get_legal_moves())
        for cx, cy, radius, color, tid in reversed(self.token_hitboxes):
            if color == self.game.current_player.color:
                if (event.x - cx) ** 2 + (event.y - cy) ** 2 <= (radius + 6) ** 2:
                    if tid in legal:
                        self._execute_move(tid)
                    else:
                        reason = self.game.explain_move_unavailable(
                            self.game.current_player.tokens[tid],
                            self.game.current_roll,
                        )
                        if reason:
                            self.status_banner.set_status(reason, "warning")
                    return

    def _refresh_sidebar(self) -> None:
        curr = self.game.current_player
        sym = COLOR_ACCESSIBILITY_SYMBOLS[curr.color] if self.settings.show_colorblind_badges else ""
        seat_tag = f" [AI:{curr.ai_difficulty.value}]" if curr.is_ai else ""
        self.turn_label.configure(
            text=f"{sym} {curr.name}{seat_tag}".strip(),
            fg=self._color_hex(curr.color),
        )
        self.phase_badge_label.configure(text=f"PHASE: {self.game.phase.value.upper()}")

        can_roll = (
            self.game.winner is None
            and self.game.current_roll is None
            and not curr.is_ai
        )
        self.roll_btn.configure(state="normal" if can_roll else "disabled")

        legal_set = set(self.game.get_legal_moves()) if not curr.is_ai else set()
        for tid, btn in enumerate(self.token_buttons):
            btn.configure(state="normal" if tid in legal_set else "disabled")

        if not curr.is_ai and self.game.current_roll is not None and self.settings.show_move_hints:
            hint = get_move_hint(self.game)
            if hint is not None:
                self.hint_label.configure(
                    text=f"Tactical Hint: Token #{hint.token_id + 1} — {hint.headline_reason}"
                )
            else:
                self.hint_label.configure(text="Hint: No legal moves available.")
        elif curr.is_ai and self.game.winner is None:
            self.hint_label.configure(text=f"AI ({curr.ai_difficulty.value}) is evaluating tactical options...")
        else:
            self.hint_label.configure(text="Hint: Press Space or R to roll the die.")

        for child in self.progress_frame.winfo_children():
            child.destroy()
        max_total = 4 * HOME_FINISH
        for p in self.game.players:
            row = tk.Frame(self.progress_frame, bg=self.palette.surface)
            row.pack(fill="x", pady=2)
            p_sym = COLOR_ACCESSIBILITY_SYMBOLS[p.color] if self.settings.show_colorblind_badges else ""
            tk.Label(
                row,
                text=f"{p_sym} {p.name}".strip(),
                bg=self.palette.surface,
                fg=self._color_hex(p.color),
                font=FONTS["body_bold"],
            ).pack(side="left")
            tk.Label(
                row,
                text=f"{p.finished_count}/4 Home | {p.captures_made} Cap",
                bg=self.palette.surface,
                fg=self.palette.text_secondary,
                font=FONTS["caption"],
            ).pack(side="right")

            bar_w = 180
            bar = tk.Canvas(
                self.progress_frame,
                width=bar_w,
                height=5,
                bg=self.palette.bg_secondary,
                highlightthickness=0,
            )
            bar.pack(fill="x", pady=(0, 3))
            fill_w = int(bar_w * (p.total_progress / max_total))
            if fill_w > 0:
                bar.create_rectangle(0, 0, fill_w, 5, fill=self._color_hex(p.color), outline="")

    def _redraw_board(self) -> None:
        c = self.canvas
        s = self.CELL_SIZE
        c.delete("all")
        self.token_hitboxes.clear()

        for r in range(15):
            for col in range(15):
                x0, y0 = col * s, r * s
                c.create_rectangle(
                    x0, y0, x0 + s, y0 + s,
                    fill=self.palette.board_cell,
                    outline=self.palette.border,
                )

        yards = [
            (0, 0, PlayerColor.RED),
            (0, 9, PlayerColor.GREEN),
            (9, 9, PlayerColor.YELLOW),
            (9, 0, PlayerColor.BLUE),
        ]
        for yr, yc, color in yards:
            c.create_rectangle(
                yc * s, yr * s, (yc + 6) * s, (yr + 6) * s,
                fill=self.palette.surface,
                outline=self._color_hex(color),
                width=2,
            )
            c.create_rectangle(
                (yc + 0.8) * s, (yr + 0.8) * s, (yc + 5.2) * s, (yr + 5.2) * s,
                fill=self.palette.bg,
                outline=self.palette.border,
            )
            for sy, sx in YARD_TOKEN_COORDS[color]:
                c.create_oval(
                    sx * s - 13, sy * s - 13, sx * s + 13, sy * s + 13,
                    fill=self.palette.bg_secondary,
                    outline=self._color_hex(color),
                    width=1,
                )

        start_arrows = {
            PlayerColor.RED: "►",
            PlayerColor.GREEN: "▼",
            PlayerColor.YELLOW: "◄",
            PlayerColor.BLUE: "▲",
        }
        for color, idx in START_INDICES.items():
            r, col = MAIN_TRACK_COORDS[idx]
            c.create_rectangle(
                col * s + 1, r * s + 1, (col + 1) * s - 1, (r + 1) * s - 1,
                fill=self._color_hex(color),
                outline=self.palette.bg,
                stipple="gray25",
            )
            c.create_text(
                (col + 0.5) * s,
                (r + 0.5) * s,
                text=start_arrows[color],
                fill=self.palette.text,
                font=FONTS["caption"],
            )

        for color, cells in HOME_COLUMN_COORDS.items():
            for r, col in cells:
                c.create_rectangle(
                    col * s, r * s, (col + 1) * s, (r + 1) * s,
                    fill=self._color_hex(color),
                    outline=self.palette.bg,
                    stipple="gray50",
                )

        for idx in SAFE_SQUARES:
            r, col = MAIN_TRACK_COORDS[idx]
            cx, cy = (col + 0.5) * s, (r + 0.5) * s
            c.create_rectangle(
                col * s + 2, r * s + 2, (col + 1) * s - 2, (r + 1) * s - 2,
                outline=self.palette.accent,
                width=2,
            )
            c.create_text(cx, cy, text="★", fill=self.palette.accent, font=FONTS["caption"])

        mid = 7.5 * s
        c.create_polygon(6 * s, 6 * s, 6 * s, 9 * s, mid, mid, fill=self._color_hex(PlayerColor.RED), outline=self.palette.bg)
        c.create_polygon(6 * s, 6 * s, 9 * s, 6 * s, mid, mid, fill=self._color_hex(PlayerColor.GREEN), outline=self.palette.bg)
        c.create_polygon(9 * s, 6 * s, 9 * s, 9 * s, mid, mid, fill=self._color_hex(PlayerColor.YELLOW), outline=self.palette.bg)
        c.create_polygon(6 * s, 9 * s, 9 * s, 9 * s, mid, mid, fill=self._color_hex(PlayerColor.BLUE), outline=self.palette.bg)

        legal_ids = set(self.game.get_legal_moves()) if self.game.current_roll is not None else set()
        cell_buckets: dict[tuple[float, float], list[tuple[PlayerColor, int, bool]]] = {}

        for player in self.game.players:
            for token in player.tokens:
                if token.is_in_yard:
                    r, col = YARD_TOKEN_COORDS[player.color][token.token_id]
                elif token.is_finished:
                    r, col = FINISH_COORDS[player.color]
                elif token.progress >= HOME_COLUMN_START:
                    r, col = HOME_COLUMN_COORDS[player.color][token.progress - HOME_COLUMN_START]
                    r, col = r + 0.5, col + 0.5
                else:
                    g_idx = LudoBoard.global_track_index(player.color, token.progress)
                    assert g_idx is not None
                    r, col = MAIN_TRACK_COORDS[g_idx]
                    r, col = r + 0.5, col + 0.5

                is_legal = (
                    player.color == self.game.current_player.color
                    and token.token_id in legal_ids
                    and not player.is_ai
                )
                cell_buckets.setdefault((r, col), []).append((player.color, token.token_id, is_legal))

        offsets = [(0, 0), (-7, -7), (7, -7), (-7, 7), (7, 7)]
        for (r, col), items in cell_buckets.items():
            for idx, (color, tid, is_legal) in enumerate(items):
                dx, dy = offsets[idx % len(offsets)] if len(items) > 1 else (0, 0)
                cx, cy = col * s + dx, r * s + dy
                radius = 12 if len(items) == 1 else 9
                if is_legal:
                    c.create_oval(
                        cx - radius - 4, cy - radius - 4, cx + radius + 4, cy + radius + 4,
                        outline=self.palette.text,
                        width=2,
                    )
                c.create_oval(
                    cx - radius, cy - radius, cx + radius, cy + radius,
                    fill=self._color_hex(color),
                    outline=self.palette.bg,
                    width=2,
                )
                badge_txt = (
                    f"{color.value[0]}{tid + 1}"
                    if self.settings.show_colorblind_badges
                    else str(tid + 1)
                )
                c.create_text(cx, cy, text=badge_txt, fill=self.palette.button_text, font=FONTS["badge"])
                self.token_hitboxes.append((cx, cy, radius, color, tid))

    # ------------------------------------------------------------------
    # Save / Load / History / Settings Actions
    # ------------------------------------------------------------------
    def _save_match(self) -> None:
        try:
            path = save_match_to_file(self.game, self.save_path)
            self._log("Match state saved.")
            self.status_banner.set_status(f"Saved match to {path.name}.", "success")
        except Exception as exc:
            self.status_banner.set_status(f"Save failed: {exc}", "error")

    def _restore_event_log_to_sidebar(self) -> None:
        self.log_list.delete(0, "end")
        for ev in self.game.event_log[-60:]:
            if ev.summary:
                self._log(ev.summary)

    def _load_match(self) -> None:
        try:
            loaded_game = load_match_from_file(self.save_path)
            self._cancel_ai()
            self.game = loaded_game
            self._draw_dice(self.game.current_roll)
            self._redraw_board()
            self._refresh_sidebar()
            self._restore_event_log_to_sidebar()
            self._log("Loaded saved match.")
            self.status_banner.set_status("Resumed saved match.", "success")
            self._maybe_trigger_ai()
        except Exception as exc:
            self.status_banner.set_status(f"Load failed: {exc}", "error")

    def _refresh_history_view(self) -> None:
        for item in self.history_tree.get_children():
            self.history_tree.delete(item)
        records = self.history_store.list_matches()
        for rec in records:
            seat = "AI" if rec.winner_is_ai else "Human"
            self.history_tree.insert(
                "",
                "end",
                iid=rec.match_id,
                values=(
                    rec.match_id,
                    rec.completed_at,
                    f"{rec.winner_name} ({rec.winner_color})",
                    seat,
                    rec.total_turns,
                    rec.total_captures,
                    f"{rec.duration_seconds:.1f}s",
                ),
            )
        agg = self.history_store.get_aggregate_stats()
        self.history_stats_label.configure(
            text=(
                f"Total Matches: {agg.total_matches}  |  Human Wins: {agg.human_wins}  |  "
                f"AI Wins: {agg.ai_wins}  |  Total Captures: {agg.total_captures}  |  "
                f"Avg Turns: {agg.avg_turns_per_match:.1f} (Fastest: {agg.fastest_win_turns})"
            )
        )

    def _replay_selected_match(self) -> None:
        sel = self.history_tree.selection()
        if not sel:
            self.status_banner.set_status("Select a completed match row to verify and replay.", "warning")
            return
        mid = sel[0]
        rec = next((r for r in self.history_store.list_matches() if r.match_id == mid), None)
        if rec is None:
            return
        try:
            replayed = replay_match_from_record(rec)
            self._cancel_ai()
            self.game = replayed
            self.switch_view("board")
            self._draw_dice(self.game.dice.last_value)
            self._redraw_board()
            self._refresh_sidebar()
            self._restore_event_log_to_sidebar()
            self.status_banner.set_status(
                f"Replayed {rec.match_id} ({len(rec.replay_events)} events) -> Winner: {rec.winner_name}",
                "success",
            )
        except Exception as exc:
            self.status_banner.set_status(f"Replay failed: {exc}", "error")

    def _export_selected_match_json(self) -> None:
        sel = self.history_tree.selection()
        if not sel:
            self.status_banner.set_status("Select a completed match row to export.", "warning")
            return
        mid = sel[0]
        dest = filedialog.asksaveasfilename(
            title="Export Match Record as JSON",
            defaultextension=".json",
            initialfile=f"{mid}.json",
            filetypes=[("JSON Files", "*.json")],
        )
        if not dest:
            return
        try:
            out = self.history_store.export_match_record(mid, Path(dest))
            self.status_banner.set_status(f"Exported match record to {out}.", "success")
        except Exception as exc:
            self.status_banner.set_status(f"Export failed: {exc}", "error")

    def _clear_match_history(self) -> None:
        if self.show_dialogs and not messagebox.askyesno(
            "Clear Match History", "Delete all recorded match summaries?"
        ):
            return
        removed = self.history_store.clear_history()
        self._refresh_history_view()
        self.status_banner.set_status(f"Cleared {removed} match record(s).", "warning")

    def _apply_settings(self) -> None:
        self.settings.theme_name = self.theme_var.get()
        self.settings.ai_delay_ms = int(self.delay_var.get())
        self.settings.show_move_hints = bool(self.hints_var.get())
        self.settings.show_colorblind_badges = bool(self.cb_badges_var.get())
        try:
            save_settings(self.settings, self.settings_path)
            self.palette = apply_ttk_theme(self.root, theme_name=self.settings.theme_name)
            saved_game = self.game
            self._build_ui()
            self.game = saved_game
            self._draw_dice(self.game.current_roll)
            self._redraw_board()
            self._refresh_sidebar()
            self.switch_view("settings")
            self.status_banner.set_status(
                f"Applied theme '{self.settings.theme_name}' and saved settings.",
                "success",
            )
        except OSError as exc:
            self.status_banner.set_status(f"Failed to save settings: {exc}", "error")

    def _on_close(self) -> None:
        self._cancel_ai()
        self.root.destroy()
