"""
network_monitor.py
Core network monitoring logic:
 - Get current network info (IP, gateway, hostname)
 - Ping sweep the local subnet to find live hosts
 - Read ARP table to map IP -> MAC
 - Measure latency
 - Detect known vs unknown (suspicious) devices
"""

import socket
import subprocess
import platform
import re
import ipaddress
import concurrent.futures
import psutil
import time

# ---- Configure your known/authorized devices here ----
# Match by MAC address (safer) or IP address.
KNOWN_DEVICES = {
    # "AA:BB:CC:DD:EE:FF": "My Laptop",
    # "192.168.1.10": "My Laptop",
}

OS_NAME = platform.system().lower()


# ---------------- NETWORK INFO ----------------

def get_local_ip():
    """Get this machine's local IP address (the one used to reach the internet)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = socket.gethostbyname(socket.gethostname())
    finally:
        s.close()
    return ip


def get_gateway():
    """Try to determine the default gateway IP."""
    try:
        gateways = psutil.net_if_addrs()
        # Fallback approach using 'ip route' / 'route' command
        if OS_NAME == "windows":
            out = subprocess.check_output("ipconfig", shell=True, text=True, errors="ignore")
            match = re.search(r"Default Gateway[ .]*: ([\d.]+)", out)
            if match:
                return match.group(1)
        else:
            out = subprocess.check_output("ip route 2>/dev/null || route -n get default 2>/dev/null",
                                           shell=True, text=True, errors="ignore")
            match = re.search(r"default via ([\d.]+)", out)
            if match:
                return match.group(1)
    except Exception:
        pass
    return "Unknown"


def get_subnet(local_ip):
    """Assume a /24 subnet based on local IP (common for home Wi-Fi)."""
    parts = local_ip.split(".")
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.{parts[2]}.0/24"
    return None


def get_network_info():
    hostname = socket.gethostname()
    local_ip = get_local_ip()
    gateway = get_gateway()

    status = "Connected" if local_ip and not local_ip.startswith("127.") else "Disconnected"

    return {
        "hostname": hostname,
        "local_ip": local_ip,
        "gateway": gateway,
        "subnet": get_subnet(local_ip),
        "status": status,
    }


# ---------------- PING ----------------

def ping_host(ip, timeout_ms=800):
    """
    Ping a single host. Returns (is_alive: bool, latency_ms: float or None)
    """
    if OS_NAME == "windows":
        cmd = ["ping", "-n", "1", "-w", str(timeout_ms), ip]
    else:
        timeout_s = max(1, int(timeout_ms / 1000))
        cmd = ["ping", "-c", "1", "-W", str(timeout_s), ip]

    try:
        start = time.time()
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                 text=True, timeout=(timeout_ms / 1000) + 1)
        elapsed = (time.time() - start) * 1000

        if result.returncode == 0:
            # Try to parse actual latency from output, fallback to measured elapsed time
            match = re.search(r"time[=<]([\d.]+)", result.stdout)
            latency = float(match.group(1)) if match else round(elapsed, 1)
            return True, latency
        return False, None
    except Exception:
        return False, None


# ---------------- ARP / MAC ----------------

def get_arp_table():
    """Return a dict {ip: mac} parsed from the system ARP table."""
    arp_map = {}
    try:
        if OS_NAME == "windows":
            out = subprocess.check_output("arp -a", shell=True, text=True, errors="ignore")
            for line in out.splitlines():
                match = re.match(r"\s*([\d.]+)\s+([0-9a-fA-F-]+)\s+\w+", line)
                if match:
                    ip = match.group(1)
                    mac = match.group(2).replace("-", ":").upper()
                    arp_map[ip] = mac
        else:
            out = subprocess.check_output("arp -a", shell=True, text=True, errors="ignore")
            for line in out.splitlines():
                match = re.search(r"\(([\d.]+)\) at ([0-9a-fA-F:]+)", line)
                if match:
                    ip = match.group(1)
                    mac = match.group(2).upper()
                    arp_map[ip] = mac
    except Exception:
        pass
    return arp_map


def get_hostname_for_ip(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except Exception:
        return "Unknown Device"


# ---------------- DEVICE CLASSIFICATION ----------------

def is_known(ip, mac):
    if mac and mac.upper() in KNOWN_DEVICES:
        return True, KNOWN_DEVICES[mac.upper()]
    if ip in KNOWN_DEVICES:
        return True, KNOWN_DEVICES[ip]
    return False, None


# ---------------- FULL SCAN ----------------

def scan_network(max_workers=50):
    """
    Ping-sweep the local /24 subnet, then cross-reference with the ARP table
    to build a list of live devices with IP, MAC, hostname, latency and
    known/unknown classification.
    """
    local_ip = get_local_ip()
    subnet = get_subnet(local_ip)
    devices = []

    if not subnet:
        return devices

    network = ipaddress.ip_network(subnet, strict=False)
    hosts = [str(h) for h in network.hosts()]

    live_hosts = {}

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_ip = {executor.submit(ping_host, ip): ip for ip in hosts}
        for future in concurrent.futures.as_completed(future_to_ip):
            ip = future_to_ip[future]
            try:
                alive, latency = future.result()
                if alive:
                    live_hosts[ip] = latency
            except Exception:
                continue

    arp_map = get_arp_table()

    for ip, latency in live_hosts.items():
        mac = arp_map.get(ip, "Unknown")
        name = get_hostname_for_ip(ip)
        known, known_name = is_known(ip, mac)
        display_name = known_name if known else name

        devices.append({
            "device_name": display_name,
            "ip_address": ip,
            "mac_address": mac,
            "latency": latency,
            "status": "Online",
            "known": known,
        })

    return devices
