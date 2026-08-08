"""
app.py
Flask Wi-Fi Network Monitoring Dashboard
Run: python app.py
Then open: http://127.0.0.1:5000
"""

from flask import Flask, render_template, jsonify
import threading
import time

import database as db
import network_monitor as nm

app = Flask(__name__)

# ---------------- CONFIG ----------------
SCAN_INTERVAL_SECONDS = 30       # how often background scan runs
HIGH_LATENCY_THRESHOLD_MS = 100  # alert if latency crosses this
GATEWAY_PING_TIMEOUT_MS = 1000

monitor_state = {
    "network_status": "Unknown",
    "latency": None,
    "last_scan": None,
}


# ---------------- BACKGROUND MONITOR ----------------

def run_scan_cycle():
    """One full monitoring cycle: check internet, scan LAN, save data, raise alerts."""
    info = nm.get_network_info()
    gateway = info.get("gateway")

    # 1. Check gateway / internet reachability
    if gateway and gateway != "Unknown":
        alive, latency = nm.ping_host(gateway, timeout_ms=GATEWAY_PING_TIMEOUT_MS)
    else:
        alive, latency = nm.ping_host("8.8.8.8", timeout_ms=GATEWAY_PING_TIMEOUT_MS)

    network_status = "Connected" if alive else "Disconnected"
    monitor_state["network_status"] = network_status
    monitor_state["latency"] = latency
    monitor_state["last_scan"] = time.strftime("%Y-%m-%d %H:%M:%S")

    db.add_history(network_status, latency if latency else 0)

    if not alive:
        db.add_alert("Network Disconnected", gateway or "N/A", "Network/Internet appears to be down.")
    elif latency and latency > HIGH_LATENCY_THRESHOLD_MS:
        db.add_alert("High Latency", gateway or "N/A", f"High latency detected: {latency} ms")

    # 2. Scan connected devices
    devices = nm.scan_network()
    active_ips = []

    existing_ips = {d["ip_address"] for d in db.get_all_devices()}

    for device in devices:
        active_ips.append(device["ip_address"])
        db.upsert_device(
            device_name=device["device_name"],
            ip_address=device["ip_address"],
            mac_address=device["mac_address"],
            status="Online",
            known=1 if device["known"] else 0,
        )

        # New unknown device alert
        if not device["known"] and device["ip_address"] not in existing_ips:
            db.add_alert("Unknown Device", device["ip_address"],
                         f"New/unknown device detected on network (MAC: {device['mac_address']})")

    # 3. Mark devices not seen this scan as offline
    db.mark_offline_except(active_ips)


def background_loop():
    while True:
        try:
            run_scan_cycle()
        except Exception as e:
            print(f"[Monitor Error] {e}")
        time.sleep(SCAN_INTERVAL_SECONDS)


# ---------------- ROUTES: PAGES ----------------

@app.route("/")
def index():
    info = nm.get_network_info()
    devices = db.get_all_devices()
    online_count = db.get_device_count("Online")
    total_count = db.get_device_count()
    alerts = db.get_recent_alerts(limit=5)

    return render_template(
        "index.html",
        info=info,
        monitor_state=monitor_state,
        devices=devices[:6],
        online_count=online_count,
        total_count=total_count,
        alerts=alerts,
    )


@app.route("/devices")
def devices_page():
    devices = db.get_all_devices()
    return render_template("devices.html", devices=devices)


@app.route("/alerts")
def alerts_page():
    alerts = db.get_recent_alerts(limit=100)
    return render_template("alerts.html", alerts=alerts)


@app.route("/history")
def history_page():
    history = db.get_history(limit=100)
    return render_template("history.html", history=history)


# ---------------- ROUTES: API (used by dashboard JS for auto-refresh) ----------------

@app.route("/api/status")
def api_status():
    info = nm.get_network_info()
    return jsonify({
        "network_status": monitor_state["network_status"] or info["status"],
        "latency": monitor_state["latency"],
        "last_scan": monitor_state["last_scan"],
        "local_ip": info["local_ip"],
        "gateway": info["gateway"],
        "online_devices": db.get_device_count("Online"),
        "total_devices": db.get_device_count(),
    })


@app.route("/api/devices")
def api_devices():
    return jsonify(db.get_all_devices())


@app.route("/api/alerts")
def api_alerts():
    return jsonify(db.get_recent_alerts(limit=20))


@app.route("/api/history")
def api_history():
    return jsonify(db.get_history(limit=50))


@app.route("/api/scan-now", methods=["POST"])
def api_scan_now():
    """Trigger an immediate scan cycle on demand (from the dashboard button)."""
    try:
        run_scan_cycle()
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


# ---------------- MAIN ----------------

if __name__ == "__main__":
    db.init_db()

    # Run one scan immediately at startup, then start background thread
    monitor_thread = threading.Thread(target=background_loop, daemon=True)
    monitor_thread.start()

    app.run(debug=True, host="0.0.0.0", port=5000)
