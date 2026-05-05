#!/usr/bin/env python3
"""
Wii Sports Home Run Derby - Auto-Swing Bot

Captures the Dolphin window, tracks the baseball with OpenCV,
and presses W when the ball enters the swing zone.

Usage:
    python bot.py              # normal mode
    python bot.py --debug      # shows live CV overlay window
    python bot.py --calibrate  # debug mode, no key presses (for tuning)
"""

import sys
import time
import subprocess

import cv2
import numpy as np
import mss
from pynput.keyboard import Controller

# ---------------------------------------------------------------------------
# Config — tweak these to tune timing and detection
# ---------------------------------------------------------------------------

SWING_KEY = "w"

# How many seconds to wait before allowing another swing (pitch interval)
SWING_COOLDOWN = 2.8

# Swing zone: when the ball's X position (as a fraction of the capture width)
# drops below this value, the bot swings. Lower = swing later (closer to batter).
# Tune this first — see --calibrate mode.
SWING_X_FRACTION = 0.38

# Capture sub-region inside the Dolphin window (fractions of window size).
# The ball travels through the middle band of the screen.
CAP_X_START = 0.10
CAP_X_END   = 0.90
CAP_Y_START = 0.28
CAP_Y_END   = 0.72

# Ball color mask (HSV). The baseball is white/cream.
# Widen the S range if lighting makes it more grey.
BALL_HSV_LOWER = np.array([0,   0, 170], dtype=np.uint8)
BALL_HSV_UPPER = np.array([180, 55, 255], dtype=np.uint8)

# Ball size limits in pixels (within the capture region).
# Increase MAX_RADIUS if the ball looks huge at close range.
BALL_MIN_RADIUS = 7
BALL_MAX_RADIUS = 38

# Minimum number of consecutive frames the ball must move left before we
# consider it a real pitch (filters out false positives).
MIN_TRACKING_FRAMES = 2

# ---------------------------------------------------------------------------
# Internals
# ---------------------------------------------------------------------------

DEBUG    = "--debug"    in sys.argv
CALIBRATE = "--calibrate" in sys.argv

keyboard = Controller()


def find_dolphin_window() -> dict | None:
    """Return mss-style monitor dict for the Dolphin window via xdotool."""
    try:
        raw = subprocess.check_output(
            ["xdotool", "search", "--class", "dolphin-emu"],
            stderr=subprocess.DEVNULL,
        ).decode().strip()

        if not raw:
            # Fallback: search by window name
            raw = subprocess.check_output(
                ["xdotool", "search", "--name", "Dolphin"],
                stderr=subprocess.DEVNULL,
            ).decode().strip()

        wid = raw.split("\n")[0]

        geo = subprocess.check_output(
            ["xdotool", "getwindowgeometry", "--shell", wid],
            stderr=subprocess.DEVNULL,
        ).decode()

        info: dict[str, int] = {}
        for line in geo.strip().split("\n"):
            k, v = line.split("=")
            info[k] = int(v)

        return {
            "left":   info["X"],
            "top":    info["Y"],
            "width":  info["WIDTH"],
            "height": info["HEIGHT"],
        }
    except Exception as exc:
        print(f"[warn] xdotool window search failed: {exc}")
        return None


def build_capture_region(win: dict) -> dict:
    """Compute the sub-region of the Dolphin window to capture."""
    left   = win["left"]   + int(win["width"]  * CAP_X_START)
    top    = win["top"]    + int(win["height"] * CAP_Y_START)
    width  = int(win["width"]  * (CAP_X_END - CAP_X_START))
    height = int(win["height"] * (CAP_Y_END - CAP_Y_START))
    return {"left": left, "top": top, "width": width, "height": height}


