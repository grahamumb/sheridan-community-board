# Porch CTA Train Board — Claude Code Handoff

Graham lives on a Chicago CTA 'L' stop whose platform has no live arrival times.
He's building his own LED arrival board on his back porch (platform is ~10 ft away
on one side, ~30 ft on the other). It shows live train arrivals, a train-arriving
animation, and custom messages/graphics. Built with his roommate.

Graham is comfortable with software and embedded work. Be direct and practical.

---

## Status (as of 2026-12-13)

- All hardware purchased and on hand.
- Raspberry Pi OS flashed, Pi boots, reachable via **Raspberry Pi Connect remote shell**
  (Pi 3 = shell only, no screen sharing). SSH also enabled in Imager.
- `hzeller/rpi-rgb-led-matrix` cloned and built in `~/rpi-rgb-led-matrix`.
- **One panel tested and working** with the flags below.
- **Single-panel board running on the Pi** (2026-12-13): `trainboard.py` + `animations.py`.
  Alternates 20 s / 20 s: (a) Red Line timers -- two red blocks, HOWARD (top) and 95TH
  (bottom), white 6x10 text, next train each way counting down live between polls, "DUE"
  blinks; (b) a rotating animation: train pulling in on the L (doors open), hyperspace warp,
  plasma, fireworks. Animations are pure `draw(canvas, t)` functions; worst case ~8 ms/frame
  on the Pi 3 at 30 fps. Run manually with
  `sudo nohup .venv/bin/python trainboard.py > board.log 2>&1 &` (not yet a systemd service).
- Pi user `grahamumb`; laptop's ed25519 key is authorized for SSH.
- Python bindings installed into the project venv on the Pi (`.venv/bin/pip install
  ~/rpi-rgb-led-matrix`; the library now builds via pyproject/scikit-build, ~15 min on a Pi 3).
- Pi hostname `grahambrd` (`grahambrd.local`, 10.0.0.250 on home LAN; mDNS over IPv6
  can fail, use `ssh -4`).
- Not yet done: all 6 panels chained and mapped, light sensor, enclosure/cabinet,
  any project software.

### Verified working flags (1 panel)
```
sudo examples-api-use/demo -D0 --led-rows=32 --led-cols=64 \
  --led-gpio-mapping=adafruit-hat --led-slowdown-gpio=2 \
  --led-no-hardware-pulse --led-brightness=40 --led-multiplexing=1
```
`--led-multiplexing=1` is the key finding — these outdoor 1/8-scan panels scramble without it.

### Expected flags for the full 6-panel board (untested)
```
--led-rows=32 --led-cols=64 --led-chain=6 --led-pixel-mapper="U-mapper"
--led-multiplexing=1 --led-gpio-mapping=adafruit-hat --led-slowdown-gpio=2
```
Add `;Rotate:180` (or Mirror) to the pixel mapper if the image comes out flipped.
Result should be a **192×64** canvas.

---

## Hardware

