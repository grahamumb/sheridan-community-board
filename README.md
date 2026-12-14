# Sheridan Community Board

An unofficial LED arrival board for the Sheridan Red Line stop. It runs on a Raspberry Pi 3
driving P5 HUB75 panels through an Adafruit RGB Matrix Bonnet, using
[hzeller/rpi-rgb-led-matrix](https://github.com/hzeller/rpi-rgb-led-matrix).

Full project notes, hardware, and roadmap are in [docs/PROJECT.md](docs/PROJECT.md).

## Single-panel board

`trainboard.py` alternates every 20 s between:

- **Red Line timers** — two red blocks, HOWARD on top and 95TH on the bottom, each with the
  next train's minutes (live countdown between 30 s polls, "DUE" blinks, "DLY", "--" if no data).
- **Animations** (`animations.py`, rotating) — train pulling in on the L, hyperspace warp,
  plasma, fireworks.

```bash
python3 -m venv .venv && .venv/bin/pip install pytest ruff   # laptop dev env
.venv/bin/pytest && .venv/bin/ruff format . && .venv/bin/ruff check .
cp .env.example .env        # add CTA_API_KEY (never commit .env)
python3 trainboard.py --dry-run              # print next train each way
./deploy.sh grahamumb@grahambrd.local        # rsync to the Pi (skips .venv)
# on the Pi, one time: python3 -m venv .venv && .venv/bin/pip install ~/rpi-rgb-led-matrix
ssh -4 grahamumb@grahambrd.local 'cd ~/sheridan-community-board && sudo pkill -f "[t]rainboard"; \
  (sudo nohup .venv/bin/python trainboard.py > board.log 2>&1 < /dev/null &)'
```

New animation: add a `draw_x(canvas, t)` (t = 0..20 s, SetPixel only, deterministic) to
`animations.py` and append it to `ANIMATIONS`; the tests pick it up automatically.

Sheridan IDs: `mapid=40080`; `stpid=30016`/`trDr=1` is toward Howard, `30017`/`trDr=5` toward 95th.
