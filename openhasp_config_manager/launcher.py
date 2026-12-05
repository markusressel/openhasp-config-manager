"""
The entry point of the command line. For `gui` it starts the splash screen (`gui.splash`) first, before the command
line and Qt are imported: on a cold start that takes seconds without anything on the screen. It imports only the
standard library until then.
"""

import sys


def wants_gui(args: list[str]) -> bool:
    """Whether the command line `args` (without the program) start the GUI, not only print its help."""
    return bool(args) and args[0] == "gui" and not any(arg in ("-h", "--help") for arg in args[1:])


def main() -> None:
    if wants_gui(sys.argv[1:]):
        from importlib import metadata

        from openhasp_config_manager.gui import splash

        splash.log_start_times()
        splash.begin(metadata.version("openhasp-config-manager"))
    from openhasp_config_manager.gui.splash import mark, step

    with step("Loading the command line"):
        from openhasp_config_manager.cli import cli
    mark("the command line")
    cli()