| Part | Details |
|---|---|
| LED panels | 6× (+1 spare if ordered) SZLIGHTALL P5 outdoor, 64×32, SMD2727, **1/8 scan**, HUB75, IP67 front, 6500 nits, 20 W max each, ~600 Hz refresh (plain shift-register driver, not PWM). 320×160 mm each. |
| Layout | 3 wide × 2 tall = **192×64 px, ~37.8 × 12.6 in**. Data is one chain: Bonnet → panel 1 IN, OUT → next IN… Snake: top row L→R, bottom row R→L with bottom panels rotated 180° (U-mapper). |
| Controller | **Raspberry Pi 3 Model B, 1 GB** (Pi 4s were overpriced/out of stock; Pi 5 is NOT supported by hzeller's library). 2.4 GHz Wi-Fi only. |
| Matrix driver | **Adafruit RGB Matrix Bonnet** (#3211) → `--led-gpio-mapping=adafruit-hat`. If the GPIO4→GPIO18 solder jumper gets done later, switch to `adafruit-hat-pwm` (less flicker). Unknown whether it's done — ask. |
| Panel power | **Mean Well LRS-200-5** (5 V 40 A). 115 V input. Panel cords: each cord = 2 panel plugs + red/black forks → +V/−V terminals (3 cords for 6 panels). Worst case 6×20 W = 120 W. Trim output to ~5.0–5.1 V. |
| Pi power | Adafruit 5 V 2.5 A micro-USB wall adapter (bench). For the final install, plan is a micro-USB pigtail off the Mean Well's 5 V terminals (not bought yet). |
| Light sensor | **Adafruit VEML7700** (I2C, addr 0x10) on Pi I2C (GPIO2/3 — free with the Bonnet mapping). Not wired yet. Needs a clear window to see daylight. Purpose: auto-dim at night (outdoor panels at full brightness 10 ft from a platform are blinding). |
| Storage | SanDisk 32 GB High Endurance microSD. Plan: read-only / overlay root FS eventually. |
| Enclosure | IP67 ABS junction box (11.2×7.7×5.1 in) holding PSU + Pi, bolted to the back of a shallow plywood cabinet whose front face is the panels. Sealed pass-through for ribbon + DC; AC cord enters via gland on bottom. Breather vent + silica gel. |

Full parts list with links and prices: Claude Sheet "Porch Train Board – Parts List"
https://claude.ai/artifact/MNVvUc42ttkfq3dNB1oWYf

### Hardware gotchas
- **Onboard audio conflicts with the matrix's hardware PWM.** We're running with
  `--led-no-hardware-pulse` as a workaround. Better fix: blacklist `snd_bcm2835`
  (`/etc/modprobe.d/`) and set `dtparam=audio=off`, then drop that flag.
- Consider `isolcpus=3` in `/boot/firmware/cmdline.txt` to reduce flicker.
- The library needs root (or capabilities) for GPIO. It drops privileges after init by default — be aware when writing files.
- Pi 3 is modest: keep rendering efficient (pre-render, avoid per-frame PIL work at full res if possible, cap FPS ~30–60).
- **Privilege drop vs. home dir:** `RGBMatrix()` drops root to `daemon`, and Trixie home dirs
  are mode 700. Load fonts/images/config *before* constructing `RGBMatrix`, or they fail to
  load. (The CTA poller works fine after the drop.)
- Don't `pkill -f <script>` inside an `ssh '...'` command that also mentions the script —
  it matches and kills the ssh shell itself. Use `pkill -f "[t]rainboard"`.
- `deploy.sh` must exclude `.venv` — the laptop venv is macOS and clobbers the Pi's.
- Bonnet must be seated on all 40 pins over the board; a misaligned Bonnet shorted 5 V once (no damage).

---

## CTA Train Tracker API

- Docs: https://www.transitchicago.com/developers/ttdocs/
- Arrivals endpoint (JSON):
  `https://lapi.transitchicago.com/api/1.0/ttarrivals.aspx?key=$CTA_API_KEY&mapid=<station_id>&outputType=JSON`
  - Use `stpid=` instead of/in addition to `mapid` to target a specific platform direction.
  - Response: `ctatt.eta[]` with fields like `staNm`, `stpDe`, `rt`, `destNm`, `trDr`,
    `prdt`, `arrT`, `isApp`, `isDly`, `isSch`, `isFlt`. Times are Chicago local.
- **Station: Sheridan (Red Line).** `mapid=40080`; `stpid=30016` = toward Howard
  (northbound), `stpid=30017` = toward 95th/Dan Ryan (southbound). Verified against the
  live API 2026-12-13.
- Respect rate limits (check docs); polling every ~20–30 s is plenty.
- Show something sensible when the API is down/no predictions (e.g. "No arrivals" or
  scheduled marker), and flag `isDly`.

### Secrets
CTA API key (Graham says it's free/no billing attached and OK to share):
(stored in `.env` on the laptop and Pi; never committed)
Store it in a `.env` / systemd `EnvironmentFile` as `CTA_API_KEY`. **Don't commit it** —
add `.env` to `.gitignore`.

---

## Display design

- A browser preview Graham approved: https://claude.ai/artifact/F47jD5d9uidanqTKNxU8wA
  (simulates the panels at 15/40 ft; shows the intended look).
- 5×7 pixel font, ~1.4 in tall per character on P5 — readable at 30–40 ft.
  2× scaling (10×14) for big messages.
- Loop concept:
  1. **Arrivals** — rows like `[line color bar] DESTINATION ....... N MIN`, "DUE" blinking.
  2. **Train arriving** — 3-car pixel-art train pulls in, stops (doors open), leaves; on an
     elevated track with green L structure below.
  3. **Custom message** — scrolling large text / images.
- Colors: CTA line colors for route bars, white destinations, amber minutes.
- **Don't make it look official** — no CTA logos/branding; it's an unofficial board.

---

## Software roadmap (agreed)

**Phase 1 – On-Pi board (start here)**
- Python service using the library's Python bindings (`bindings/python`, `rgbmatrix`).
- Modules: CTA poller → state; renderer (font, layouts, train animation); scheduler that
  rotates screens; brightness control from VEML7700 (dim curve, night cap).
- Runs as a systemd service, auto-restarts, starts on boot.
- Config file for station/stop IDs, brightness, screen durations, messages.

**Phase 2 – Graham's own control page**
- Phone-friendly way to post messages/images to the board. Could be a tiny local web
  server on the Pi (LAN only) or the Phase 3 cloud service with Graham as sole admin.

**Phase 3 – Public submissions + community ads (bigger dream)**
- Website where train riders design images/animations at the board's resolution
  (192×64 preview) and submit them.
- **Architecture: host the site in the cloud, never on the Pi / home network.**
  Submissions go into a queue → Graham approves/rejects from his phone → the Pi
  *pulls* approved content periodically. Nothing on the internet connects in to the Pi;
  board keeps showing arrivals if the cloud is down.
- Moderation from day one (nothing goes live without approval), rate limiting, logging.
- Check Chicago sign/zoning rules and landlord before running ads.

---

## Suggested first tasks
1. Ask Graham for his station; fill in `mapid`/`stpid`s; write a CLI that prints arrivals.
2. Verify the full 6-panel chain with `demo` + U-mapper; lock in flags in one config.
3. Build the renderer + arrivals screen; run it on the board.
4. Add train animation and message screens; systemd service.
5. Disable onboard audio, drop `--led-no-hardware-pulse`, check flicker.
6. Wire VEML7700 and add auto-brightness.

## Working with the Pi
- Graham reaches the Pi via Raspberry Pi Connect remote shell or SSH (`<user>@<hostname>.local`).
  Ask him for user/hostname if you need them. Claude can't type passwords for him.
- Develop on the laptop if easier; deploy with git pull / rsync. Pi 3 + 1 GB RAM is
  tight for running heavy tooling on-device.
