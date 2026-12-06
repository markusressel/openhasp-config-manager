"""
Runs the command line from a checkout (`python openhasp_config_manager/cli.py ...`), like the installed
`openhasp-config-manager` command: through the launcher, so `gui` shows the splash screen.
"""

import os
import sys


def main():
    parent_dir = os.path.abspath(os.path.join(os.path.abspath(__file__), "..", ".."))
    # the repository first: the directory of this script (`openhasp_config_manager`) would shadow the package `cli`
    sys.path.insert(0, parent_dir)

    from openhasp_config_manager.launcher import main as launch

    launch()


if __name__ == "__main__":
    main()
