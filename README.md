# Wi-Fi Network Monitoring System

Flask + SQLite based dashboard jo aapke local Wi-Fi network ko monitor karta hai:
connected devices, ping latency, unknown device alerts, aur history — sab ek web
dashboard mein.

## ⚠ Important
Sirf apne khud ke / authorized network par scan karein. Kisi doosre ke network ko
scan karna illegal/unethical ho sakta hai.

## 📁 Structure
```
WiFi-Network-Monitoring/
├── app.py                 # Flask app + background monitor thread
├── network_monitor.py     # Ping, ARP/MAC scan, network info
├── database.py             # SQLite tables & queries
├── requirements.txt
├── templates/
│   ├── base.html
│   ├── index.html          # Dashboard
│   ├── devices.html
│   ├── alerts.html
│   └── history.html
├── static/
│   ├── style.css
│   └── script.js
└── database/
    └── network.db           # auto-created on first run
```

## 🚀 Setup & Run

1. Python 3.9+ install hona chahiye.

2. Dependencies install karo:
```bash
pip install -r requirements.txt
```

3. App run karo:
```bash
python app.py
```

4. Browser mein kholo:
```
http://127.0.0.1:5000
```

App start hote hi ek background thread har 30 seconds (SCAN_INTERVAL_SECONDS,
`app.py` mein set kar sakte ho) mein network scan karega aur database update
karega. Dashboard par "Scan Now" button se turant scan bhi trigger kar sakte ho.

## 🔧 Known Devices Configure Karna (optional)

`network_monitor.py` file mein `KNOWN_DEVICES` dictionary hai — apne devices ke
MAC ya IP address wahan add kar do taaki wo "unknown" alert mein na aayein:

```python
KNOWN_DEVICES = {
    "AA:BB:CC:DD:EE:FF": "My Laptop",
    "192.168.1.10": "My Phone",
}
```

## 🧩 Modules
1. **Network Information** — `get_network_info()` (IP, hostname, gateway)
2. **Device Detection** — `scan_network()` (ping sweep + ARP table)
3. **Network Performance** — `ping_host()` (latency measurement)
4. **Suspicious Device Detection** — `is_known()` classification
5. **Alerts** — `database.add_alert()` (unknown device / disconnect / high latency)
6. **Web Dashboard** — Flask routes + Bootstrap + Chart.js

## 📝 Notes
- Windows, macOS aur Linux teeno par kaam karta hai (ping/arp commands OS ke
  hisaab se auto-detect hote hain).
- Root/admin permission ki zaroorat nahi (simple ping + system arp table use
  karta hai; raw-socket scapy scanning is version mein include nahi hai, agar
  chahiye to future enhancement ke roop mein add kiya ja sakta hai).
- Email/SMS alerts abhi include nahi hain — dashboard alerts hi hain, jaisa
  original plan mein bhi bola gaya tha (future enhancement).
