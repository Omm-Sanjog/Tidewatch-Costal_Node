# TIDEWATCH — Coastal & Mangrove Monitoring Station

```
  ████████╗██╗██████╗ ███████╗██╗    ██╗ █████╗ ████████╗ ██████╗██╗  ██╗
  ╚══██╔══╝██║██╔══██╗██╔════╝██║    ██║██╔══██╗╚══██╔══╝██╔════╝██║  ██║
     ██║   ██║██║  ██║█████╗  ██║ █╗ ██║███████║   ██║   ██║     ███████║
     ██║   ██║██║  ██║██╔══╝  ██║███╗██║██╔══██║   ██║   ██║     ██╔══██║
     ██║   ██║██████╔╝███████╗╚███╔███╔╝██║  ██║   ██║   ╚██████╗██║  ██║
     ╚═╝   ╚═╝╚═════╝ ╚══════╝ ╚══╝╚══╝ ╚═╝  ╚═╝   ╚═╝    ╚═════╝╚═╝  ╚═╝

        ┌──────────────────────────────┐
        │ [====  5 mm ACRYLIC  ====]   │   OLED · ESP32 · BLE
   ┌────┤                              ├──┐
   │≡≡≡≡│   TIDEWATCH  ~~~~~~~~~~~      │[]│  ← pole collar
   │≡≡≡≡│   DHT11 pod  ~~~~~~~~~~~      │[]│
   └────┴──────────────o──o──o──o─────┘||│
                       glands           ||   Ø27 mm rod, 3 ft
                                        ||
                                        ||══[probe arm]══(TURB)(TDS)
                              ~~~~~~~~~~~~~~~~~~~~~~~~~ water ~~~~~~~~~~~~~
```

A compact, pole-mounted environmental monitoring station for coastal and mangrove-adjacent sites. It tracks **air temperature, humidity, water turbidity and TDS**, shows live values on an OLED, logs 10-minute averages to flash, and streams everything over **Bluetooth Low Energy** to a browser dashboard with graphs, statistics and PDF/CSV reports.

<p align="center">
  <img src="images/photo_side.jpg" width="49%" alt="TIDEWATCH enclosure, side view">
  <img src="images/photo_top_internals.jpg" width="40%" alt="TIDEWATCH internals, probe arm and cables">
</p>

---

## Features

- **Sensors:** DHT11 (air temperature + humidity), DFRobot Gravity analog turbidity, DFRobot Gravity analog TDS
- **Display:** 1.3" SH1106 OLED (128×64) with live readings and Bluetooth status
- **Logging:** 10-minute averages stored in LittleFS (two rotating 30-day files, 30–60 days kept)
- **Bluetooth dashboard:** a single HTML file using Web Bluetooth (no app or server needed)
  - Live gauges, Day / Week / Month / Year graphs, daily heat-map, statistics, correlation table
  - Alert limits, PDF report and CSV export, dark mode, demo data
  - **Configuration page:** change pins and calibration remotely; settings are saved on the ESP32
- **Enclosure:** single-piece 3D-printed body with an integrated pole collar, a louvered DHT11 radiation shield, a 5 mm clear acrylic lid, a gasket groove and cable-gland holes

---

## Repository layout

```
TIDEWATCH/
├── firmware/EnvStation_BLE/EnvStation_BLE.ino   ESP32 (Arduino) firmware
├── dashboard/index.html                         Web Bluetooth dashboard (open in Chrome/Edge)
├── hardware/
│   ├── stl/      3D-print files
│   ├── step/     editable CAD (Fusion / Onshape / FreeCAD)
│   ├── laser/    acrylic_lid_5mm.dxf (laser-cut lid)
│   └── cad/      tidewatch.py  (parametric CadQuery source for all parts)
├── data/tidewatch_water_dataset_SIMULATED.csv   example dataset (simulated, see below)
├── images/       photos and CAD renders
├── LICENSE
└── README.md
```

---

## Hardware

### Bill of materials

| Qty | Part | Notes |
|---|---|---|
| 1 | DFRobot FireBeetle ESP32 (ESP32-WROOM) | any ESP32 Dev Module works |
| 1 | DHT11 sensor | sits in the louvered pod |
| 1 | DFRobot Gravity analog turbidity sensor (SEN0189) | 5 V; output through a 10k/20k divider |
| 1 | DFRobot Gravity analog TDS sensor | 3.3 V |
| 1 | 1.3" SH1106 I2C OLED (128×64) | SSD1306 also works (one line change) |
| 1 | 10 kΩ + 20 kΩ resistors | voltage divider for the turbidity signal |
| 1 | LiPo cell + charger + 5 V boost/buck module | power, as built |
| 1 | Perfboard 110 × 160 mm | component stack up to 50 mm tall |
| 1 | Ø27 mm rod, ~3 ft (900 mm) | GI pipe or similar |
| 4 | PG7 cable glands | probes, power, spare/breather |

**Fasteners (stainless A2/A4)**

| Qty | Part | Use |
|---|---|---|
| 8 | M3 heat-set inserts (Ø4 × 6) + M3×16 button head | lid and bezel |
| 4 | M3 heat-set inserts + M3×6 | PCB standoffs |
| 4 | M3 heat-set inserts + M3×8 countersunk | DHT pod base plate |
| 2 | M5 nuts + M5×20 thumb screws | pole lock |
| 1 | M5×50 + nyloc (optional) | through-pin (drill the rod Ø5.5) |
| 1 | M4×25 + nut | probe-arm clamp |
| 2 | M3 nylon screws | probe lock in the arm |
| ~70 cm | 2–2.5 mm silicone cord or 3 mm EPDM foam | lid gasket |

### Wiring (default pins)

