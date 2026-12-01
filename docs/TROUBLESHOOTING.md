# Troubleshooting Guide — Ludo Royale (`ludo-game-python`)

### `ModuleNotFoundError: No module named 'tkinter'`
- **Ubuntu / Debian**: `sudo apt update && sudo apt install -y python3-tk`
- **Fedora**: `sudo dnf install -y python3-tkinter`
- **Windows / macOS**: Re-run the official Python installer and ensure **tcl/tk and IDLE** is checked.

### Recovering from a Corrupted Save File
- If `data/saved_match.json` is manually edited or corrupted, `LudoApp` displays a clear validation message in the status banner without crashing. You can restore the automatically preserved previous valid save by copying `data/saved_match.json.bak` over `data/saved_match.json`.

### Windows PowerShell Execution Policy
- Run `Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` if `.venv\Scripts\Activate.ps1` is blocked.
