"""
Module server+client
Each module runs a local server to receive forwarded messages from the main router
and a client that registers with the main router and can send messages via it.
"""

import socket
import threading
import json
import time
import argparse
import os
import queue
from datetime import datetime

LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
if not os.path.exists(LOG_DIR):
    os.makedirs(LOG_DIR, exist_ok=True)


def timestamp():
    return datetime.utcnow().isoformat() + "Z"


class Module:
    def __init__(
        self,
        name,
        host="127.0.0.1",
        port=6001,
        main_host="127.0.0.1",
        main_port=5000,
        interactive=False,
    ):
        self.name = name
        self.host = host
        self.port = port
        self.main_host = main_host
        self.main_port = main_port
        self.server_sock = None
        self.running = False
        self.data_file = os.path.join(LOG_DIR, f"{self.name}_data.txt")
        # inbox for real-time display
        self.inbox = queue.Queue()
        self.interactive_print = interactive

    def start_server(self):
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
                payload = raw.decode("utf-8").strip()
                try:
                    msg = json.loads(payload)
                except Exception:
                    msg = {"raw": payload}
                self._store_message(msg)
            finally:
                conn.close()

        def server_loop():
            self.server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.server_sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server_sock.bind((self.host, self.port))
            self.server_sock.listen(5)
            self.running = True
            print(f"{self.name} server listening on {self.host}:{self.port}")
            while self.running:
                try:
                    conn, addr = self.server_sock.accept()
                    t = threading.Thread(
                        target=handle_client, args=(conn, addr), daemon=True
                    )
                    t.start()
                except Exception:
                    break

        t = threading.Thread(target=server_loop, daemon=True)
        t.start()

    def stop(self):
        self.running = False
        try:
            if self.server_sock:
                self.server_sock.close()
        except Exception:
            pass

    def register_with_main(self):
        reg = {
            "type": "register",
            "name": self.name,
            "host": self.host,
            "port": self.port,
            "timestamp": timestamp(),
        }
        resp = self._send_to_main(reg)
        return resp

    def send_message(self, to, payload):
        msg = {
            "type": "message",
            "from": self.name,
            "to": to,
            "payload": payload,
            "timestamp": timestamp(),
        }
        return self._send_to_main(msg)

    def _send_to_main(self, obj):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(5)
            s.connect((self.main_host, self.main_port))
            data = json.dumps(obj).encode("utf-8")
            s.sendall(data)
            # read optional response
            try:
                resp_raw = b""
                while True:
                    chunk = s.recv(4096)
                    if not chunk:
                        break
                    resp_raw += chunk
                if resp_raw:
                    resp_obj = json.loads(resp_raw.decode("utf-8"))
                    if resp_obj.get("status") not in ("ok", "registered", "pending"):
                        print(f"{self.name}: main router response: {resp_obj}")
                    return resp_obj
            except Exception:
                pass
            finally:
                s.close()
        except Exception as e:
            print(f"{self.name}: error contacting main router: {e}")
            return None

    def _store_message(self, msg):
        entry = f"{timestamp()} {json.dumps(msg)}\n"
        with open(self.data_file, "a", encoding="utf-8") as f:
            f.write(entry)
        # push to inbox for real-time display
        try:
            self.inbox.put(msg)
        except Exception:
            pass
        if self.interactive_print:
            sender = msg.get("from", "<unknown>")
            payload = msg.get("payload")
            print(f"[{self.name} RECEIVED] from {sender}: {payload}")
        else:
            print(f"{self.name} stored message: {msg}")


def run_module(name, port, interactive=False):
    m = Module(name=name, port=port, interactive=interactive)
    m.start_server()
    time.sleep(0.2)

    # if interactive, start inbox printer
    printer_thread = None
    if interactive:

        def inbox_printer():
            while m.running:
                try:
                    msg = m.inbox.get(timeout=1)
                    sender = msg.get("from", "<unknown>")
                    payload = msg.get("payload")
                    print(f"[{m.name} RECEIVED] from {sender}: {payload}")
                except Exception:
                    continue

        printer_thread = threading.Thread(target=inbox_printer, daemon=True)
        printer_thread.start()

    # try to register repeatedly (main may not be up yet)
    for _ in range(10):
        resp = m.register_with_main()
        if resp:
            print(f"{name} registered with main: {resp}")
            break
        time.sleep(0.5)

    try:
        # simple interactive loop to send messages
        print(f"{name}: enter commands like 'send module2 Hello' or 'quit'")
        while True:
            cmd = input(f"{name}> ")
            if not cmd:
                continue
            parts = cmd.split(" ", 2)
            if parts[0] == "quit":
                break
            if parts[0] == "send" and len(parts) >= 3:
                to = parts[1]
                payload = parts[2]
                resp = m.send_message(to, payload)
                print(f"send response: {resp}")
            else:
                print("unknown command")
    except KeyboardInterrupt:
        pass
    finally:
        m.stop()
        # let printer exit
        time.sleep(0.1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="print incoming messages and enable chat prompt",
    )
    args = parser.parse_args()
    run_module(args.name, args.port, interactive=args.interactive)
