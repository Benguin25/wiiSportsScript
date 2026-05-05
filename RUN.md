# Flappy Bird Auto-Player

Watches your browser window with OpenCV — finds the yellow bird and green pipes, then presses **Space** to flap at the right moment.

---

## Requirements

- Python 3.10+
- `xdotool` (auto-detects your browser window)

```bash
sudo apt install xdotool       # Debian/Ubuntu
sudo pacman -S xdotool         # Arch
sudo dnf install xdotool       # Fedora
```

---

## Setup

```bash
pip install -r requirements.txt
```

---

## Running

1. Open a **browser-based Flappy Bird clone** and navigate to the game
2. Open a terminal and run the bot
3. **Click the game window** to make sure it's focused
4. Start the game (press Space once manually) — the bot takes over from there

```bash
python bot.py
```

The bot prints a line every time it flaps so you can see it working.

---

## Modes

### Debug mode — see what the bot sees
```bash
python bot.py --debug
```
Opens a second window with the CV overlay:
- **Yellow circle** = detected bird
- **Green horizontal line** = gap center between pipes

Use this to confirm detection is working before going live.

### Calibrate mode — overlay without any key presses
```bash
python bot.py --calibrate
```
Same overlay, but the bot never actually presses Space. Prints "Would flap" messages so you can see the decision logic without it interfering with your game.

**Ctrl+C** stops the bot in any mode.

---

## Tuning

Edit the constants near the top of `bot.py`:

| Constant | Default | What it does |
|---|---|---|
| `FLAP_THRESHOLD` | `15` | Pixels below gap center before flapping. Lower = flaps sooner/more aggressively. |
| `FLAP_COOLDOWN` | `0.13` | Min seconds between flaps. Raise if you see double-flaps. |
| `PIPE_MIN_AREA` | `1200` | Minimum contour area to count as a pipe. Raise if random stuff is being detected as pipes. |

**If the bird isn't detected:** run `--debug` and check if the yellow circle appears. If not, your clone's bird might be a different shade — adjust `BIRD_HSV_LOWER/UPPER` in the script. The H channel is hue (0–180 in OpenCV), S is saturation, V is brightness.

**If pipes aren't detected:** similarly check `PIPE_HSV_LOWER/UPPER`. Most green Flappy Bird pipes fall in H=35–90.

---

## Troubleshooting

**Bot doesn't find browser window**
The script tries Chrome, Chromium, Brave, and Firefox via xdotool. If yours isn't matched, check your window class:
```bash
xdotool search --name "" | xargs -I{} xdotool getwindowclassname {} 2>/dev/null | sort -u
```
Then add the class name to `BROWSER_CLASSES` in `bot.py`.

As a fallback, the bot captures the full 1920×1080 screen — this works if your browser is maximized.

**Space presses not registering**
The game window must be **focused** (clicked). Click the game tab in your browser before the bot starts flapping. On some Linux setups with Wayland you may need to run under XWayland.
