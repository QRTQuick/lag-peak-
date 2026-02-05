"""
Vintage-style Tkinter GUI for a module client (moved into `gui ver` folder).
Run with:
    python run_gui.py --name module1 --port 6001

This script adjusts sys.path so it can import the project's modules when run from the folder.
"""

import os
import sys

# ensure project root is importable when running from this subfolder
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import argparse
import threading
import time
import tkinter as tk
from tkinter import ttk, font, messagebox
from module1 import Module

# design tokens
VINTAGE_BG = "#f5e6c1"  # light paper
PANEL_BG = "#efe1c6"
ACCENT = "#8b5a2b"  # brown accent
ACCENT_HOVER = "#a36a3c"
FONT_FAMILY = "Courier New"


def choose_vintage_font(root):
    """Pick the best available vintage font from a preference list."""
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
    # fallback
    return FONT_FAMILY


def make_vintage_icon(size=16, bg_color="#fffaf0"):
    """Create a tiny vintage-style icon (PPM) and return a PhotoImage."""
    # simple PPM: background with a darker square in the middle
    w = size
    h = size
    bg_rgb = (255, 250, 240)  # light
    accent_rgb = (139, 90, 43)  # brown
    ppm_lines = [f"P3 {w} {h} 255"]
    for y in range(h):
        row = []
        for x in range(w):
            # center square
            if w // 4 <= x < 3 * w // 4 and h // 4 <= y < 3 * h // 4:
                r, g, b = accent_rgb
            else:
                r, g, b = bg_rgb
            row.append(f"{r} {g} {b}")
        ppm_lines.append(" ".join(row))
    ppm = "\n".join(ppm_lines)
    try:
        img = tk.PhotoImage(data=ppm)
        return img
    except Exception:
        # fallback to empty image
        return tk.PhotoImage(width=size, height=size)


class VintageModuleGUI:
    def __init__(self, module: Module):
        self.module = module
        self.root = tk.Tk()
        self.root.title(f"Vintage Chat — {self.module.name}")
        self.root.configure(bg=VINTAGE_BG)
        # pick best font available
        family = choose_vintage_font(self.root)
        self.font = (family, 11)
        self.header_font = (family, 14, "bold")

        # window icon
        try:
            icon = make_vintage_icon(16)
            self.root.iconphoto(False, icon)
            # keep reference
            self._win_icon = icon
        except Exception:
            pass

        # Header with small icon
        header_icon = make_vintage_icon(20)
        header = tk.Label(
            self.root,
            text="  Vintage Messenger",
            bg=PANEL_BG,
            fg=ACCENT,
            font=self.header_font,
            relief="groove",
            bd=4,
            padx=8,
            pady=6,
            image=header_icon,
            compound="left",
        )
        header.image = header_icon
        header.pack(padx=12, pady=(12, 6), fill="x")

        # Message display
        frame = tk.Frame(self.root, bg=VINTAGE_BG, bd=4, relief="ridge")
        frame.pack(padx=12, pady=6, fill="both", expand=True)

        self.msg_list = tk.Listbox(
            frame,
            font=self.font,
            bg="#fffaf0",
            fg="#000000",
            selectbackground="#f3e2b2",
        )
        self.msg_list.pack(side="left", fill="both", expand=True, padx=(6, 0), pady=6)
        scrollbar = tk.Scrollbar(frame, command=self.msg_list.yview)
        scrollbar.pack(side="right", fill="y", pady=6, padx=(0, 6))
        self.msg_list.config(yscrollcommand=scrollbar.set)

        # Send panel
        send_frame = tk.Frame(self.root, bg=PANEL_BG, relief="flat", bd=3)
        send_frame.pack(padx=12, pady=(6, 12), fill="x")

        tk.Label(send_frame, text="To:", bg=PANEL_BG, font=self.font).grid(
            row=0, column=0, padx=6, pady=6, sticky="w"
        )
        self.to_entry = tk.Entry(send_frame, font=self.font, width=12)
        self.to_entry.grid(row=0, column=1, padx=6, pady=6)

        tk.Label(send_frame, text="Message:", bg=PANEL_BG, font=self.font).grid(
            row=0, column=2, padx=6, pady=6, sticky="w"
        )
        self.msg_entry = tk.Entry(send_frame, font=self.font, width=40)
        self.msg_entry.grid(row=0, column=3, padx=6, pady=6)

        send_btn = tk.Button(
            send_frame,
            text="Send",
            font=self.font,
            bg=ACCENT,
            fg="white",
            bd=3,
            relief="raised",
            command=self.send_message,
            activebackground=ACCENT_HOVER,
        )
        send_btn.grid(row=0, column=4, padx=6, pady=6)

        # hover effect
        def on_enter(e):
            try:
                send_btn.config(bg=ACCENT_HOVER)
            except Exception:
                pass

        def on_leave(e):
            try:
                send_btn.config(bg=ACCENT)
            except Exception:
                pass

        send_btn.bind("<Enter>", on_enter)
        send_btn.bind("<Leave>", on_leave)

        # Status bar
        self.status_var = tk.StringVar()
        self.status_var.set("Not registered")
        status = tk.Label(
            self.root,
            textvariable=self.status_var,
            bg=PANEL_BG,
            font=(FONT_FAMILY, 10),
            anchor="w",
        )
        status.pack(fill="x", padx=12, pady=(0, 12))

        # Bind closing
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # Start polling inbox
        self.root.after(200, self.poll_inbox)

        # initial register attempt
        threading.Thread(target=self.register_with_main, daemon=True).start()

    def add_message(self, sender, text):
        nice = f"{sender}: {text}"
        self.msg_list.insert("end", nice)
        self.msg_list.yview_moveto(1)

    def poll_inbox(self):
        try:
            while not self.module.inbox.empty():
                msg = self.module.inbox.get_nowait()
                sender = msg.get("from", "<unknown>")
                payload = msg.get("payload", "")
                self.add_message(sender, payload)
        except Exception:
            pass
        self.root.after(200, self.poll_inbox)

    def send_message(self):
        to = self.to_entry.get().strip()
        text = self.msg_entry.get().strip()
        if not to or not text:
            messagebox.showinfo("Send", "Please set recipient and message")
            return
        resp = self.module.send_message(to, text)
        if resp is None:
            self.status_var.set("Error: could not contact main router")
        else:
            st = resp.get("status")
            if st == "ok":
                self.status_var.set(f"sent to {to}")
            elif st == "pending":
                self.status_var.set(f"stored pending for {to}")
            else:
                self.status_var.set(f'error: {resp.get("error") or resp.get("reason")}')
        self.msg_entry.delete(0, "end")

    def register_with_main(self):
        self.status_var.set("Registering...")
        for _ in range(8):
            resp = self.module.register_with_main()
            if resp and resp.get("status") == "registered":
                self.status_var.set("Registered with main")
                return
            time.sleep(0.4)
        self.status_var.set("Registration failed")

    def on_close(self):
        try:
            self.module.stop()
        except Exception:
            pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--main-host", default="127.0.0.1")
    parser.add_argument("--main-port", type=int, default=5000)
    args = parser.parse_args()

    m = Module(
        name=args.name,
        port=args.port,
        main_host=args.main_host,
        main_port=args.main_port,
        interactive=False,
    )
    m.start_server()
    time.sleep(0.1)

    gui = VintageModuleGUI(m)
    gui.run()


if __name__ == "__main__":
    main()
