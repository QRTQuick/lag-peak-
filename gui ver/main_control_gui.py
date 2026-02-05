"""
Main control GUI to start/stop the main router, spawn module GUI windows, and view logs.
Run with:
    python run_main_gui.py
"""

import os
import sys
import threading
import time
import subprocess
import tkinter as tk
from tkinter import messagebox, filedialog, font
from datetime import datetime

# ensure project root in sys.path
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import main as main_server

VINTAGE_BG = "#f5e6c1"
PANEL_BG = "#efe1c6"
ACCENT = "#8b5a2b"
ACCENT_HOVER = "#a36a3c"
FONT = ("Courier New", 11)


def choose_vintage_font(root):
    try:
        families = list(font.families(root))
    except Exception:
        families = []
    prefs = [
        "Press Start 2P",
        "VT323",
        "Courier New",
        "Lucida Console",
        "Fixedsys",
        "Monaco",
    ]
    for p in prefs:
        if p in families:
            return p
    return FONT[0]


def make_vintage_icon(size=16):
    w = size
    h = size
    bg_rgb = (255, 250, 240)
    accent_rgb = (139, 90, 43)
    ppm_lines = [f"P3 {w} {h} 255"]
    for y in range(h):
        row = []
        for x in range(w):
            if w // 4 <= x < 3 * w // 4 and h // 4 <= y < 3 * h // 4:
                r, g, b = accent_rgb
            else:
                r, g, b = bg_rgb
            row.append(f"{r} {g} {b}")
        ppm_lines.append(" ".join(row))
    ppm = "\n".join(ppm_lines)
    try:
        return tk.PhotoImage(data=ppm)
    except Exception:
        return tk.PhotoImage(width=size, height=size)


MODULES = main_server.MODULES
LOG_DIR = (
    os.path.join(os.path.dirname(ROOT), "logs")
    if os.path.isdir(os.path.join(ROOT, "logs"))
    else os.path.join(ROOT, "logs")
)
MAIN_LOG = os.path.join(LOG_DIR, "main_activity.log")


