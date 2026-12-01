# User Guide — Ludo Royale (`ludo-game-python`)

## 1. Playing a Match in Board Arena
- Launch `python main.py`.
- Press `Space` or `R` (or click **Roll Dice**) on your turn.
- If a single token can legally move, it advances automatically. If multiple tokens are legal, white rings highlight them on the board and the `#1`–`#4` buttons enable—click the token on the board or press `1`–`4` on your keyboard.
- If you click an unavailable token, the bottom status banner explains why that token cannot move (e.g., needs a 6 to exit the yard, or needs an exact roll to enter Home).

## 2. Customizing Rules & AI Difficulty
- Open **2. Match Setup & Rules** to choose between `beginner`, `standard`, and `advanced` AI opponents, enable **Friendly Double-Token Blockades**, or enter an integer **RNG Seed** for reproducible matches.

## 3. Saving, Loading & Replaying Matches
- Press `Ctrl + S` or click **Save Match** during any turn (including after rolling the die before moving a token) to save to `data/saved_match.json`.
- Press `Ctrl + L` or click **Load Match** to resume.
- Open **3. Match History & Replay** to inspect completed matches, view lifetime win/capture statistics, deterministically replay any completed match, or export a match record to JSON.
