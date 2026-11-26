"""Reuse the unit bodies in the archive without running the source installer."""

from pathlib import Path
import runpy
import sys
from unittest.mock import patch


project, app_id, output = sys.argv[1:]
out = Path(output)
destination = out / "lib/systemd/user"
installer = runpy.run_path("tool/install.py")
bundle = out / "lib" / app_id

templates = {
    "remya-core": (
        ("UNIT", "user_unit", out / "bin/remyad"),
    ),
    "remya-bar": (
        ("UNIT", "user_unit", out / "bin" / app_id),
    ),
    "remya-launcher": (
        ("UNIT", "clipboard_unit", bundle / "remya-launcher-clipboard"),
        ("APPS_UNIT", "apps_unit", bundle / "remya-launcher-apps"),
        ("GUI_UNIT", "gui_unit", out / "bin" / app_id),
    ),
}
for name, render, executable in templates.get(project, ()):
    destination.mkdir(parents=True, exist_ok=True)
    (destination / installer[name]).write_text(installer[render](executable))

if project == "remya-screen-capture":
    # The helper only writes the optional prewarm unit. Supply the build output.
    with patch("shutil.which", return_value="systemctl"), patch("subprocess.run"):
        installer["install_gui_unit"](out / "lib", out / "bin" / app_id)
