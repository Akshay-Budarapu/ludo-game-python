# Installation Guide — Ludo Royale (`ludo-game-python`)

## Requirements
- **Python**: 3.11 or newer (`3.11`, `3.12` tested)
- **OS**: Windows 10/11, macOS 12+, or Linux (Ubuntu 22.04+, Debian 12+, Fedora 38+)
- **GUI**: Tkinter (bundled on Windows/macOS; install `python3-tk` on Linux)

## Windows (PowerShell)
```powershell
git clone https://github.com/Akshay-Budarapu/ludo-game-python.git
cd ludo-game-python
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
python scripts/setup.py
python main.py
```

## Linux / macOS
```bash
sudo apt update && sudo apt install -y python3-tk  # Ubuntu/Debian
git clone https://github.com/Akshay-Budarapu/ludo-game-python.git
cd ludo-game-python
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python scripts/setup.py
python main.py
```
