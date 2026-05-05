#!/usr/bin/env python3
"""
Flappy Bird Auto-Player

Captures the browser window, finds the bird (yellow) and pipes (green)
with OpenCV, then presses Space to flap when the bird drops below the gap.

Usage:
    python bot.py              # normal mode
    python bot.py --debug      # live CV overlay window
    python bot.py --calibrate  # debug overlay, no key presses
"""

import sys
import time
import subprocess

import cv2
import numpy as np
import mss
from pynput.keyboard import Key, Controller

# ---------------------------------------------------------------------------
# Config — tune these if detection is off
# ---------------------------------------------------------------------------

# Time between allowed flaps (seconds). Too low = Flappy Bird ignores input.
FLAP_COOLDOWN = 0.13

# If bird_y is more than this many pixels BELOW gap center → flap.
# Lower = bot flaps more aggressively. Raise if bird oscillates up and down.
FLAP_THRESHOLD = 15

# Minimum contour area (px²) to count as a pipe. Filters out small noise.
PIPE_MIN_AREA = 1200

# Bird color (HSV) — yellow / orange-yellow
BIRD_HSV_LOWER = np.array([15,  100, 150], dtype=np.uint8)
BIRD_HSV_UPPER = np.array([40,  255, 255], dtype=np.uint8)

# Pipe color (HSV) — green (covers most Flappy Bird clone shades)
PIPE_HSV_LOWER = np.array([35,  60,  30],  dtype=np.uint8)
PIPE_HSV_UPPER = np.array([90,  255, 220], dtype=np.uint8)

# ---------------------------------------------------------------------------

DEBUG     = "--debug"     in sys.argv
CALIBRATE = "--calibrate" in sys.argv

keyboard = Controller()


# ---------------------------------------------------------------------------
# Window detection
# ---------------------------------------------------------------------------

BROWSER_CLASSES = [
    "Google-chrome", "Chromium", "chromium-browser",
    "Brave-browser", "firefox", "Firefox",
]

def find_browser_window() -> dict | None:
    for cls in BROWSER_CLASSES:
        try:
            raw = subprocess.check_output(
                ["xdotool", "search", "--class", cls],
                stderr=subprocess.DEVNULL,
            ).decode().strip()
            if not raw:
                continue
            wid = raw.split("\n")[0]
            geo = subprocess.check_output(
                ["xdotool", "getwindowgeometry", "--shell", wid],
                stderr=subprocess.DEVNULL,
            ).decode()
            info: dict[str, int] = {}
            for line in geo.strip().split("\n"):
                k, v = line.split("=")
                info[k] = int(v)
            print(f"[*] Found browser: {cls} (xdotool id={wid})")
            return {
                "left": info["X"], "top": info["Y"],
                "width": info["WIDTH"], "height": info["HEIGHT"],
            }
        except Exception:
            continue
    return None


# ---------------------------------------------------------------------------
# CV helpers
# ---------------------------------------------------------------------------

def find_bird(frame: np.ndarray) -> tuple[int, int] | None:
    """Return (bird_x, bird_y) center, or None."""
    hsv  = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, BIRD_HSV_LOWER, BIRD_HSV_UPPER)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    best = max(contours, key=cv2.contourArea)
    if cv2.contourArea(best) < 80:   # too small → noise
        return None

    x, y, w, h = cv2.boundingRect(best)
    return (x + w // 2, y + h // 2)


def find_gap(frame: np.ndarray, bird_x: int) -> tuple[int, int] | None:
    """
    Return (gap_center_y, pipe_center_x) for the next pipe pair ahead of the
    bird, or None if no valid pair is found.
    """
    hsv  = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, PIPE_HSV_LOWER, PIPE_HSV_UPPER)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    pipes = []
    for c in contours:
        if cv2.contourArea(c) < PIPE_MIN_AREA:
            continue
        x, y, w, h = cv2.boundingRect(c)
        cx = x + w // 2
        if cx > bird_x:                    # only pipes ahead of bird
            pipes.append((cx, x, y, w, h))

    if len(pipes) < 2:
        return None

    # Find the x of the nearest upcoming pipe column
    nearest_x = min(p[0] for p in pipes)

    # Grab both pipes in that column (allow ±80px horizontal tolerance)
    pair = [p for p in pipes if abs(p[0] - nearest_x) < 80]
    if len(pair) < 2:
        return None

    # Sort by y: index 0 = top pipe, index 1 = bottom pipe
    pair.sort(key=lambda p: p[2])

    top_bottom = pair[0][2] + pair[0][4]   # y + h of top pipe → bottom edge
    bot_top    = pair[1][2]                 # y of bottom pipe → top edge

    if bot_top <= top_bottom:              # pipes overlap — bad detection
        return None

    gap_center_y = (top_bottom + bot_top) // 2
    return (gap_center_y, nearest_x)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

def do_flap() -> None:
    keyboard.press(Key.space)
    time.sleep(0.05)
    keyboard.release(Key.space)


def main() -> None:
    mode = "CALIBRATE (no flaps)" if CALIBRATE else "NORMAL"
    print(f"[*] Flappy Bird Bot — {mode}")
    print("[*] Searching for browser window...")

    win = find_browser_window()
    if win is None:
        print("[warn] Browser not found — falling back to full 1920×1080 screen.")
        print("[warn] If the game is in a window, set win manually in the script.")
        win = {"left": 0, "top": 0, "width": 1920, "height": 1080}
    else:
        print(f"[*] Window: {win}")

    print("[*] Click the game to focus it, then start playing. Ctrl+C to stop.\n")

    last_flap = 0.0

    with mss.mss() as sct:
        while True:
            raw   = sct.grab(win)
            frame = cv2.cvtColor(np.array(raw), cv2.COLOR_BGRA2BGR)
            now   = time.time()

            bird = find_bird(frame)

            if bird is None:
                if DEBUG or CALIBRATE:
                    cv2.imshow("Flappy Bot", frame)
                    cv2.waitKey(1)
                continue

            bird_x, bird_y = bird
            gap = find_gap(frame, bird_x)

            if DEBUG or CALIBRATE:
                vis = frame.copy()
                cv2.circle(vis, (bird_x, bird_y), 10, (0, 220, 255), 2)
                if gap is not None:
                    gap_y, pipe_x = gap
                    cv2.line(vis, (pipe_x - 40, gap_y), (pipe_x + 40, gap_y), (0, 255, 0), 2)
                    diff = bird_y - gap_y
                    cv2.putText(
                        vis,
                        f"bird=({bird_x},{bird_y})  gap_y={gap_y}  diff={diff:+d}",
                        (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2,
                    )
                else:
                    cv2.putText(vis, "no gap found", (10, 28),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2)
                cv2.imshow("Flappy Bot", vis)
                cv2.waitKey(1)

            if gap is None:
                continue

            gap_y, _ = gap
            too_low      = bird_y > gap_y + FLAP_THRESHOLD
            cooldown_ok  = (now - last_flap) > FLAP_COOLDOWN

            if too_low and cooldown_ok:
                if CALIBRATE:
                    print(f"[calibrate] Would flap — bird_y={bird_y} gap_y={gap_y} diff={bird_y - gap_y:+d}")
                else:
                    print(f"[flap] bird_y={bird_y} gap_y={gap_y} diff={bird_y - gap_y:+d}")
                    do_flap()
                last_flap = now


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[*] Stopped.")
        cv2.destroyAllWindows()