class MainControlGUI:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Main Control — Vintage")
        self.root.configure(bg=VINTAGE_BG)
        self.root.geometry("780x520")

        # choose best font available
        family = choose_vintage_font(self.root)
        self.FONT = (family, 11)

        # set window icon
        try:
            win_icon = make_vintage_icon(20)
            self.root.iconphoto(False, win_icon)
            self._win_icon = win_icon
        except Exception:
            pass

        header_icon = make_vintage_icon(22)
        header = tk.Label(
            self.root,
            text="  Main Router Control",
            bg=PANEL_BG,
            fg=ACCENT,
            font=(family, 16, "bold"),
            relief="groove",
            bd=4,
            padx=8,
            pady=6,
            image=header_icon,
            compound="left",
        )
        header.image = header_icon
        header.pack(padx=12, pady=(12, 6), fill="x")

        ctrl_frame = tk.Frame(self.root, bg=VINTAGE_BG)
        ctrl_frame.pack(fill="x", padx=12, pady=6)

        self.start_btn = tk.Button(
            ctrl_frame,
            text="Start Main",
            font=self.FONT,
            bg=ACCENT,
            fg="white",
            command=self.start_main,
            activebackground=ACCENT_HOVER,
        )
        self.start_btn.pack(side="left", padx=6)
        self.stop_btn = tk.Button(
            ctrl_frame,
            text="Stop Main",
            font=self.FONT,
            command=self.stop_main,
            state="disabled",
            activebackground=ACCENT_HOVER,
        )
        self.stop_btn.pack(side="left", padx=6)

        # hover effects
        self.start_btn.bind("<Enter>", lambda e: self.start_btn.config(bg=ACCENT_HOVER))
        self.start_btn.bind("<Leave>", lambda e: self.start_btn.config(bg=ACCENT))
        self.stop_btn.bind("<Enter>", lambda e: self.stop_btn.config(bg=ACCENT_HOVER))
        self.stop_btn.bind("<Leave>", lambda e: self.stop_btn.config(bg="#f0f0f0"))

        self.spawn_label = tk.Label(
            ctrl_frame, text="Spawn GUI:", bg=VINTAGE_BG, font=FONT
        )
        self.spawn_label.pack(side="left", padx=(12, 4))

        self.module_var = tk.StringVar(value=MODULES[0][0])
        module_names = [m[0] for m in MODULES]
        self.module_menu = tk.OptionMenu(ctrl_frame, self.module_var, *module_names)
        self.module_menu.config(font=FONT)
        self.module_menu.pack(side="left", padx=4)

        self.spawn_btn = tk.Button(
            ctrl_frame,
            text="Spawn",
            font=self.FONT,
            command=self.spawn_module_gui,
            activebackground=ACCENT_HOVER,
        )
        self.spawn_btn.pack(side="left", padx=6)
        self.spawn_btn.bind("<Enter>", lambda e: self.spawn_btn.config(bg=ACCENT_HOVER))
        self.spawn_btn.bind("<Leave>", lambda e: self.spawn_btn.config(bg="#f0f0f0"))

        self.refresh_btn = tk.Button(
            ctrl_frame, text="Refresh", font=FONT, command=self.refresh_status
        )
        self.refresh_btn.pack(side="right", padx=6)

        # middle: registry and process list
        mid = tk.Frame(self.root, bg=VINTAGE_BG)
        mid.pack(fill="both", padx=12, pady=6, expand=True)

        left = tk.Frame(mid, bg=VINTAGE_BG)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))

        tk.Label(left, text="Registry", bg=VINTAGE_BG, font=(FONT[0], 13, "bold")).pack(
            anchor="w"
        )
        self.registry_list = tk.Listbox(left, font=FONT)
        self.registry_list.pack(fill="both", expand=True, pady=6)

        right = tk.Frame(mid, bg=VINTAGE_BG)
        right.pack(side="left", fill="both", expand=True, padx=(6, 0))

        tk.Label(
            right, text="Spawned GUIs", bg=VINTAGE_BG, font=(FONT[0], 13, "bold")
        ).pack(anchor="w")
        self.proc_list = tk.Listbox(right, font=FONT)
        self.proc_list.pack(fill="both", expand=True, pady=6)
        self.kill_btn = tk.Button(
            right,
            text="Terminate Selected GUI",
            font=FONT,
            command=self.terminate_selected_proc,
        )
        self.kill_btn.pack(pady=6)

        # bottom: logs
        bottom = tk.Frame(self.root, bg=VINTAGE_BG)
        bottom.pack(fill="both", padx=12, pady=(6, 12), expand=True)

        tk.Label(
            bottom,
            text="Main Activity Log (tail)",
            bg=VINTAGE_BG,
            font=(FONT[0], 13, "bold"),
        ).pack(anchor="w")
        self.log_text = tk.Text(
            bottom, font=("Courier New", 10), height=10, bg="#fffaf0"
        )
        self.log_text.pack(fill="both", expand=True, pady=6)

        footer = tk.Frame(self.root, bg=VINTAGE_BG)
        footer.pack(fill="x", padx=12, pady=(0, 12))
        tk.Button(
            footer, text="Open Logs Folder", font=FONT, command=self.open_logs
        ).pack(side="left")
        tk.Button(footer, text="Quit", font=FONT, command=self.quit).pack(side="right")

        # internal state
        self.main_thread = None
        self.stop_event = None
        self.spawned = {}  # name -> Popen

        # periodic refresh
        self.root.after(1000, self.periodic_refresh)

    def start_main(self):
        if self.main_thread and self.main_thread.is_alive():
            messagebox.showinfo("Main", "Main server already running")
            return
        self.stop_event = threading.Event()
        self.main_thread = threading.Thread(
            target=main_server.start_main_server,
            kwargs={"spawn_modules": False, "stop_event": self.stop_event},
            daemon=True,
        )
        self.main_thread.start()
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.refresh_status()

    def stop_main(self):
        if self.stop_event:
            self.stop_event.set()
            # give it a moment
            time.sleep(0.5)
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.refresh_status()

    def spawn_module_gui(self):
        name = self.module_var.get()
        port = dict(MODULES)[name]
        cmd = [
            sys.executable,
            os.path.join(ROOT, "run_gui.py"),
            "--name",
            name,
            "--port",
            str(port),
        ]
        p = subprocess.Popen(cmd)
        self.spawned[name] = self.spawned.get(name, []) + [p]
        self.refresh_status()

    def terminate_selected_proc(self):
        sel = self.proc_list.curselection()
        if not sel:
            return
        idx = sel[0]
        line = self.proc_list.get(idx)
        # line format: 'moduleX - PID 12345'
        parts = line.split("PID")
        if len(parts) < 2:
            return
        pid = int(parts[1].strip())
        try:
            subprocess.Popen(["taskkill", "/F", "/PID", str(pid)])
        except Exception:
            try:
                os.kill(pid, 9)
            except Exception:
                pass
        # clean from spawned map
        for name, procs in list(self.spawned.items()):
            self.spawned[name] = [p for p in procs if p.poll() is None]
            if not self.spawned[name]:
                del self.spawned[name]
        self.refresh_status()

    def refresh_status(self):
        # registry
        self.registry_list.delete(0, "end")
        with main_server.registry_lock:
            for name, info in main_server.registry.items():
                self.registry_list.insert(
                    "end",
                    f"{name} @ {info['host']}:{info['port']} (last {info['last_seen']})",
                )

        # processes
        self.proc_list.delete(0, "end")
        for name, procs in self.spawned.items():
            for p in procs:
                status = "running" if p.poll() is None else f"exited({p.returncode})"
                self.proc_list.insert("end", f"{name} - PID {p.pid} - {status}")

        # logs
        self.log_text.delete("1.0", "end")
        tail = self.tail_file(MAIN_LOG, 200)
        self.log_text.insert("end", tail)

    def periodic_refresh(self):
        self.refresh_status()
        self.root.after(1000, self.periodic_refresh)

    def tail_file(self, path, n=200):
        if not os.path.exists(path):
            return "(no log yet)"
        try:
            with open(path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            return "".join(lines[-n:])
        except Exception as e:
            return f"error reading log: {e}"

    def open_logs(self):
        folder = os.path.abspath(LOG_DIR)
        if sys.platform == "win32":
            subprocess.Popen(["explorer", folder])
        else:
            subprocess.Popen(["xdg-open", folder])

    def quit(self):
        if messagebox.askokcancel("Quit", "Stop main server and exit?"):
            try:
                if self.stop_event:
                    self.stop_event.set()
                for procs in self.spawned.values():
                    for p in procs:
                        try:
                            p.terminate()
                        except Exception:
                            pass
            finally:
                self.root.destroy()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    gui = MainControlGUI()
    gui.run()