def detect_ball(frame: np.ndarray) -> tuple[int, int, int] | None:
    """
    Find the baseball in a BGR frame.
    Returns (x, y, radius) of the best candidate, or None.
    """
    hsv  = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, BALL_HSV_LOWER, BALL_HSV_UPPER)

    # Remove noise, fill small gaps
    k    = np.ones((3, 3), np.uint8)
    mask = cv2.erode(mask, k, iterations=1)
    mask = cv2.dilate(mask, k, iterations=2)

    circles = cv2.HoughCircles(
        mask,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=40,
        param1=50,
        param2=12,
        minRadius=BALL_MIN_RADIUS,
        maxRadius=BALL_MAX_RADIUS,
    )

    if circles is None:
        return None

    circles = np.uint16(np.around(circles[0]))

    # Filter: ignore circles too close to the left edge (batter body)
    # and prefer the one that's rightmost (newest ball position)
    valid = [c for c in circles if c[0] > 30]
    if not valid:
        return None

    best = max(valid, key=lambda c: c[0])  # rightmost = freshest position
    return (int(best[0]), int(best[1]), int(best[2]))


def do_swing() -> None:
    keyboard.press(SWING_KEY)
    time.sleep(0.06)
    keyboard.release(SWING_KEY)


def main() -> None:
    mode = "CALIBRATE (no swings)" if CALIBRATE else "NORMAL"
    print(f"[*] Wii Sports HR Derby Bot — mode: {mode}")
    print("[*] Searching for Dolphin window...")

    win = find_dolphin_window()
    if win is None:
        # Manual fallback: assume full screen
        print("[warn] Dolphin window not found. Using full 1920x1080 screen.")
        print("[warn] If Dolphin is not fullscreen, edit 'win' manually in the script.")
        win = {"left": 0, "top": 0, "width": 1920, "height": 1080}
    else:
        print(f"[*] Dolphin window: {win}")

    region   = build_capture_region(win)
    swing_x  = int(region["width"] * SWING_X_FRACTION)

    print(f"[*] Capture region: {region}")
    print(f"[*] Swing trigger: ball x < {swing_x}px  ({SWING_X_FRACTION:.0%} of capture width)")
    print("[*] Running — focus Dolphin, then let pitches come. Ctrl+C to stop.\n")

    last_swing    = 0.0
    last_ball_x: int | None = None
    tracking_frames = 0  # consecutive frames where ball moves left

    with mss.mss() as sct:
        while True:
            raw   = sct.grab(region)
            frame = cv2.cvtColor(np.array(raw), cv2.COLOR_BGRA2BGR)
            ball  = detect_ball(frame)
            now   = time.time()

            if ball is not None:
                bx, by, br = ball

                moving_left = last_ball_x is not None and bx < last_ball_x
                if moving_left:
                    tracking_frames += 1
                else:
                    tracking_frames = 0

                last_ball_x = bx

                if CALIBRATE or DEBUG:
                    vis = frame.copy()
                    cv2.circle(vis, (bx, by), br, (0, 255, 0), 2)
                    cv2.circle(vis, (bx, by), 2,  (0, 255, 0), 3)
                    cv2.line(vis, (swing_x, 0), (swing_x, region["height"]), (0, 0, 255), 2)
                    label = f"ball x={bx} frames={tracking_frames}"
                    cv2.putText(vis, label, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    cv2.imshow("HR Bot Debug", vis)
                    cv2.waitKey(1)

                cooldown_ok = (now - last_swing) > SWING_COOLDOWN
                confirmed   = tracking_frames >= MIN_TRACKING_FRAMES

                if bx < swing_x and moving_left and cooldown_ok and confirmed:
                    if CALIBRATE:
                        print(f"[calibrate] Would swing here — ball x={bx}, y={by}, r={br}")
                    else:
                        print(f"[swing] Ball at x={bx} — pressing {SWING_KEY!r}")
                        do_swing()
                    last_swing      = now
                    tracking_frames = 0
                    last_ball_x     = None

            else:
                tracking_frames = 0
                last_ball_x     = None

                if (CALIBRATE or DEBUG) and cv2.getWindowProperty("HR Bot Debug", cv2.WND_PROP_VISIBLE) >= 1:
                    vis = frame.copy()
                    cv2.line(vis, (swing_x, 0), (swing_x, region["height"]), (0, 0, 255), 2)
                    cv2.putText(vis, "no ball", (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)
                    cv2.imshow("HR Bot Debug", vis)
                    cv2.waitKey(1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n[*] Stopped.")
        cv2.destroyAllWindows()
