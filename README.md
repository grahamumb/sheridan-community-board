# Sheridan Community Board

An unofficial LED arrival board for the Sheridan Red Line stop. It runs on a Raspberry Pi 3
driving P5 HUB75 panels through an Adafruit RGB Matrix Bonnet, using
[hzeller/rpi-rgb-led-matrix](https://github.com/hzeller/rpi-rgb-led-matrix).

Full project notes, hardware, and roadmap are in [docs/PROJECT.md](docs/PROJECT.md).

## Single-panel proof of concept

`trainboard_poc.py` polls CTA Train Tracker every 30 s and draws up to 4 rows on one
64×32 panel: a line-colour bar, the destination, and minutes ("DUE" blinks, "DLY" is red).

```bash
cp .env.example .env        # add CTA_API_KEY (never commit .env)
python3 trainboard_poc.py --dry-run          # print arrivals; works on a laptop
./deploy.sh graham@grahambrd.local           # rsync to the Pi
# on the Pi, one time: build the Python bindings
cd ~/rpi-rgb-led-matrix && make build-python PYTHON=$(command -v python3) \
  && sudo make install-python PYTHON=$(command -v python3)
# run
cd ~/sheridan-community-board && sudo -E python3 trainboard_poc.py
```

Sheridan IDs: `mapid=40080`; `stpid=30016` is toward Howard, `30017` is toward 95th/Dan Ryan.
