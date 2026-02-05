"""
Main router server. Starts only when executed. It will spawn module processes
so modules are activated only when main server is on. Main receives registrations
and messages and routes messages to target module servers. Activity is logged
in logs/main_activity.log and per-module data files are updated by main when routing.
"""

import socket
import threading
import json
import time
import os
import subprocess
import sys
from datetime import datetime

LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR, exist_ok=True)
MAIN_LOG = os.path.join(LOG_DIR, "main_activity.log")

MODULES = [
    ("module1", 6001),
    ("module2", 6002),
    ("module3", 6003),
    ("module4", 6004),
    ("module5", 6005),
    ("module6", 6006),
]

MAIN_HOST = "127.0.0.1"
MAIN_PORT = 5000

registry_lock = threading.Lock()
registry = {}  # name -> {'host':host, 'port':port, 'last_seen':ts}

pending_dir = os.path.join(LOG_DIR, "pending")
if not os.path.exists(pending_dir):
    os.makedirs(pending_dir, exist_ok=True)


def timestamp():
    return datetime.utcnow().isoformat() + "Z"


def log_main(entry):
    line = f"{timestamp()} {entry}\n"
    with open(MAIN_LOG, "a", encoding="utf-8") as f:
        f.write(line)
    print("MAIN:", entry)


def validate_request(obj):
    """Validate incoming request object.
    Returns (True, None) if OK, else (False, 'error message').
    """
    if not isinstance(obj, dict):
        return False, "payload must be a JSON object"
    t = obj.get("type")
    if t == "register":
        name = obj.get("name")
        host = obj.get("host")
        port = obj.get("port")
        if not name or not isinstance(name, str):
            return False, "register: 'name' is required and must be a string"
        if not host or not isinstance(host, str):
            return False, "register: 'host' is required and must be a string"
        if not isinstance(port, int):
            return False, "register: 'port' is required and must be an integer"
        return True, None
    elif t == "message":
        if not obj.get("from") or not isinstance(obj.get("from"), str):
            return False, "message: 'from' is required and must be a string"
        if not obj.get("to") or not isinstance(obj.get("to"), str):
            return False, "message: 'to' is required and must be a string"
        # payload can be any JSON type; no strict validation here
        return True, None
    else:
        return False, "unknown 'type' field"


def route_message(msg):
    # basic validation
    ok, err = validate_request(msg)
    if not ok:
        log_main(f"validation failed for message: {err}")
        return {"status": "error", "error": err}

    to = msg.get("to")
    from_ = msg.get("from")
    payload = msg.get("payload")
    entry = f"route: {from_} -> {to}: {payload}"
    log_main(entry)

    with registry_lock:
        info = registry.get(to)
    if not info:
        # store pending
        pending_file = os.path.join(pending_dir, f"{to}_pending.txt")
        with open(pending_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(msg) + "\n")
        log_main(f"stored pending for {to}")
        return {"status": "pending", "reason": "recipient not registered"}

    # forward to module's server
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5)
        s.connect((info["host"], info["port"]))
        s.sendall(json.dumps(msg).encode("utf-8"))
        s.close()
        # also append to module data file to keep centralized record
        data_file = os.path.join(LOG_DIR, f"{to}_data.txt")
        with open(data_file, "a", encoding="utf-8") as f:
            f.write(f"{timestamp()} {json.dumps(msg)}\n")
        log_main(f"forwarded message to {to}")
        return {"status": "ok"}
    except Exception as e:
        log_main(f"failed to forward to {to}: {e}")
        return {"status": "error", "reason": str(e)}


def handle_client(conn, addr):
    try:
        raw = b""
        while True:
            chunk = conn.recv(4096)
            if not chunk:
                break
            raw += chunk
        if not raw:
            return
        try:
            obj = json.loads(raw.decode("utf-8"))
        except Exception:
            log_main("invalid JSON received")
            conn.sendall(
                json.dumps({"status": "error", "error": "invalid JSON"}).encode("utf-8")
            )
            return

        ok, err = validate_request(obj)
        if not ok:
            log_main(f"validation failed: {err}")
            conn.sendall(json.dumps({"status": "error", "error": err}).encode("utf-8"))
            return

        t = obj.get("type")
        if t == "register":
            name = obj.get("name")
            host = obj.get("host")
            port = obj.get("port")
            with registry_lock:
                registry[name] = {"host": host, "port": port, "last_seen": timestamp()}
            log_main(f"registered {name} at {host}:{port}")
            resp = {"status": "registered"}
            conn.sendall(json.dumps(resp).encode("utf-8"))
            # deliver any pending messages
            pending_file = os.path.join(pending_dir, f"{name}_pending.txt")
            if os.path.exists(pending_file):
                with open(pending_file, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                for line in lines:
                    try:
                        msg = json.loads(line.strip())
                        route_message(msg)
                    except Exception:
                        pass
                os.remove(pending_file)
        elif t == "message":
            # route
            resp = route_message(obj)
            conn.sendall(json.dumps(resp).encode("utf-8"))
        else:
            # shouldn't reach here due to validation, but keep safe fallback
            log_main(f"unknown message type: {t}")
            conn.sendall(
                json.dumps({"status": "error", "error": "unknown type"}).encode("utf-8")
            )
    except Exception as e:
        log_main(f"error handling client: {e}")
    finally:
        try:
            conn.close()
        except Exception:
            pass


def start_main_server(spawn_modules=True, stop_event=None):
    # start listening socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((MAIN_HOST, MAIN_PORT))
    s.listen(10)
    s.settimeout(1.0)
    log_main(f"main router listening on {MAIN_HOST}:{MAIN_PORT}")

    # spawn modules (they will register back)
    procs = []
    if spawn_modules:
        for name, port in MODULES:
            cmd = [
                sys.executable,
                os.path.join(os.path.dirname(__file__), f"{name}.py"),
                "--name",
                name,
                "--port",
                str(port),
            ]
            log_main(f"spawning {name}: {' '.join(cmd)}")
            p = subprocess.Popen(cmd)
            procs.append(p)
        log_main("spawned modules")

    try:
        while True:
            if stop_event and stop_event.is_set():
                log_main("stop_event set, shutting down main server")
                break
            try:
                conn, addr = s.accept()
            except socket.timeout:
                continue
            t = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            t.start()
    except KeyboardInterrupt:
        log_main("shutting down main server (KeyboardInterrupt)")
    finally:
        s.close()
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass


if __name__ == "__main__":
    start_main_server(spawn_modules=True)
