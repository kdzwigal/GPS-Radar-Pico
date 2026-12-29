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
  <img src="20260422_145844.jpg" alt="Close-up of the SH1106 OLED displaying GPS distance, speed, azimuth, and coordinates" width="48%" />
</p>

---

## Features

- **Real-time telemetry on SH1106 OLED (128×64 I²C):** Displays active target name, great-circle distance (`km`), ground speed (`km/h`), forward azimuth (`0–360°`), and latest coordinates (`lat`, `lon`).
- **Proximity-coded 8×8 WS2812B LED matrix:** Lights up the translucent 3D-printed enclosure based on distance and motion:
  - **Green** — `≤ 10 km`
  - **Amber / Orange** — `10–40 km`
  - **Red** — `> 40 km`
  - **Breathing pulse** when target speed exceeds `2 km/h`, steady dim glow when stationary.
- **Pixel-art status icons & globe animation:** Custom 8×8 matrix icons for Wi-Fi connection, errors, and target switching, plus a periodic rotating wireframe globe animation every 6 minutes.
- **Target switching button:** Debounced hardware button on `GP15` toggles between two tracked Traccar device IDs (`APP` = `3`, `GPS` = `1`) and triggers an immediate refresh.
- **Built-in Wi-Fi captive setup portal:** If `config.json` has no SSID or Wi-Fi connection times out after 15 seconds, the Pico W launches an Access Point (`picosetup` / `password` at `192.168.4.1`) with a web form—including a browser **Geolocation** button to populate home coordinates—saves `config.json`, and reboots automatically.
- **Geodesic calculations on-device:** Uses the Haversine formula (`R = 6371 km`) for distance, spherical forward bearing for azimuth, and converts Traccar speeds from knots to km/h (`× 1.852`).
- **3D-printable enclosure:** Includes the CAD model (`obudowa radaru poprawiona.step`) designed to act as a soft diffuser for the 8×8 LED matrix.

---

## Architecture

```mermaid
flowchart LR
    T["GPS Tracker / Traccar Client App"] -->|TCP 5013 / 5023| TR["Traccar Server (Ubuntu VPS)"]
    TR -->|JDBC| PG["PostgreSQL (tc_positions)"]
    PG -->|SQL Query| API["Node.js Express API (:3000, PM2)"]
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
- **Momentary push button** (optional, switches between tracked devices)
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

> **Note:** Make sure all grounds (`GND`) are tied together. The WS2812B matrix is powered from `VBUS` (5 V USB) while its data line is driven directly from Pico W `GP2` (3.3 V).

---

## Repository Structure

```text
GPS-Radar-Pico/
├── main.py                                    # Main MicroPython firmware: Wi-Fi, API polling, math, OLED & LEDs
├── setup_server.py                            # Fallback AP mode (192.168.4.1) & HTML config portal
├── sh1106.py                                  # MicroPython I2C driver for the SH1106 128x64 OLED
├── config.json                                # Configuration template (Wi-Fi, API URL, home coordinates)
├── obudowa radaru poprawiona.step             # CAD model (STEP) for the 3D-printed enclosure
├── 20260422_145841.jpg                        # Photo of the assembled prototype (glowing matrix view)
├── 20260422_145844.jpg                        # Photo of the OLED telemetry screen
├── Hardware                                   # Quick component notes
├── Pico Config                                # Short Thonny deployment notes
└── Pi Pico W wiring with OLED and led matrix  # Original wiring notes
```

---

## Getting Started

### 1. VPS Backend Setup (Traccar + PostgreSQL + Express API)

The original backend runs on an Ubuntu VPS using **Traccar Server**, **PostgreSQL**, and a minimal **Express** REST API managed by **PM2**.

#### a) Update system & install Java (JRE)
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install unzip default-jre -y
```

#### b) Install & enable Traccar Server
Follow the official Linux installation guide: https://www.traccar.org/install-digitalocean/
```bash
sudo systemctl start traccar
sudo systemctl enable traccar
```

#### c) Open firewall ports
Required ports: `22` (SSH), `3000` (REST API), `5013` / `5023` (GPS device protocols), `8082` (Traccar web UI).
```bash
sudo iptables -I INPUT 1 -p tcp --dport 8082 -j ACCEPT
sudo iptables -I INPUT 1 -p tcp --dport 5023 -j ACCEPT
sudo iptables -I INPUT 1 -p tcp --dport 5013 -j ACCEPT
sudo iptables -I INPUT 1 -p tcp --dport 3000 -j ACCEPT
sudo netfilter-persistent save
```
You can verify the Traccar web interface at `http://<YOUR_SERVER_IP>:8082` (default credentials on fresh install: `admin` / `admin` — **change immediately**).

