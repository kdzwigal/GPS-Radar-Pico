# GPS Radar — Raspberry Pi Pico W

![Raspberry Pi Pico W](https://img.shields.io/badge/Hardware-Raspberry%20Pi%20Pico%20W-C51A4A?logo=raspberrypi&logoColor=white)
![MicroPython](https://img.shields.io/badge/Firmware-MicroPython-2B2728?logo=micropython&logoColor=white)
![Display](https://img.shields.io/badge/Display-SH1106%20OLED%20128x64-1D4ED8)
![LED Matrix](https://img.shields.io/badge/LEDs-WS2812B%208x8-059669)
![Backend](https://img.shields.io/badge/Backend-Traccar%20%2B%20PostgreSQL%20%2B%20Express-336791)
![CAD](https://img.shields.io/badge/Enclosure-STEP%20%2F%203D%20Print-F97316)

A compact IoT desktop gadget powered by a **Raspberry Pi Pico W** that tracks a live GPS target and presents **distance**, **speed**, **azimuth (bearing)**, and **proximity glow** in real time.

I originally built this device for my wife while working as a truck driver so she could tell at a glance how far away I was—and from which direction—without opening a map app. The same setup can easily track any vehicle, phone, or device relative to a chosen home base.

<p align="center">
  <img src="20260422_145841.jpg" alt="Assembled GPS Radar prototype in a translucent 3D-printed enclosure glowing green" width="48%" />
  <img src="20260422_145844.jpg" alt="Close-up of the SH1106 OLED displaying GPS distance, speed, and azimuth (coordinates masked)" width="48%" />
</p>

---

## Features

- **Real-time telemetry on SH1106 OLED (128×64 I²C):** Displays active target name, great-circle distance (`km`), ground speed (`km/h`), forward azimuth (`0–360°`), and latest coordinates (`lat`, `lon`).
- **Proximity-coded 8×8 WS2812B LED matrix:** Lights up the translucent 3D-printed enclosure based on distance and motion:
  - **Green** — `≤ 10 km`
  - **Amber / Orange** — `10–40 km`
  - **Red** — `> 40 km`
  - **Breathing pulse** when target speed exceeds `2 km/h`, steady dim glow when stationary.
- **Persistent error indication & auto-reconnect:** Keeps the red error icon visible on API/network failures (without hammering the server), enforces a 5-second HTTP timeout with guaranteed socket cleanup, and automatically reconnects if Wi-Fi drops.
- **Pixel-art status icons & globe animation:** Custom 8×8 matrix icons for Wi-Fi connection, errors, and target switching, plus a periodic rotating wireframe globe animation every 6 minutes.
- **Configurable targets & button switching:** Defaults to Traccar device ID `1` (`GPS`) so a fresh single-device setup works immediately. A debounced push button on `GP15` cycles through all targets defined in `config.json`.
- **Built-in Wi-Fi captive setup portal:** If `config.json` has no SSID/API URL or Wi-Fi times out after 15 seconds, the Pico W launches an Access Point (`picosetup` / `password` at `http://192.168.4.1`) with an HTML configuration form (preserving existing secrets if left blank), saves `config.json`, and reboots.
- **Optional API authentication:** Supports `X-API-Key` header verification (timing-safe comparison in `server/server.js`).
- **Geodesic calculations on-device:** Haversine formula (`R = 6371 km`, clamped for numeric safety) for distance, spherical forward bearing for azimuth, and knots-to-km/h conversion (`× 1.852`).
- **3D-printable enclosure:** Includes the CAD model (`obudowa radaru poprawiona.step`) designed as a diffuser for the 8×8 LED matrix.

---

## Architecture

```mermaid
flowchart LR
    T["Traccar Client App (TCP 5055) / GPS Tracker (5013 / 5023)"] --> TR["Traccar Server (Ubuntu VPS)"]
    TR -->|JDBC| PG["PostgreSQL (tc_positions)"]
    PG -->|SQL Query| API["Express API (server/server.js, :3000, PM2)"]
    API -->|"GET /api/pozycja/:deviceId (every 10 s)"| PICO["Raspberry Pi Pico W (MicroPython)"]
    PICO -->|I2C0 GP4/GP5| OLED["SH1106 128x64 OLED"]
    PICO -->|GPIO GP2| LED["8x8 WS2812B LED Matrix"]
    BTN["Push Button (GP15 -> GND)"] -->|Target Toggle| PICO
```

---

## Hardware & Wiring

### Components
- **Raspberry Pi Pico W** (MicroPython)
- **SH1106 128×64 OLED display** (I²C, address `0x3C`)
- **8×8 WS2812B RGB LED matrix** (64 NeoPixels)
- **Momentary push button** (optional, cycles through tracked targets)
- **Translucent 3D-printed enclosure** (`obudowa radaru poprawiona.step`)

### Pinout

| Raspberry Pi Pico W | Component Pin | Purpose |
| :--- | :--- | :--- |
| Pin 36 (`3V3 OUT`) | OLED `VCC` | 3.3 V logic/display power |
| Pin 40 (`VBUS`, 5 V) | WS2812B Matrix `VCC` | 5 V power from USB |
| Pin 38 (`GND`) | OLED `GND`, Matrix `GND`, Button | Common ground |
| Pin 6 (`GP4`) | OLED `SDA` | I²C0 data (`400 kHz`) |
| Pin 7 (`GP5`) | OLED `SCL` | I²C0 clock (`400 kHz`) |
| Pin 4 (`GP2`) | WS2812B Matrix `DIN` | NeoPixel data signal (3.3 V) |
| Pin 20 (`GP15`) | Push button → `GND` | Target switch (`PULL_UP`, debounced in `main.py`) |
| Onboard `LED` | — | Wi-Fi & fetch heartbeat indicator |

### Power & Electrical Notes
- **Use a 5 V / 2 A (or higher) USB power supply.** At ~55% brightness in orange/red pulsing mode, 64 WS2812B LEDs can draw **~0.8–1.1 A**, which can brown out or reset the Pico W on a 500 mA laptop USB port.
- Tie **all grounds (`GND`) together**.
- For best signal integrity and longevity, add an optional **330–470 Ω series resistor** on the `GP2 → DIN` line (and optionally a 3.3 V → 5 V level shifter if you notice flickering).

---

## Repository Structure

```text
GPS-Radar-Pico/
├── main.py                         # Main MicroPython firmware: Wi-Fi, API polling, math, OLED & LEDs
├── setup_server.py                 # Fallback AP mode (192.168.4.1) & HTML config portal
├── sh1106.py                       # MicroPython I2C driver for the SH1106 128x64 OLED
├── config.json                     # Valid JSON configuration template (Wi-Fi, API, key, targets)
├── server/
│   ├── server.js                   # Express + pg REST API with optional X-API-Key auth
│   ├── package.json                # Node.js dependencies and start script
│   └── .env.example                # Environment variable template for DB and API key
├── obudowa radaru poprawiona.step  # CAD model (STEP) for the 3D-printed enclosure
├── 20260422_145841.jpg             # Photo of the assembled prototype (glowing matrix view)
├── 20260422_145844.jpg             # Photo of the OLED telemetry screen (coordinates masked)
└── .gitignore                      # Ignores node_modules, .env, Python cache, OS files
```

---

## Getting Started

### 1. VPS Backend Setup (Traccar + PostgreSQL + Express API)

#### a) Update system & install Java (JRE)
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y unzip default-jre iptables-persistent
```

#### b) Install & enable Traccar Server
Follow the official Linux installation guide: https://www.traccar.org/install-digitalocean/
```bash
sudo systemctl start traccar
sudo systemctl enable traccar
```

#### c) Open firewall ports
Required ports:
- `22` — SSH
- `3000` — Express REST API
- `5055` — **Traccar Client** smartphone app (OsmAnd protocol)
- `5013` / `5023` — Hardware GPS trackers (adjust to your tracker's protocol port)
- `8082` — Traccar web UI

```bash
sudo iptables -I INPUT 1 -p tcp --dport 8082 -j ACCEPT
sudo iptables -I INPUT 1 -p tcp --dport 5055 -j ACCEPT
sudo iptables -I INPUT 1 -p tcp --dport 5023 -j ACCEPT
sudo iptables -I INPUT 1 -p tcp --dport 5013 -j ACCEPT
sudo iptables -I INPUT 1 -p tcp --dport 3000 -j ACCEPT
sudo netfilter-persistent save
```
Open `http://<YOUR_SERVER_IP>:8082` to access Traccar (default login on a fresh install: `admin` / `admin` — **change immediately**).

#### d) Switch Traccar from H2 to PostgreSQL
```bash
sudo apt install -y postgresql postgresql-contrib
sudo -u postgres psql -c "CREATE DATABASE traccar;"
sudo -u postgres psql -c "CREATE USER traccar WITH PASSWORD '<YOUR_DB_PASSWORD>';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE traccar TO traccar;"
sudo -u postgres psql -d traccar -c "GRANT ALL ON SCHEMA public TO traccar;"
```

Edit `/opt/traccar/conf/traccar.xml` and replace the H2 database entries with PostgreSQL:
```xml
<entry key='database.driver'>org.postgresql.Driver</entry>
<entry key='database.url'>jdbc:postgresql://127.0.0.1:5432/traccar</entry>
<entry key='database.user'>traccar</entry>
<entry key='database.password'>&lt;YOUR_DB_PASSWORD&gt;</entry>
```

Add the Null Island filter before `</properties>` to discard invalid `(0, 0)` fixes:
```xml
<entry key='filter.enable'>true</entry>
<entry key='filter.zero'>true</entry>
```

Restart Traccar:
```bash
sudo systemctl restart traccar
```

#### e) Deploy the REST API from `server/`
```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs

git clone https://github.com/kdzwigal/GPS-Radar-Pico.git
cd GPS-Radar-Pico/server
npm install
cp .env.example .env
nano .env   # Set DB_PASSWORD and strongly recommended API_KEY
```

Available endpoints:
- `GET /health` — liveness check
- `GET /api/pozycja/:deviceId` — latest position (`latitude`, `longitude`, `speed`, `fixtime`)
- `GET /api/trasa/:deviceId` — last 24 hours of track points from `tc_positions`

When `API_KEY` is set in `.env`, requests to `/api/*` must include the `X-API-Key: <API_KEY>` header.

Start persistently with PM2:
```bash
sudo npm install -g pm2
pm2 start server.js --name "gps-radar-api"
pm2 save
pm2 startup
```

Configure any hardware GPS tracker or the **Traccar Client** smartphone app (server URL `http://<YOUR_SERVER_IP>:5055`) to report to your server.

---

### 2. Raspberry Pi Pico W Setup

1. Flash **MicroPython** onto the Raspberry Pi Pico W and open [Thonny](https://thonny.org/).
2. Upload these four files to the root of the Pico W filesystem:
   - `main.py`
   - `setup_server.py`
   - `sh1106.py`
   - `config.json`
3. Run `main.py` (it waits 3 seconds on boot so you can stop it in Thonny if needed).

#### Option A — Configure via built-in Wi-Fi portal (recommended)
On first boot (when `ssid` or `api_url` is empty, or Wi-Fi fails), the Pico W starts a setup AP:
1. Connect to Wi-Fi network **`picosetup`** (password: **`password`**).
2. Open **`http://192.168.4.1`** in your browser.
3. Enter your Wi-Fi SSID, password, API base URL (e.g., `http://<SERVER_IP>:3000/api/pozycja`), optional API key, and home coordinates.
   > **Note on browser geolocation:** Modern mobile browsers block `navigator.geolocation` over plain HTTP (`http://192.168.4.1`). Copy your latitude/longitude directly from Google Maps and paste them into the form.
4. Click **SAVE and START** — `config.json` is saved and the Pico W restarts automatically.

#### Option B — Edit `config.json` directly
```json
{
  "ssid": "your-wifi-name",
  "password": "your-wifi-password",
  "api_url": "http://YOUR_SERVER_IP:3000/api/pozycja",
  "api_key": "your-api-key-if-enabled",
  "home_lat": 52.2297,
  "home_lon": 21.0122,
  "targets": [
    {"id": 1, "name": "GPS"},
    {"id": 3, "name": "APP"}
  ]
}
```
> Both `http://HOST:3000/api/pozycja` and `http://HOST:3000/api/pozycja/1` are accepted—`main.py` automatically strips a trailing numeric ID segment and queries each entry in `targets`. The first entry (`id: 1` by default) is active on boot.

---

### 3. Enclosure (3D Printing)

Import [`obudowa radaru poprawiona.step`](obudowa%20radaru%20poprawiona.step) into Fusion 360 or your slicer. Printing in a **translucent / natural filament** diffuses the 8×8 WS2812B LED matrix evenly across the front face.

---

## Author

**Kamil Dźwigała**
- GitHub: [@kdzwigal](https://github.com/kdzwigal)
- LinkedIn: [linkedin.com/in/kdzwigal](https://www.linkedin.com/in/kdzwigal/)
