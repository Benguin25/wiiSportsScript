# Wii Sports Home Run Derby Bot

Watches your Dolphin window with OpenCV and presses **W** to swing when the baseball enters the hit zone.

---

## Requirements

- Python 3.10+
- `xdotool` (for auto-detecting the Dolphin window)
- Dolphin running at **1920×1080 windowed**
- W key mapped to Wiimote shake/swing in Dolphin's controller settings

Install `xdotool` if you don't have it:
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

## Dolphin Key Mapping

In Dolphin → Controllers → Wiimote 1 → Configure:

- Find **Shake** (or **Shake X / Shake Y / Shake Z**) and bind it to **W**
- This simulates the Wiimote swing motion

---

## Running

### Normal mode
```bash
python bot.py
```
Focus the Dolphin window, start a Home Run Derby game, and let pitches come. The bot will press W automatically.

### Debug mode (shows live CV overlay)
```bash
python bot.py --debug
```
Opens a second window showing what the bot sees: the detected ball (green circle) and the swing trigger line (red vertical line).

### Calibrate mode (no key presses)
```bash
python bot.py --calibrate
```
Same as debug, but **never actually presses W**. Use this to find the right `SWING_X_FRACTION` value before going live.

Stop the bot anytime with **Ctrl+C**.

---

## Tuning (if you're not getting home runs)

Open `bot.py` and adjust the constants near the top:

| Constant | Default | Effect |
|---|---|---|
| `SWING_X_FRACTION` | `0.38` | Lower = swing later (closer to batter). Raise = swing earlier. |
| `SWING_COOLDOWN` | `2.8` | Seconds between allowed swings. Raise if double-swinging. |
| `BALL_MIN_RADIUS` | `7` | Raise if detecting too many false balls. |
| `BALL_HSV_LOWER/UPPER` | white range | Expand S range if the ball isn't being detected. |

**Recommended calibration workflow:**
1. Run `python bot.py --calibrate`
2. Watch the green circle — confirm it's tracking the ball correctly
3. Note the `ball x=` value printed when the ball is at the ideal swing point
4. Convert that to a fraction: `x / capture_width` and set as `SWING_X_FRACTION`
5. Switch to normal mode and test

---

## Troubleshooting

**Bot doesn't find the Dolphin window**
- Make sure Dolphin is open before starting the bot
- Try renaming the xdotool search: edit `find_dolphin_window()` and change the `--name` search string to match your Dolphin window title exactly (check with `xdotool search --name Dolphin`)
- As a fallback the bot uses full 1920×1080 screen capture — this works if Dolphin is at position (0, 0)

**Ball not being detected (green circle never appears in debug)**
- Run `--debug` and look at the overlay to see what the bot captures
- The ball is white — if the in-game lighting makes it look grey/yellow, widen the HSV range by lowering `BALL_HSV_LOWER[2]` (brightness floor) or raising `BALL_HSV_UPPER[1]` (saturation ceiling)

**Bot swings but misses / gets foul balls**
- Adjust `SWING_X_FRACTION`: lower values swing later, higher values swing earlier
- Home runs typically hit when the ball is roughly 35–40% from the left of the capture area

**W key press not registering in Dolphin**
- Dolphin must be the focused window when the bot runs
- Click on Dolphin to focus it before pitches come
- On some Linux setups `pynput` needs X11 access — run from a terminal, not SSH
