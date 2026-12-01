# Development & Packaging Guide — Ludo Royale (`ludo-game-python`)

**Creator & Maintainer**: Akshay Budarapu ([https://github.com/Akshay-Budarapu](https://github.com/Akshay-Budarapu))

## Local Setup
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
```

## Reproducible Release Packaging
```bash
python scripts/package.py
```
Generates `output/ludo-game-python.zip` containing a clean `ludo-game-python/` root directory while excluding `__pycache__`, `.venv`, `.pytest_cache`, `.ruff_cache`, `data/*.json`, and temporary files.
