# Security Policy — Ludo Royale (`ludo-game-python`)

## Supported Versions

| Version | Supported |
| :--- | :--- |
| `2.0.0` | Yes |
| `1.0.0` | Upgrade to `2.0.0` recommended |

## Security Safeguards

- **Untrusted JSON Deserialization Hardening**: `load_match_from_file()` enforces a 1 MiB file size limit (`MAX_SAVE_FILE_BYTES`), rejects empty/truncated files, and validates schema versions, enums, player counts (`2..4`), unique colors, exact 4-token arrays (`-1..56`), turn indices, dice roll bounds (`1..6`), and legal-move consistency before instantiating a game state. No `pickle` or arbitrary code execution deserializers are ever used.
- **Atomic File Replacement & Backups**: Saves, match history, and user settings write to sibling temporary files via `tempfile.mkstemp()` and execute atomic `Path.replace()`, preserving `.bak` copies of valid saves.
- **100% Offline Execution**: Zero network sockets, telemetry, or external asset fetches.

## Reporting a Vulnerability

Report security issues privately via GitHub Security Advisories on `https://github.com/Akshay-Budarapu/ludo-game-python` or contact the creator and maintainer (**Akshay Budarapu**, `https://github.com/Akshay-Budarapu`).
