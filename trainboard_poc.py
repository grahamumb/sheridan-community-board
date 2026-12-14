#!/usr/bin/env python3
"""Porch train board -- single-panel (64x32) proof of concept.

Polls CTA Train Tracker every 30 s and draws up to 4 arrival rows:
  [line color bar] DESTINATION   N m   ("DUE" blinks, "DLY" in red)

Env:
  CTA_API_KEY   required
  CTA_MAPID     parent station id (4xxxx; default 40080 = Sheridan), or
  CTA_STPID     one or more platform stop ids (3xxxx), comma-separated
  FONT          path to a BDF font (default: ~/rpi-rgb-led-matrix/fonts/5x7.bdf)

Usage:
  python3 trainboard_poc.py --dry-run          # print arrivals, no matrix (works on a laptop)
  sudo -E python3 trainboard_poc.py            # draw on the panel
"""

import json
import os
import sys
import threading
import time
import urllib.parse
import urllib.request
from datetime import datetime

API = "https://lapi.transitchicago.com/api/1.0/ttarrivals.aspx"
POLL_SECONDS = 30

LINE_COLORS = {  # route code -> RGB
    "Red": (198, 12, 48),
    "Blue": (0, 161, 222),
    "Brn": (150, 80, 40),
    "G": (0, 155, 58),
    "Org": (249, 70, 28),
    "P": (100, 45, 190),
    "Pink": (226, 126, 166),
    "Y": (249, 227, 0),
}
WHITE, AMBER, RED = (255, 255, 255), (255, 150, 0), (255, 0, 0)


def load_env_file(path=".env"):
    """Minimal .env loader so the key can live next to the script."""
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), path)
    if os.path.exists(here):
        for line in open(here):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def build_query():
    params = {"key": os.environ["CTA_API_KEY"], "outputType": "JSON", "max": "8"}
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
    # Compute minutes against CTA's own timestamp so the Pi's clock/timezone don't matter.
    now = datetime.fromisoformat(data["tmst"])
    rows = []
    for e in data.get("eta", []):
        mins = int((datetime.fromisoformat(e["arrT"]) - now).total_seconds() // 60)
        rows.append(
            {
                "rt": e["rt"],
                "dest": e["destNm"],
                "mins": max(mins, 0),
                "due": e["isApp"] == "1" or mins <= 1,
                "delayed": e["isDly"] == "1",
                "sched": e["isSch"] == "1",
                "station": e["staNm"],
            }
        )
    rows.sort(key=lambda r: r["mins"])
    return rows


class Poller(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.rows, self.error, self.updated = [], None, 0.0

    def run(self):
        while True:
            try:
                self.rows, self.error, self.updated = fetch_arrivals(), None, time.time()
            except Exception as ex:  # keep last good data; show error if stale
                self.error = str(ex)
                print("poll failed:", ex, file=sys.stderr)
            time.sleep(POLL_SECONDS)


def time_label(row):
    if row["delayed"]:
        return "DLY", RED
    if row["due"]:
        return "DUE", AMBER
    return f"{row['mins']}m", AMBER


def dry_run():
    rows = fetch_arrivals()
    if not rows:
        print("No arrivals")
    for r in rows:
        label, _ = time_label(r)
        print(
            f"{r['station']:<14} {r['rt']:<5} {r['dest']:<16} {label}",
            "(sched)" if r["sched"] else "",
        )


def run_matrix():
    from rgbmatrix import RGBMatrix, RGBMatrixOptions, graphics

    # Load files BEFORE RGBMatrix(): it drops root to 'daemon', which can't read ~ (mode 700).
    user_home = os.path.expanduser(f"~{os.environ.get('SUDO_USER', '')}")
    font = graphics.Font()
    font.LoadFont(os.environ.get("FONT", f"{user_home}/rpi-rgb-led-matrix/fonts/5x7.bdf"))

    o = RGBMatrixOptions()
    o.rows, o.cols, o.chain_length = 32, 64, 1
    o.hardware_mapping = "adafruit-hat"
    o.gpio_slowdown = 2
    o.disable_hardware_pulsing = True  # onboard-audio workaround
    o.brightness = 40
    o.multiplexing = 1  # required for these 1/8-scan panels
    matrix = RGBMatrix(options=o)

    def C(rgb):
        return graphics.Color(*rgb)

    poller = Poller()
    poller.start()
    canvas = matrix.CreateFrameCanvas()
    while True:
        canvas.Clear()
        blink_on = int(time.time() * 2) % 2 == 0
        rows = poller.rows[:4]
        stale = time.time() - poller.updated > 3 * POLL_SECONDS
        if not rows:
            msg = (
                "NO DATA"
                if (poller.error and stale)
                else ("LOADING" if not poller.updated else "NO TRAINS")
            )
            graphics.DrawText(canvas, font, 2, 19, C(AMBER), msg)
        for i, r in enumerate(rows):
            top, base = i * 8, i * 8 + 7
            bar = C(LINE_COLORS.get(r["rt"], WHITE))
            for y in range(top, top + 7):
                graphics.DrawLine(canvas, 0, y, 1, y, bar)
            graphics.DrawText(canvas, font, 3, base, C(WHITE), r["dest"].upper()[:8])
            label, color = time_label(r)
            if not (r["due"] and not r["delayed"] and not blink_on):
                graphics.DrawText(canvas, font, 64 - 5 * len(label), base, C(color), label)
        canvas = matrix.SwapOnVSync(canvas)
        time.sleep(0.1)


if __name__ == "__main__":
    load_env_file()
    os.environ.setdefault("CTA_MAPID", "40080")  # Sheridan (Red)
    if not os.environ.get("CTA_API_KEY") or not (
        os.environ.get("CTA_MAPID") or os.environ.get("CTA_STPID")
    ):
        sys.exit("Set CTA_API_KEY and CTA_MAPID (or CTA_STPID) in the environment or .env")
    dry_run() if "--dry-run" in sys.argv else run_matrix()
