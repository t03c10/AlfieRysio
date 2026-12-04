# Desktop Cats AlfieRysio

Two pixel cats (brown tabby & silver tabby) living on your Windows desktop.

## Run
1. Install Python 3.10+ from python.org (tick "Add python.exe to PATH").
2. Double-click `run.bat`  (or `pip install PySide6` then `pythonw main.py`).

Quit: tray icon -> Quit, or right-click a cat -> Quit.
Optional: `build_exe.bat` makes a standalone `DesktopCats.exe`.
To start with Windows, put a shortcut to `run.bat` (or the exe) in `shell:startup`.

## What they do
- Walk, run, sit, sleep (zZz), stretch, play, jump and blink on their own - they roam the
  top edge of your taskbar, and hop over each other if one is in the way.
- Chase your mouse cursor when you move it quickly (pounce if it's high up, swat when it's close).
- Interact with each other: visit, play, sit together, nap side by side, and play tag.
- **Click** a cat: hearts + a happy hop. Click 4x fast: zoomies.
- **Drag** a cat to pick it up, let go to throw/drop it.
- **Right-click** a cat or use the tray icon: chase on/off, call the cats, nap time, size.
- Always on top, transparent, no taskbar button, never steals focus, only the cats' pixels are
  clickable (everything else passes through), and they hide while a full-screen app/game is active.

## Files
- `extract_sprites.py` - cuts `spritesheet.jpg` into transparent frames in `sprites/` (+ `anims.py` says which frames form each animation)
  (already run; re-run if you change the sheet).
- `behavior.py` - the cats' brains and physics. `main.py` - windows, tray, rendering.