| Signal | FireBeetle pin | GPIO |
|---|---|---|
| OLED SDA | SDA | 21 |
| OLED SCL | SCL | 22 |
| Turbidity signal (through 10k/20k divider) | A1 | 39 |
| TDS signal | A2 | 34 |
| DHT11 data | D4 | 27 |

All of these pins can be changed from the dashboard's **Configuration** page without re-flashing.

---

## 3D printing & laser cutting

<p align="center">
  <img src="images/cad_hero.jpg" width="32%" alt="CAD render, front">
  <img src="images/cad_pod.jpg" width="32%" alt="CAD render, DHT pod side">
  <img src="images/cad_collar.jpg" width="32%" alt="CAD render, collar side">
</p>

| File | Make | Qty |
|---|---|---|
| `01_body_with_pole_collar.stl` | 3D print, single piece, **no supports** (183 × 219 × 70 mm) | 1 |
| `02_bezel.stl` | 3D print | 1 |
| `06_dht_base_plate.stl` | 3D print, flat | 1 |
| `04_probe_arm.stl` | 3D print, flat | 1 |
| `05_cable_clip_x4.stl` | 3D print | 4 |
| `laser/acrylic_lid_5mm.dxf` | laser-cut **5 mm clear cast acrylic**, 143 × 193 mm, R26 corners, 8× Ø3.4 | 1 |
| `03_acrylic_lid_5mm.stl` | preview only; cut the lid from the DXF | — |

- **Material:** PETG or ASA (not PLA: UV and salt), 0.2 mm layers, **5 walls**, 30 % gyroid infill
- **Printer:** fits a 256 mm bed (Bambu Lab P1S, the printer used)
- **Pole joint:** 48 mm deep bore with 8 crush ribs for a press fit, plus 2 captive-nut M5 thumb screws and an optional through-pin
- **DHT11:** slides into the U-slot inside the louvered pod; the vented base plate screws on underneath and holds it in place
- **Editing:** change `PCB_HOLE_INSET`, `TURB_D`, `TDS_D` and `POLE_D` in `hardware/cad/tidewatch.py`, then run `python tidewatch.py` (needs `pip install cadquery`)

### Assembly order
1. Press the M3/M4 heat-set inserts into the body.
2. Slide the probe arm and cable clips onto the rod **from the bottom end**, then plant the rod.
3. Press the body onto the top of the rod; tighten the thumb screws (and fit the through-pin if used).
4. Fit the glands, mount the PCB, and route the probe cables up through the glands with a drip loop.
5. Fit the DHT11 into the pod, seal the wire hole with silicone and screw on the base plate.
6. Fit the gasket, acrylic and bezel (8× M3×16).

---

## Firmware

**Arduino IDE setup**
- Board package: **esp32** by Espressif
- Libraries (Library Manager): **U8g2** (oliver) and **DHT sensor library** (Adafruit)
- `Tools > Board`: **ESP32 Dev Module**
- `Tools > Partition Scheme`: **Huge APP (3MB No OTA/1MB SPIFFS)**

Open `firmware/EnvStation_BLE/EnvStation_BLE.ino`, then compile and upload. The station advertises over Bluetooth as **`EnvStation`**.

**OLED:** the code uses SH1106. If your display only works with SSD1306, change `U8G2_SH1106_...` to `U8G2_SSD1306_...`. If it sits at address 0x3D, uncomment the `setI2CAddress` line.

> **Important: turbidity source.** The firmware ships with **`est = 1`**, which *estimates* turbidity from TDS instead of reading the turbidity sensor. That setting is a placeholder, so the turbidity value then follows TDS and is not a real measurement. To use the sensor, open the dashboard, go to **Configuration**, set **Turbidity source → Turbidity sensor** and save. Calibrate **Clean water voltage** with the probe in clean water.

---

## Dashboard

The dashboard is `dashboard/index.html`, a single self-contained file.

- Open it in **Chrome or Edge** (desktop or Android). On iPhone, use the **Bluefy** browser.
- Web Bluetooth needs a secure page. Either open the file locally, or host it free with **GitHub Pages** (Settings → Pages → deploy from branch, folder `/dashboard`).
- Click **Connect by Bluetooth** and choose `EnvStation`. The dashboard sets the station's clock and downloads the stored history.
- Use **Show demo data** to explore it without hardware.

**BLE service:** `7e570001-5b1f-4c8e-9a55-3f1c2d9b7a10` (live, history, command and config characteristics `…0002` to `…0005`)

---

## Dataset

`data/tidewatch_water_dataset_SIMULATED.csv` holds 300 rows (150 fresh water, 150 muddy water) with temperature, humidity, TDS, conductivity, turbidity voltage and NTU.

> ⚠️ **This dataset is simulated.** It was generated to look realistic (sensor noise, drift, missing DHT11 readings, outliers), but it is **not measured field data**. Use it for testing code or ML pipelines, and replace it with real station logs (export them with **Download data (CSV)** on the dashboard) before you draw conclusions or publish results.

---

## Gallery

<p align="center">
  <img src="images/concept_render.jpg" width="70%" alt="Concept render of TIDEWATCH">
  <br><em>Concept render</em>
</p>

---

## Notes & limitations

- Turbidity and TDS use general conversion formulas and are approximate until calibrated against known solutions.
- The DHT11 measures **air**, not water. TDS temperature compensation uses the *Water temperature* setting.
- Clear acrylic can heat the inside in direct sun; add a reflective film inside the lid if needed.

## License

Released under the [MIT License](LICENSE): firmware, dashboard, CAD source and hardware files.

**Author:** Omm Sanjog Barik · [@Omm-Sanjog](https://github.com/Omm-Sanjog)
