"""Entry point to run the main control GUI.
Usage:
    python run_main_gui.py
"""

import os
import sys

GUI_DIR = os.path.join(os.path.dirname(__file__), "gui ver")
if GUI_DIR not in sys.path:
    sys.path.insert(0, GUI_DIR)

# dynamic import to avoid static-linter unresolved import
import importlib

main_mod = importlib.import_module("main_control_gui")
MainControlGUI = main_mod.MainControlGUI

if __name__ == "__main__":
    MainControlGUI().run()
