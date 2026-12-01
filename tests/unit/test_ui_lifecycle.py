"""Headless mock-Tkinter tests verifying LudoApp AI callback race-safety, hit-testing, and keyboard controls."""

from __future__ import annotations

import sys
import types
from pathlib import Path

from ludo_game.core.engine import HOME_FINISH, GamePhase, PlayerColor


class _DummyVar:
    def __init__(self, value=None) -> None:
        self._val = value

    def get(self):
        return self._val

    def set(self, value) -> None:
        self._val = value


class _DummyWidget:
    def __init__(self, *args, **kwargs) -> None:
        self.config_state: dict[str, object] = dict(kwargs)
        self.bindings: dict[str, object] = {}
        self.children_list: list[_DummyWidget] = []
        self._listbox_items: list[str] = []
        self._tree_items: dict[str, dict[str, object]] = {}
        self._selection: tuple[str, ...] = ()
        if args and isinstance(args[0], _DummyWidget):
            args[0].children_list.append(self)

    def pack(self, *args, **kwargs) -> None:
        pass

    def pack_forget(self, *args, **kwargs) -> None:
        pass

    def grid(self, *args, **kwargs) -> None:
        pass

    def configure(self, **kwargs) -> None:
        self.config_state.update(kwargs)

    def cget(self, key: str):
        return self.config_state.get(key, "normal")

    def bind(self, seq: str, func) -> None:
        self.bindings[seq] = func

    def destroy(self) -> None:
        self.children_list.clear()

    def winfo_children(self) -> list[_DummyWidget]:
        return list(self.children_list)

    # Canvas methods
    def delete(self, *args) -> None:
        if self._tree_items and args:
            for k in args:
                self._tree_items.pop(str(k), None)
        elif self._listbox_items and len(args) == 2:
            self._listbox_items.clear()

    def create_rectangle(self, *args, **kwargs) -> int:
        return 1

    def create_oval(self, *args, **kwargs) -> int:
        return 2

    def create_polygon(self, *args, **kwargs) -> int:
        return 3

    def create_text(self, *args, **kwargs) -> int:
        return 4

    # Listbox & Treeview methods
    def insert(self, index, text: str = "", **kwargs) -> str:
        if "values" in kwargs:
            iid = str(kwargs.get("iid", f"row_{len(self._tree_items)+1}"))
            self._tree_items[iid] = kwargs
            return iid
        self._listbox_items.insert(0, str(text))
        return "0"

    def size(self) -> int:
        return len(self._listbox_items)

    def heading(self, *args, **kwargs) -> None:
        pass

    def column(self, *args, **kwargs) -> None:
        pass

    def get_children(self) -> tuple[str, ...]:
        return tuple(self._tree_items.keys())

    def selection(self) -> tuple[str, ...]:
        return self._selection


class _DummyRoot(_DummyWidget):
    def __init__(self) -> None:
        super().__init__()
        self.scheduled_jobs: dict[str, tuple[int, object]] = {}
        self.cancelled_jobs: set[str] = set()
        self._job_counter = 0
        self.destroyed = False
        self.protocols: dict[str, object] = {}

    def title(self, _t: str) -> None:
        pass

    def minsize(self, _w: int, _h: int) -> None:
        pass

    def geometry(self, _g: str) -> None:
        pass

    def update_idletasks(self) -> None:
        pass

    def winfo_screenwidth(self) -> int:
        return 1920

    def winfo_screenheight(self) -> int:
        return 1080

    def protocol(self, name: str, cb) -> None:
        self.protocols[name] = cb

    def after(self, delay_ms: int, callback) -> str:
        self._job_counter += 1
        jid = f"after_{self._job_counter}"
        self.scheduled_jobs[jid] = (delay_ms, callback)
        return jid

    def after_cancel(self, jid: str) -> None:
        self.cancelled_jobs.add(jid)
        self.scheduled_jobs.pop(jid, None)

    def destroy(self) -> None:
        self.destroyed = True
        super().destroy()


