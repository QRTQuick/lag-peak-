"""Demo script that starts the main router (no subprocess modules), spins up two Module instances,
registers them with main and sends a message to demonstrate routing and logging.
"""

import time
import threading
import os
import sys
from main import start_main_server, MAIN_HOST, MAIN_PORT
from module1 import Module as Module1
from module2 import Module as Module2
from datetime import datetime

LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")


def timestamp():
    return datetime.utcnow().isoformat() + "Z"


def run_demo():
    stop_event = threading.Event()
    server_thread = threading.Thread(
        target=start_main_server,
        kwargs={"spawn_modules": False, "stop_event": stop_event},
        daemon=True,
    )
    server_thread.start()
    time.sleep(0.5)

    m1 = Module1(name="module1", port=6001)
    m2 = Module2(name="module2", port=6002)
    m1.start_server()
    m2.start_server()
    # enable local printing so we see messages here
    m1.interactive_print = True
    m2.interactive_print = True
    time.sleep(0.1)

    # register
    r1 = m1.register_with_main()
    r2 = m2.register_with_main()
    print("register responses:", r1, r2)

    # m1 -> m2
    resp = m1.send_message("module2", "Hello from demo (m1->m2)")
    print("m1 send response:", resp)
    time.sleep(0.2)

    # read from m2.inbox and reply
    try:
        msg = m2.inbox.get(timeout=1)
        print("m2 inbox saw message, replying...")
        m2.send_message("module1", "Hi m1, got your message (m2->m1)")
    except Exception:
        print("m2 did not receive message yet")

    time.sleep(0.2)

    # show module1 inbox
    try:
        msg = m1.inbox.get(timeout=1)
        print("m1 received reply:", msg)
    except Exception:
        print("m1 did not receive reply")

    # also show file logs
    for fname in ("module1_data.txt", "module2_data.txt"):
        p = os.path.join(LOG_DIR, fname)
        print(f"--- last lines of {p} ---")
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8") as f:
                lines = f.readlines()
            for ln in lines[-5:]:
                print(ln.strip())
        else:
            print("not found")

    # shutdown
    stop_event.set()
    time.sleep(0.2)
    print("demo finished")


if __name__ == "__main__":
    run_demo()
