#!/usr/bin/env python3
"""Sheridan Community Board -- Red Line timers + animations on one 64x32 panel.

Half the time it shows two red blocks: next train to HOWARD (top) and to 95TH (bottom),
counting down live between polls. The other half it plays a rotating fun animation.

Env:
  CTA_API_KEY   required
  CTA_MAPID     parent station id (default 40080 = Sheridan), or
  CTA_STPID     platform stop ids, comma-separated
  FONT_DIR      BDF font folder (default: ~/rpi-rgb-led-matrix/fonts)

Usage:
  python3 trainboard.py --dry-run     # print next trains each way (works on a laptop)
  sudo .venv/bin/python trainboard.py # drive the panel
"""

import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime

import animations

API = "https://lapi.transitchicago.com/api/1.0/ttarrivals.aspx"
POLL_SECONDS = 30
STALE_SECONDS = 180  # show "--" if we haven't heard from CTA in this long
TIMER_SECONDS = 20
ANIM_SECONDS = int(animations.DURATION)
FPS = 30

# (label, platform stop id, Train Tracker direction code) -- Sheridan, Red Line
DIRECTIONS = (("HOWARD", "30016", "1"), ("95TH", "30017", "5"))

BLOCK_RED = (198, 12, 48)
WHITE = (255, 255, 255)
RED = (255, 0, 0)
AMBER = (255, 150, 0)


def load_env_file(path=".env"):
    """Minimal .env loader so the key can live next to the script."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), path)
    if os.path.exists(here):
        for line in open(here):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


# --- CTA Train Tracker ---------------------------------------------------------


def build_query():
    params = {"key": os.environ["CTA_API_KEY"], "outputType": "JSON", "max": "12"}
    if os.environ.get("CTA_STPID"):
        stops = [s.strip() for s in os.environ["CTA_STPID"].split(",") if s.strip()]
        return urllib.parse.urlencode(params) + "".join(f"&stpid={s}" for s in stops)
    params["mapid"] = os.environ["CTA_MAPID"]
    return urllib.parse.urlencode(params)


def fetch_arrivals():
    with urllib.request.urlopen(f"{API}?{build_query()}", timeout=10) as r:
        return parse_response(json.load(r))


def parse_response(payload):
    data = payload["ctatt"]
    if data.get("errCd") != "0":
        raise RuntimeError(f"CTA error {data.get('errCd')}: {data.get('errNm')}")
    # Time against CTA's own timestamp so the Pi's clock/timezone don't matter.
    now = datetime.fromisoformat(data["tmst"])
    rows = []
    for e in data.get("eta", []):
        eta_s = int((datetime.fromisoformat(e["arrT"]) - now).total_seconds())
        rows.append(
            {
                "rt": e["rt"],
                "dest": e["destNm"],
                "stpid": e.get("stpId"),
                "trdr": e.get("trDr"),
                "eta_s": max(eta_s, 0),
                "mins": max(eta_s // 60, 0),
                "approaching": e["isApp"] == "1",
                "due": e["isApp"] == "1" or eta_s < 120,
                "delayed": e["isDly"] == "1",
                "sched": e["isSch"] == "1",
                "station": e["staNm"],
            }
        )
    rows.sort(key=lambda r: r["eta_s"])
    return rows


def next_by_direction(rows):
    """Soonest train each way, keyed by label in DIRECTIONS order (None if none)."""
    return {
        label: next((r for r in rows if r["stpid"] == stpid or r["trdr"] == trdr), None)
        for label, stpid, trdr in DIRECTIONS
    }


def minutes_label(row, elapsed=0.0, blink_on=True):
    """Text for the right side of a block. `elapsed` = seconds since the poll."""
    if row is None:
        return "--"
    if row["delayed"]:
        return "DLY"
    remaining = row["eta_s"] - elapsed
    if row["approaching"] or remaining <= 60:
        return "DUE" if blink_on else ""
    return f"{int(remaining // 60)}m"


def schedule(t, n_anims):
    """What to show `t` seconds after start: ('timers', None, t_in) or ('anim', i, t_in)."""
    cycle = TIMER_SECONDS + ANIM_SECONDS
    k, phase = divmod(t, cycle)
    if phase < TIMER_SECONDS:
        return ("timers", None, phase)
    return ("anim", int(k) % n_anims, phase - TIMER_SECONDS)


class Poller(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.rows, self.error, self.updated = [], None, 0.0

    def run(self):
        while True:
            try:
                self.rows, self.error, self.updated = fetch_arrivals(), None, time.time()
            except Exception as ex:  # keep last good data; it goes "--" once stale
                self.error = str(ex)
                print("poll failed:", ex, file=sys.stderr)
            time.sleep(POLL_SECONDS)


# --- Rendering -----------------------------------------------------------------


def draw_timers(canvas, graphics, font, poller):
    """Two red blocks (rows 0-14, 17-31) with white destination + minutes."""
    elapsed = time.time() - poller.updated
    rows = poller.rows if poller.updated and elapsed < STALE_SECONDS else []
    nxt = next_by_direction(rows)
    blink_on = int(time.time() * 2) % 2 == 0
    white = graphics.Color(*WHITE)

    canvas.Fill(*BLOCK_RED)
    for x in range(64):
        canvas.SetPixel(x, 15, 0, 0, 0)
        canvas.SetPixel(x, 16, 0, 0, 0)
    for (label, _, _), base in zip(DIRECTIONS, (11, 28)):
        graphics.DrawText(canvas, font, 2, base, white, label)
        text = minutes_label(nxt[label], elapsed, blink_on)
        graphics.DrawText(canvas, font, 62 - 6 * len(text), base, white, text)


def dry_run():
    rows = fetch_arrivals()
    for label, row in next_by_direction(rows).items():
        print(f"{label:<7} {minutes_label(row)}")


def run_matrix():
    from rgbmatrix import RGBMatrix, RGBMatrixOptions, graphics

    # Load files BEFORE RGBMatrix(): it drops root to 'daemon', which can't read ~ (mode 700).
    user_home = os.path.expanduser(f"~{os.environ.get('SUDO_USER', '')}")
    font_dir = os.environ.get("FONT_DIR", f"{user_home}/rpi-rgb-led-matrix/fonts")
    font = graphics.Font()
    font.LoadFont(f"{font_dir}/6x10.bdf")

    o = RGBMatrixOptions()
    o.rows, o.cols, o.chain_length = 32, 64, 1
    o.hardware_mapping = "adafruit-hat"
    o.gpio_slowdown = 2
    o.disable_hardware_pulsing = True  # onboard-audio workaround
    o.brightness = 40
    o.multiplexing = 1  # required for these 1/8-scan panels
    matrix = RGBMatrix(options=o)

    poller = Poller()
    poller.start()
    canvas = matrix.CreateFrameCanvas()
    start = time.monotonic()
    while True:
        t0 = time.monotonic()
        kind, idx, t_in = schedule(t0 - start, len(animations.ANIMATIONS))
        canvas.Clear()
        if kind == "timers":
            draw_timers(canvas, graphics, font, poller)
        else:
            animations.ANIMATIONS[idx][1](canvas, t_in)
        canvas = matrix.SwapOnVSync(canvas)
        time.sleep(max(0.0, 1 / FPS - (time.monotonic() - t0)))


if __name__ == "__main__":
    load_env_file()
    os.environ.setdefault("CTA_MAPID", "40080")  # Sheridan (Red)
    if not os.environ.get("CTA_API_KEY"):
        sys.exit("Set CTA_API_KEY in the environment or .env")
    dry_run() if "--dry-run" in sys.argv else run_matrix()
