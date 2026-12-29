import network
import urequests
import time
import math
import machine
import neopixel
import json
from sh1106 import SH1106_I2C

# --- DEFAULT CONFIGURATION ---
DEFAULT_TARGETS = [
    {"id": 1, "name": "GPS"},
    {"id": 3, "name": "APP"},
]

WIFI_SSID = ""
WIFI_PASS = ""
BASE_API_URL = ""
API_KEY = ""
HOME_LAT = 0.0
HOME_LON = 0.0
TARGETS = DEFAULT_TARGETS

# --- PIXEL ART (8x8 WS2812B Matrix) ---
NUM_LEDS = 64
COLOR_MAP = {
    0: (0, 0, 0),
    1: (255, 255, 255),
    2: (0, 255, 0),
    3: (0, 0, 40),
    4: (40, 0, 0),
    5: (40, 40, 0),
}

ICON_WIFI = [
    0, 0, 0, 0, 0, 0, 0, 0,  0, 3, 3, 3, 3, 3, 3, 0,  3, 0, 0, 0, 0, 0, 0, 3,  0, 0, 3, 3, 3, 3, 0, 0,
    0, 3, 0, 0, 0, 0, 3, 0,  0, 0, 0, 3, 3, 0, 0, 0,  0, 0, 0, 3, 3, 0, 0, 0,  0, 0, 0, 0, 0, 0, 0, 0,
]
ICON_ERROR = [
    4, 0, 0, 0, 0, 0, 0, 4,  0, 4, 0, 0, 0, 0, 4, 0,  0, 0, 4, 0, 0, 4, 0, 0,  0, 0, 0, 4, 4, 0, 0, 0,
    0, 0, 0, 4, 4, 0, 0, 0,  0, 0, 4, 0, 0, 4, 0, 0,  0, 4, 0, 0, 0, 0, 4, 0,  4, 0, 0, 0, 0, 0, 0, 4,
]
ICON_TARGET = [
    0, 0, 0, 5, 5, 0, 0, 0,  0, 0, 0, 5, 5, 0, 0, 0,  0, 0, 0, 0, 0, 0, 0, 0,  5, 5, 0, 4, 4, 0, 5, 5,
    5, 5, 0, 4, 4, 0, 5, 5,  0, 0, 0, 0, 0, 0, 0, 0,  0, 0, 0, 5, 5, 0, 0, 0,  0, 0, 0, 5, 5, 0, 0, 0,
]


def normalize_base_url(url):
    """Strip trailing slashes and drop a trailing numeric device ID segment if present."""
    if not url:
        return ""
    cleaned = str(url).strip().rstrip("/")
    if not cleaned:
        return ""
    if "/" in cleaned:
        head, tail = cleaned.rsplit("/", 1)
        if tail.isdigit():
            return head
    return cleaned


def load_config(path="config.json"):
    """Load configuration safely with defaults for any missing or invalid fields."""
    global WIFI_SSID, WIFI_PASS, BASE_API_URL, API_KEY, HOME_LAT, HOME_LON, TARGETS
    WIFI_SSID = ""
    WIFI_PASS = ""
    BASE_API_URL = ""
    API_KEY = ""
    HOME_LAT = 0.0
    HOME_LON = 0.0
    TARGETS = list(DEFAULT_TARGETS)

    try:
        with open(path, "r") as f:
            config = json.load(f)
        WIFI_SSID = str(config.get("ssid", "") or "").strip()
        WIFI_PASS = str(config.get("password", "") or "")
        BASE_API_URL = normalize_base_url(config.get("api_url", ""))
        API_KEY = str(config.get("api_key", "") or "").strip()
        HOME_LAT = float(config.get("home_lat", 0.0))
        HOME_LON = float(config.get("home_lon", 0.0))

        raw_targets = config.get("targets")
        if isinstance(raw_targets, list) and len(raw_targets) > 0:
            parsed = []
            for item in raw_targets:
                if isinstance(item, dict) and "id" in item:
                    parsed.append({
                        "id": int(item["id"]),
                        "name": str(item.get("name", item["id"])),
                    })
            if parsed:
                TARGETS = parsed
    except Exception as e:
        print("Config load error:", e)


# --- GPS MATHEMATICS ---
def calculate_distance(lat1, lon1, lat2, lon2):
    """Great-circle distance in kilometers using the Haversine formula."""
    r = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(d_lon / 2) ** 2
    )
    a = min(1.0, max(0.0, a))
    return r * (2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)))