def _install_mock_tkinter() -> None:
    if "tkinter" in sys.modules:
        return
    tk_mod = types.ModuleType("tkinter")
    tk_mod.Tk = _DummyRoot
    tk_mod.Frame = _DummyWidget
    tk_mod.Label = _DummyWidget
    tk_mod.Button = _DummyWidget
    tk_mod.Canvas = _DummyWidget
    tk_mod.Listbox = _DummyWidget
    tk_mod.Entry = _DummyWidget
    tk_mod.Checkbutton = _DummyWidget
    tk_mod.Misc = _DummyWidget
    tk_mod.Event = types.SimpleNamespace
    tk_mod.StringVar = _DummyVar
    tk_mod.IntVar = _DummyVar
    tk_mod.BooleanVar = _DummyVar

    ttk_mod = types.ModuleType("tkinter.ttk")
    ttk_mod.Combobox = _DummyWidget
    ttk_mod.Treeview = _DummyWidget
    ttk_mod.Style = lambda *_a, **_kw: types.SimpleNamespace(
        theme_use=lambda *_x: None,
        configure=lambda *_x, **_y: None,
        map=lambda *_x, **_y: None,
    )

    mb_mod = types.ModuleType("tkinter.messagebox")
    mb_mod.showinfo = lambda *_a, **_kw: None
    mb_mod.askyesno = lambda *_a, **_kw: True

    fd_mod = types.ModuleType("tkinter.filedialog")
    fd_mod.asksaveasfilename = lambda **_kw: ""
    fd_mod.askopenfilename = lambda **_kw: ""

    tk_mod.ttk = ttk_mod
    tk_mod.messagebox = mb_mod
    tk_mod.filedialog = fd_mod

    sys.modules["tkinter"] = tk_mod
    sys.modules["tkinter.ttk"] = ttk_mod
    sys.modules["tkinter.messagebox"] = mb_mod
    sys.modules["tkinter.filedialog"] = fd_mod


def test_stale_ai_callbacks_cannot_mutate_after_restart_or_new_game(tmp_path: Path) -> None:
    _install_mock_tkinter()
    from ludo_game.ui.app import LudoApp

    root = _DummyRoot()
    app = LudoApp(
        root,  # type: ignore[arg-type]
        save_path=tmp_path / "save.json",
        history_path=tmp_path / "history.json",
        settings_path=tmp_path / "settings.json",
        show_dialogs=False,
    )

    # Advance turn to AI player (Yellow) and schedule AI step
    app.game.current_player_index = 1
    app._maybe_trigger_ai()
    assert app.ai_job is not None
    stale_job_id = app.ai_job
    _, stale_callback = root.scheduled_jobs[stale_job_id]

    # User clicks Restart before the AI timer fires
    app._restart_game()
    assert stale_job_id in root.cancelled_jobs
    assert app.game.current_player.color == PlayerColor.RED
    assert app.game.turn_counter == 0

    # Even if Tkinter fired the stale callback late, generation guard must ignore it
    stale_callback()
    assert app.game.current_player.color == PlayerColor.RED
    assert app.game.turn_counter == 0


def test_board_click_hit_testing_stacked_tokens_and_unavailable_feedback(tmp_path: Path) -> None:
    _install_mock_tkinter()
    from ludo_game.ui.app import LudoApp

    root = _DummyRoot()
    app = LudoApp(
        root,  # type: ignore[arg-type]
        save_path=tmp_path / "save2.json",
        history_path=tmp_path / "history2.json",
        settings_path=tmp_path / "settings2.json",
        show_dialogs=False,
    )

    # Put two Red tokens stacked on progress 5, leave token 2 in yard
    red = app.game.players[0]
    red.tokens[0].progress = 5
    red.tokens[1].progress = 5
    app.game.roll_dice(forced_value=3)
    app._redraw_board()
    app._refresh_sidebar()

    # Clicking yard token #3 (which cannot move on a 3) shows clear explanation without moving
    yard_hitbox = next(hb for hb in app.token_hitboxes if hb[3] == PlayerColor.RED and hb[4] == 2)
    app._on_board_click(types.SimpleNamespace(x=yard_hitbox[0], y=yard_hitbox[1]))  # type: ignore[arg-type]
    assert "requires a 6" in app.status_banner.message
    assert app.game.current_roll == 3

    # Clicking stacked legal token #2 (tid=1) moves it cleanly to progress 8
    legal_hitbox = next(hb for hb in app.token_hitboxes if hb[3] == PlayerColor.RED and hb[4] == 1)
    app._on_board_motion(types.SimpleNamespace(x=legal_hitbox[0], y=legal_hitbox[1]))  # type: ignore[arg-type]
    assert app.canvas.cget("cursor") == "hand2"
    app._on_board_click(types.SimpleNamespace(x=legal_hitbox[0], y=legal_hitbox[1]))  # type: ignore[arg-type]
    assert red.tokens[1].progress == 8

    # Shortcuts are blocked when not on the board view or when typing in the seed Entry widget
    app.switch_view("setup")
    assert app._shortcut_allowed(types.SimpleNamespace(widget=root)) is False  # type: ignore[arg-type]
    app.switch_view("board")
    assert app._shortcut_allowed(types.SimpleNamespace(widget=app.seed_entry)) is False  # type: ignore[arg-type]
    assert app._shortcut_allowed(types.SimpleNamespace(widget=root)) is True  # type: ignore[arg-type]

    # Test game-over lock and clean close
    for tid in range(4):
        red.tokens[tid].progress = HOME_FINISH
    app.game.winner = PlayerColor.RED
    app._refresh_sidebar()
    assert app.game.phase == GamePhase.GAME_OVER
    assert app.roll_btn.cget("state") == "disabled"

    app._on_close()
    assert root.destroyed is True
    assert len(root.scheduled_jobs) == 0
