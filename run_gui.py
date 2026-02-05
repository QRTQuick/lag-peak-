"""Small root entrypoint to run GUI scripts in the `gui ver` folder.
Usage example:
    python run_gui.py --name module1 --port 6001
"""

import os
import sys

GUI_DIR = os.path.join(os.path.dirname(__file__), "gui ver")
if GUI_DIR not in sys.path:
    sys.path.insert(0, GUI_DIR)

from module_gui import main

if __name__ == "__main__":
    main()