#### d) Switch Traccar from H2 to PostgreSQL
```bash
sudo apt install postgresql postgresql-contrib -y
sudo -u postgres psql -c "CREATE DATABASE traccar;"
sudo -u postgres psql -c "CREATE USER traccar WITH PASSWORD '<YOUR_DB_PASSWORD>';"
sudo -u postgres psql -c "GRANT ALL PRIVILEGES ON DATABASE traccar TO traccar;"
sudo -u postgres psql -d traccar -c "GRANT ALL ON SCHEMA public TO traccar;"
```

Edit `/opt/traccar/conf/traccar.xml` and replace the default H2 entries with PostgreSQL:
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

#### e) Deploy the Node.js REST API
```bash
curl -fsSL https://deb.nodesource.com/setup_20.x | sudo -E bash -
sudo apt install -y nodejs

mkdir -p ~/my-api-gps && cd ~/my-api-gps
npm init -y
npm install express pg cors
```

Create `server.js`:
```js
const express = require('express');
const { Pool } = require('pg');
const cors = require('cors');

const app = express();
const port = 3000;

app.use(cors());
app.use(express.json());

const pool = new Pool({
  user: 'traccar',
  host: '127.0.0.1',
  database: 'traccar',
  password: '<YOUR_DB_PASSWORD>',
  port: 5432,
});

// Latest position for a device
app.get('/api/pozycja/:deviceId', async (req, res) => {
  try {
    const result = await pool.query(
      `SELECT latitude, longitude, speed, fixtime
       FROM tc_positions
       WHERE deviceid = $1
       ORDER BY fixtime DESC LIMIT 1`,
      [req.params.deviceId]
    );
    if (result.rows.length === 0) {
      return res.status(404).json({ error: 'No data found' });
    }
    res.json(result.rows[0]);
  } catch (error) {
    res.status(500).json({ error: 'Database error' });
  }
});

// Last 24h track for a device
app.get('/api/trasa/:deviceId', async (req, res) => {
  try {
    const result = await pool.query(
      `SELECT latitude, longitude, speed, fixtime
       FROM tc_positions
       WHERE deviceid = $1
       AND fixtime >= NOW() - INTERVAL '24 HOURS'
       ORDER BY fixtime ASC`,
      [req.params.deviceId]
    );
    res.json(result.rows);
  } catch (error) {
    res.status(500).json({ error: 'Database error' });
  }
});

app.listen(port, () => {
  console.log(`API listening on port ${port}`);
});
```

Run it persistently with PM2:
```bash
sudo npm install -g pm2
pm2 start server.js --name "api-gps"
pm2 save
pm2 startup
```

Configure any hardware GPS tracker or the **Traccar Client** smartphone app to report to your server.

---

### 2. Raspberry Pi Pico W Setup

1. Flash **MicroPython** onto the Raspberry Pi Pico W and open [Thonny](https://thonny.org/).
2. Upload these four files to the root of the Pico W filesystem:
   - `main.py`
   - `setup_server.py`
   - `sh1106.py`
   - `config.json`
3. Run `main.py` (it waits 3 seconds on boot so you can interrupt it in Thonny if needed).

#### Option A — Configure via built-in Wi-Fi portal (recommended)
On first boot (when `ssid` is empty or Wi-Fi fails), the Pico W displays setup instructions on the OLED:
1. Connect to Wi-Fi network **`picosetup`** (password: **`password`**).
2. Open **`http://192.168.4.1`** in your browser.
3. Fill in your Wi-Fi SSID, password, API URL (ending in `/<deviceId>`, e.g., `http://<SERVER>:3000/api/pozycja/1`), and home coordinates (or tap **Get current location**).
4. Click **SAVE and START** — `config.json` is written and the Pico W reboots automatically.

#### Option B — Edit `config.json` directly
```json
{
  "home_lat": 0.000000,
  "home_lon": 0.000000,
  "api_url": "https://your.url/api/pozycja/1",
  "ssid": "your.wifi.name",
  "password": "your.wifi.pass"
}
```
> `main.py` trims the trailing `/<deviceId>` segment from `api_url` (`rsplit('/', 1)[0]`) and polls IDs `3` (`APP`, default) and `1` (`GPS`) when toggled with the button on `GP15`. Adjust `target_id` / `target_names` in `main.py` to match your Traccar device IDs.

---

### 3. Enclosure (3D Printing)

Import [`obudowa radaru poprawiona.step`](obudowa%20radaru%20poprawiona.step) into Fusion 360 or your slicer. Printing in a **translucent / natural filament** lets the 8×8 WS2812B LED matrix diffuse evenly across the front face.

---

## Author

**Kamil Dźwigała**
- GitHub: [@kdzwigal](https://github.com/kdzwigal)
- LinkedIn: [linkedin.com/in/kdzwigal](https://www.linkedin.com/in/kdzwigal/)