def calculate_azimuth(lat1, lon1, lat2, lon2):
    """Initial forward bearing in degrees [0, 360)."""
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    d_lon = lon2 - lon1
    x = math.sin(d_lon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - (math.sin(lat1) * math.cos(lat2) * math.cos(d_lon))
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def show_frame(np, frame_data):
    for i in range(NUM_LEDS):
        np[i] = COLOR_MAP.get(frame_data[i], (0, 0, 0))
    np.write()


# --- OLED GRAPHICS ---
def draw_circle(oled, x0, y0, r, c=1):
    f = 1 - r
    ddf_x = 1
    ddf_y = -2 * r
    x = 0
    y = r
    oled.pixel(x0, y0 + r, c)
    oled.pixel(x0, y0 - r, c)
    oled.pixel(x0 + r, y0, c)
    oled.pixel(x0 - r, y0, c)
    while x < y:
        if f >= 0:
            y -= 1
            ddf_y += 2
            f += ddf_y
        x += 1
        ddf_x += 2
        f += ddf_x
        oled.pixel(x0 + x, y0 + y, c)
        oled.pixel(x0 - x, y0 + y, c)
        oled.pixel(x0 + x, y0 - y, c)
        oled.pixel(x0 - x, y0 - y, c)
        oled.pixel(x0 + y, y0 + x, c)
        oled.pixel(x0 - y, y0 + x, c)
        oled.pixel(x0 + y, y0 - x, c)
        oled.pixel(x0 - y, y0 - x, c)


def draw_globe(oled, cx, cy, r, offset):
    draw_circle(oled, cx, cy, r, 1)
    oled.hline(cx - int(r * 0.86), cy - r // 2, int(r * 1.72), 1)
    oled.hline(cx - r, cy, 2 * r, 1)
    oled.hline(cx - int(r * 0.86), cy + r // 2, int(r * 1.72), 1)
    spacing = r // 2
    for i in range(5):
        lx = cx - r + ((offset + i * spacing) % (2 * r))
        dx = abs(lx - cx)
        if dx < r:
            dy = int(math.sqrt(r * r - dx * dx))
            oled.vline(lx, cy - dy, dy * 2, 1)


def play_cinematic(oled, np, target_name):
    show_frame(np, ICON_TARGET)
    for offset in range(0, 40, 4):
        oled.fill(0)
        oled.text("SEARCHING:", 0, 0)
        oled.text(target_name[:16], 0, 10)
        draw_globe(oled, 64, 38, 20, offset)
        oled.show()
        time.sleep(0.1)
    time.sleep(1)


def launch_setup_portal(oled, np):
    show_frame(np, ICON_WIFI)
    oled.fill(0)
    oled.text("--- SETUP ---", 16, 0)
    oled.text("1. Connect WiFi:", 0, 16)
    oled.text("picosetup:password", 0, 26)
    oled.text("2. Open browser:", 0, 42)
    oled.text("192.168.4.1", 0, 52)
    oled.show()
    import setup_server
    setup_server.start_ap_and_server()


def connect_wifi(wlan, oled, np, status_led, timeout=15):
    wlan.active(True)
    wlan.connect(WIFI_SSID, WIFI_PASS)
    oled.fill(0)
    oled.text("Connecting WiFi...", 0, 24)
    oled.show()

    remaining = timeout
    while not wlan.isconnected() and remaining > 0:
        status_led.toggle()
        show_frame(np, ICON_WIFI)
        time.sleep(0.5)
        remaining -= 0.5

    if wlan.isconnected():
        status_led.value(1)
        oled.fill(0)
        oled.text("WiFi OK!", 0, 24)
        oled.show()
        time.sleep(1)
        return True
    status_led.value(0)
    return False


def connect_wifi_or_setup(oled, np, status_led):
    if not WIFI_SSID or not BASE_API_URL:
        launch_setup_portal(oled, np)
        return None

    wlan = network.WLAN(network.STA_IF)
    if connect_wifi(wlan, oled, np, status_led, timeout=15):
        return wlan

    show_frame(np, ICON_ERROR)
    oled.fill(0)
    oled.text("CONNECTION FAILED!", 0, 24)
    oled.show()
    time.sleep(3)
    launch_setup_portal(oled, np)
    return None


def show_error_screen(oled, np, status_led, message):
    show_frame(np, ICON_ERROR)
    status_led.value(0)
    oled.fill(0)
    oled.text("API Error", 0, 12)
    oled.text(message[:16], 0, 30)
    oled.text("Retrying in 10s", 0, 50)
    oled.show()


def main():
    print("You have 3 seconds to STOP in Thonny...")
    time.sleep(3)

    # --- HARDWARE INITIALIZATION ---
    status_led = machine.Pin("LED", machine.Pin.OUT)
    status_led.value(0)

    # Target switch button (GP15 to GND)
    btn_switch = machine.Pin(15, machine.Pin.IN, machine.Pin.PULL_UP)

    # SH1106 OLED 128x64 over I2C0
    i2c = machine.I2C(0, sda=machine.Pin(4), scl=machine.Pin(5), freq=400000)
    oled = SH1106_I2C(128, 64, i2c)

    # 8x8 WS2812B LED matrix on GP2
    np = neopixel.NeoPixel(machine.Pin(2), NUM_LEDS)

    load_config()
    wlan = connect_wifi_or_setup(oled, np, status_led)
    if wlan is None:
        return

    target_idx = 0
    current_distance = 0.0
    current_speed = 0.0
    lat = 0.0
    lon = 0.0
    has_error = False

    FETCH_INTERVAL = 10000
    ANIM_INTERVAL = 360000
    RECONNECT_INTERVAL = 15000

    last_fetch_time = time.ticks_add(time.ticks_ms(), -FETCH_INTERVAL)
    last_btn_press = 0
    last_anim_time = time.ticks_ms()
    last_reconnect_time = time.ticks_add(time.ticks_ms(), -RECONNECT_INTERVAL)

    headers = {"X-API-Key": API_KEY} if API_KEY else {}

    while True:
        now = time.ticks_ms()
        target = TARGETS[target_idx]
        target_id = target["id"]
        target_name = target["name"]

        # --- TARGET SWITCH BUTTON ---
        if len(TARGETS) > 1 and not btn_switch.value():
            if time.ticks_diff(now, last_btn_press) > 500:
                target_idx = (target_idx + 1) % len(TARGETS)
                target = TARGETS[target_idx]
                target_id = target["id"]
                target_name = target["name"]
                last_btn_press = now
                last_fetch_time = time.ticks_add(now, -FETCH_INTERVAL)
                has_error = False

                show_frame(np, ICON_TARGET)
                oled.fill(0)
                oled.text("Target:", 0, 18)
                oled.text("--> " + target_name[:12], 0, 38)
                oled.show()
                time.sleep(1.2)

        # --- AUTO-RECONNECT WI-FI IF DROPPED ---
        if not wlan.isconnected():
            has_error = True
            status_led.value(0)
            show_frame(np, ICON_ERROR)
            if time.ticks_diff(now, last_reconnect_time) >= RECONNECT_INTERVAL:
                oled.fill(0)
                oled.text("WiFi lost!", 0, 16)
                oled.text("Reconnecting...", 0, 34)
                oled.show()
                if connect_wifi(wlan, oled, np, status_led, timeout=10):
                    has_error = False
                    last_fetch_time = time.ticks_add(time.ticks_ms(), -FETCH_INTERVAL)
                last_reconnect_time = time.ticks_ms()
            time.sleep(0.1)
            continue

        # --- FETCH TELEMETRY FROM API ---
        if time.ticks_diff(now, last_fetch_time) >= FETCH_INTERVAL:
            response = None
            try:
                status_led.value(0)
                current_api_url = "{}/{}".format(BASE_API_URL, target_id)
                response = urequests.get(current_api_url, headers=headers, timeout=5)

                if response.status_code != 200:
                    has_error = True
                    print("HTTP error:", response.status_code)
                    show_error_screen(oled, np, status_led, "HTTP {}".format(response.status_code))
                else:
                    data = response.json()
                    if "latitude" not in data or "longitude" not in data:
                        raise ValueError("Missing coords")

                    lat = float(data["latitude"])
                    lon = float(data["longitude"])
                    raw_speed = data.get("speed")
                    current_speed = float(raw_speed if raw_speed is not None else 0.0) * 1.852

                    current_distance = calculate_distance(HOME_LAT, HOME_LON, lat, lon)
                    azimuth = calculate_azimuth(HOME_LAT, HOME_LON, lat, lon)

                    oled.fill(0)
                    oled.text("{} {:.1f} km".format(target_name, current_distance), 0, 0)
                    oled.text("Speed: {:.1f} km/h".format(current_speed), 0, 16)
                    oled.text("Azimuth: {} deg".format(int(azimuth)), 0, 32)
                    oled.text("{:.4f} {:.4f}".format(lat, lon), 0, 54)
                    oled.show()

                    has_error = False
                    status_led.value(1)
            except Exception as e:
                has_error = True
                print("Fetch error:", e)
                show_error_screen(oled, np, status_led, "Request failed")
            finally:
                if response is not None:
                    try:
                        response.close()
                    except Exception:
                        pass
                last_fetch_time = time.ticks_ms()

        # --- PERIODIC GLOBE ANIMATION ---
        if not has_error and time.ticks_diff(now, last_anim_time) > ANIM_INTERVAL and lat != 0.0:
            play_cinematic(oled, np, target_name)
            last_anim_time = time.ticks_ms()
            last_fetch_time = time.ticks_add(last_anim_time, -FETCH_INTERVAL)

        # --- LED MATRIX (Distance color + motion pulse) ---
        if not has_error and btn_switch.value():
            if current_distance <= 10.0:
                base_color = (0, 255, 0)
            elif current_distance <= 40.0:
                base_color = (255, 150, 0)
            else:
                base_color = (255, 0, 0)

            if current_speed > 2.0:
                pulse = (math.sin(now / 300) + 1) / 2
                brightness = 0.05 + (pulse * 0.5)
            else:
                brightness = 0.1

            r = int(base_color[0] * brightness)
            g = int(base_color[1] * brightness)
            b = int(base_color[2] * brightness)

            for i in range(NUM_LEDS):
                np[i] = (r, g, b)
            np.write()

        time.sleep(0.05)


if __name__ == "__main__":
    main()
