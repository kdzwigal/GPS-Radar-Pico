import network
import socket
import json
import machine
import time

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>GPS Radar Configuration</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        body { font-family: Arial, sans-serif; margin: 0; padding: 20px; background-color: #f4f4f9; color: #333; }
        .container { max-width: 420px; margin: auto; background: white; padding: 20px; border-radius: 10px; box-shadow: 0 4px 8px rgba(0,0,0,0.1); }
        h2 { text-align: center; color: #0056b3; margin-top: 0; }
        label { font-weight: bold; display: block; margin-top: 14px; font-size: 14px; }
        input[type="text"], input[type="password"] { width: 100%; padding: 10px; margin-top: 5px; border: 1px solid #ccc; border-radius: 5px; box-sizing: border-box; }
        input[type="submit"] { width: 100%; background-color: #28a745; color: white; padding: 12px; margin-top: 22px; border: none; border-radius: 5px; cursor: pointer; font-size: 16px; font-weight: bold; }
        .btn-gps { width: 100%; background-color: #007bff; color: white; padding: 10px; margin-top: 10px; border: none; border-radius: 5px; cursor: pointer; font-size: 14px; font-weight: bold; }
        .note { font-size: 12px; color: #666; margin-top: 6px; line-height: 1.4; }
        .row { display: flex; gap: 10px; } .col { flex: 1; }
    </style>
</head>
<body>
    <div class="container">
        <h2>GPS Radar Settings</h2>
        <form action="/save" method="GET">
            <label>Wi-Fi Network (SSID):</label>
            <input type="text" name="ssid" value="{{SSID}}" required>

            <label>Wi-Fi Password:</label>
            <input type="password" name="pwd" value="" placeholder="{{PWD_PLACEHOLDER}}">

            <label>API Base URL (e.g. http://IP:3000/api/pozycja):</label>
            <input type="text" name="api" value="{{API}}" required>

            <label>API Key (optional X-API-Key):</label>
            <input type="password" name="apikey" value="" placeholder="{{KEY_PLACEHOLDER}}">

            <label>Home Position (latitude / longitude):</label>
            <div class="row">
                <div class="col"><input type="text" id="lat" name="lat" value="{{LAT}}" placeholder="52.2297" required></div>
                <div class="col"><input type="text" id="lon" name="lon" value="{{LON}}" placeholder="21.0122" required></div>
            </div>

            <button type="button" class="btn-gps" onclick="getLocation()">Get current location</button>
            <p class="note" id="gps-note">Tip: On mobile browsers, geolocation is blocked over plain HTTP (http://192.168.4.1). Paste coordinates manually (e.g., from Google Maps).</p>
            <input type="submit" value="SAVE and START">
        </form>
    </div>
    <script>
        function getLocation() {
            const btn = document.querySelector('.btn-gps');
            const note = document.getElementById('gps-note');
            if (!window.isSecureContext) {
                note.innerText = "Browser blocks geolocation over HTTP (http://192.168.4.1). Please copy your coordinates from Google Maps and paste them above.";
                btn.innerText = "HTTP blocked - enter manually";
                return;
            }
            if (navigator.geolocation) {
                btn.innerText = "Looking for satellites...";
                navigator.geolocation.getCurrentPosition(function(position) {
                    document.getElementById('lat').value = position.coords.latitude.toFixed(6);
                    document.getElementById('lon').value = position.coords.longitude.toFixed(6);
                    btn.innerText = "Location OK!";
                    btn.style.backgroundColor = "#28a745";
                }, function() {
                    note.innerText = "Could not read GPS location. Please paste coordinates manually.";
                    btn.innerText = "Location unavailable";
                }, { enableHighAccuracy: true, timeout: 10000 });
            } else {
                note.innerText = "Geolocation is not supported in this browser. Please enter coordinates manually.";
            }
        }
    </script>
</body>
</html>
"""


def escape_html(value):
    text = str(value if value is not None else "")
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#39;")
    )


def unquote(string):
    """URL-decode a query parameter value with proper multi-byte UTF-8 handling."""
    s = string.replace("+", " ")
    out = bytearray()
    i = 0
    n = len(s)
    while i < n:
        ch = s[i]
        if ch == "%" and i + 2 < n:
            hex_part = s[i + 1 : i + 3]
            try:
                out.append(int(hex_part, 16))
                i += 3
                continue
            except ValueError:
                pass
        out.extend(ch.encode("utf-8"))
        i += 1
    try:
        return out.decode("utf-8")
    except Exception:
        return "".join(chr(b) for b in out)


def parse_query_params(request_line):
    """Safely parse GET query parameters without breaking on '=' inside values."""
    parts = request_line.split(" ")
    if len(parts) < 2 or "?" not in parts[1]:
        return {}
    query_string = parts[1].split("?", 1)[1]
    params = {}
    for item in query_string.split("&"):
        if "=" in item:
            key, val = item.split("=", 1)
            params[unquote(key)] = unquote(val)
    return params


def safe_float(raw, default=0.0):
    try:
        return float(str(raw).strip().replace(",", "."))
    except (ValueError, TypeError):
        return default


def load_existing_config(path="config.json"):
    try:
        with open(path, "r") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def start_ap_and_server():
    ap = network.WLAN(network.AP_IF)
    ap.active(False)
    time.sleep(0.5)
    ap.config(essid="picosetup", password="password")
    ap.ifconfig(("192.168.4.1", "255.255.255.0", "192.168.4.1", "8.8.8.8"))
    ap.active(True)

    while not ap.active():
        time.sleep(0.1)
    print("Go to: http://192.168.4.1 (WiFi: picosetup / password)")

    addr = socket.getaddrinfo("0.0.0.0", 80)[0][-1]
    s = socket.socket()
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(addr)
    s.listen(1)

    while True:
        cl, _ = s.accept()
        try:
            request = cl.recv(2048).decode("utf-8", "ignore")
            if not request:
                continue

            request_line = request.split("\r\n", 1)[0]

            if "GET /favicon.ico" in request_line:
                cl.send(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\n\r\n")
                continue

            if "GET /save" in request_line:
                params = parse_query_params(request_line)
                existing = load_existing_config()

                new_pwd = params.get("pwd", "")
                new_key = params.get("apikey", "").strip()

                config = {
                    "ssid": params.get("ssid", "").strip(),
                    "password": new_pwd if new_pwd != "" else existing.get("password", ""),
                    "api_url": params.get("api", "").strip(),
                    "api_key": new_key if new_key != "" else existing.get("api_key", ""),
                    "home_lat": safe_float(params.get("lat", existing.get("home_lat", 0.0)), 0.0),
                    "home_lon": safe_float(params.get("lon", existing.get("home_lon", 0.0)), 0.0),
                    "targets": existing.get(
                        "targets",
                        [{"id": 1, "name": "GPS"}, {"id": 3, "name": "APP"}],
                    ),
                }

                with open("config.json", "w") as f:
                    json.dump(config, f)

                response = (
                    "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n\r\n"
                    "<meta charset='UTF-8'><h2>Saved successfully!</h2><p>Pico W is restarting...</p>"
                )
                cl.send(response.encode("utf-8"))
                cl.close()
                time.sleep(2)
                machine.reset()
            else:
                cfg = load_existing_config()
                has_pwd = bool(cfg.get("password"))
                has_key = bool(cfg.get("api_key"))

                html_response = HTML_PAGE.replace("{{SSID}}", escape_html(cfg.get("ssid", "")))
                html_response = html_response.replace(
                    "{{PWD_PLACEHOLDER}}",
                    "Leave blank to keep current password" if has_pwd else "Enter Wi-Fi password",
                )
                html_response = html_response.replace("{{API}}", escape_html(cfg.get("api_url", "")))
                html_response = html_response.replace(
                    "{{KEY_PLACEHOLDER}}",
                    "Leave blank to keep current API key" if has_key else "Optional",
                )
                html_response = html_response.replace("{{LAT}}", escape_html(cfg.get("home_lat", "")))
                html_response = html_response.replace("{{LON}}", escape_html(cfg.get("home_lon", "")))

                response = "HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n\r\n" + html_response
                cl.send(response.encode("utf-8"))
        except Exception as e:
            print("Setup server error:", e)
            try:
                cl.send(b"HTTP/1.1 500 Internal Server Error\r\nContent-Type: text/plain\r\n\r\nError.")
            except Exception:
                pass
        finally:
            try:
                cl.close()
            except Exception:
                pass
