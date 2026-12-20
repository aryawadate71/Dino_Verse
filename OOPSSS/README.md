# Dino Stages v5 — C++ core + Python front end

| File | Language | Role |
|---|---|---|
| `dino_core.cpp` | **C++17** | All game logic: player physics for the 3 stages, obstacle spawning, difficulty/speed ramp, scoring, collisions, high-score file |
| `dino_stages.py` | Python (pygame) | Window, input, parallax scenery, drawing |
| `setup.py` | Python | Builds `dino_core.cpp` into an importable module (pybind11) |

## Build & run

```bash
pip install pygame pybind11 setuptools
python setup.py build_ext --inplace     # needs a C++17 compiler (g++/clang/MSVC)
python dino_stages.py
```

Controls: SPACE / UP = jump / flap / swim up, DOWN = fall faster / dive, ESC = quit.

## Notes
- Stage cycle (every 800 points): Running -> Flying -> Swimming -> repeat.
- The high score is stored in `dino_highscore.json` next to the script (same format as the original).
- Tuning constants (speeds, gravity, spawn rates) live at the top of / inside `dino_core.cpp`; rabbit colours and visuals are in `dino_stages.py`. Rebuild after editing the C++.
- `core.Game(path, seed)` accepts an optional seed for reproducible runs/tests.
