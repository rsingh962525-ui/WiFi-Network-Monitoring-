"""
database.py
SQLite database handling for Wi-Fi Network Monitoring System
Tables: devices, alerts, network_history
"""

import sqlite3
import os
from datetime import datetime

DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "database")
DB_PATH = os.path.join(DB_DIR, "network.db")


def get_connection():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist."""
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS devices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_name TEXT,
            ip_address TEXT UNIQUE,
            mac_address TEXT,
            status TEXT,
            known INTEGER DEFAULT 0,
            last_seen TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            alert_type TEXT,
            ip_address TEXT,
            message TEXT,
            timestamp TEXT
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS network_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            network_status TEXT,
            latency REAL,
            timestamp TEXT
        )
    """)

    conn.commit()
    conn.close()


# ---------------- DEVICES ----------------

def upsert_device(device_name, ip_address, mac_address, status, known=0):
    """Insert a new device or update it if IP already exists."""
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cur.execute("SELECT id FROM devices WHERE ip_address = ?", (ip_address,))
    row = cur.fetchone()

    if row:
        cur.execute("""
            UPDATE devices
            SET device_name = ?, mac_address = ?, status = ?, last_seen = ?
            WHERE ip_address = ?
        """, (device_name, mac_address, status, now, ip_address))
    else:
        cur.execute("""
            INSERT INTO devices (device_name, ip_address, mac_address, status, known, last_seen)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (device_name, ip_address, mac_address, status, known, now))

    conn.commit()
    conn.close()


def mark_offline_except(active_ips):
    """Mark any device not in active_ips as Offline."""
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cur.execute("SELECT ip_address FROM devices")
    all_ips = [r["ip_address"] for r in cur.fetchall()]

    for ip in all_ips:
        if ip not in active_ips:
            cur.execute("UPDATE devices SET status = 'Offline' WHERE ip_address = ?", (ip,))

    conn.commit()
    conn.close()


def get_all_devices():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM devices ORDER BY status ASC, ip_address ASC")
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def get_device_count(status=None):
    conn = get_connection()
    cur = conn.cursor()
    if status:
        cur.execute("SELECT COUNT(*) as c FROM devices WHERE status = ?", (status,))
    else:
        cur.execute("SELECT COUNT(*) as c FROM devices")
    count = cur.fetchone()["c"]
    conn.close()
    return count


# ---------------- ALERTS ----------------

def add_alert(alert_type, ip_address, message):
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("""
        INSERT INTO alerts (alert_type, ip_address, message, timestamp)
        VALUES (?, ?, ?, ?)
    """, (alert_type, ip_address, message, now))
    conn.commit()
    conn.close()


def get_recent_alerts(limit=50):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows


def alert_exists_recent(ip_address, alert_type, within_last=1):
    """Avoid duplicate alert spam - check if same alert exists recently."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT * FROM alerts
        WHERE ip_address = ? AND alert_type = ?
        ORDER BY id DESC LIMIT 1
    """, (ip_address, alert_type))
    row = cur.fetchone()
    conn.close()
    return row is not None


# ---------------- NETWORK HISTORY ----------------

def add_history(network_status, latency):
    conn = get_connection()
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("""
        INSERT INTO network_history (network_status, latency, timestamp)
        VALUES (?, ?, ?)
    """, (network_status, latency, now))
    conn.commit()
    conn.close()


def get_history(limit=50):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM network_history ORDER BY id DESC LIMIT ?", (limit,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    rows.reverse()  # chronological order for graphs
    return rows
