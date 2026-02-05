import unittest
import threading
import time
import socket
import os
import json
from main import start_main_server, MAIN_HOST, MAIN_PORT
from module1 import Module as Module1
from module2 import Module as Module2

LOG_DIR = os.path.join(os.path.dirname(__file__), "..", "logs")
LOG_DIR = os.path.abspath(LOG_DIR)


class TestMainRouter(unittest.TestCase):
    def setUp(self):
        self.stop_event = threading.Event()
        self.server_thread = threading.Thread(
            target=start_main_server,
            kwargs={"spawn_modules": False, "stop_event": self.stop_event},
            daemon=True,
        )
        self.server_thread.start()
        time.sleep(0.2)

    def tearDown(self):
        self.stop_event.set()
        time.sleep(0.1)

    def test_invalid_json(self):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.connect((MAIN_HOST, MAIN_PORT))
        s.sendall(b"not a json")
        # read response
        resp = b""
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            resp += chunk
        s.close()
        self.assertTrue(resp)
        obj = json.loads(resp.decode("utf-8"))
        self.assertEqual(obj.get("status"), "error")
        self.assertIn("invalid JSON", obj.get("error", ""))

    def test_routing_flow(self):
        m1 = Module1(name="module1_test", port=6101)
        m2 = Module2(name="module2_test", port=6102)
        m1.start_server()
        m2.start_server()
        time.sleep(0.1)
        r1 = m1.register_with_main()
        r2 = m2.register_with_main()
        # ensure registered
        self.assertIsNotNone(r1)
        self.assertIsNotNone(r2)

        resp = m1.send_message("module2_test", "unit test payload")
        self.assertIsNotNone(resp)
        # allowed statuses: pending (if registration not processed yet) or ok
        self.assertIn(resp.get("status"), ("ok", "pending"))

        # check module2 data file
        data_file = os.path.join(LOG_DIR, "module2_test_data.txt")
        # give it some time
        time.sleep(0.2)
        if os.path.exists(data_file):
            with open(data_file, "r", encoding="utf-8") as f:
                lines = f.readlines()
            self.assertTrue(any("unit test payload" in ln for ln in lines))
        else:
            # pending case is acceptable
            self.assertTrue(resp.get("status") == "pending")


if __name__ == "__main__":
    unittest.main()
