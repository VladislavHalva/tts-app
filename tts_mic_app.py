"""py2app entry point: launches the tts-mic menu-bar app.

The alias-mode .app runs this script with the base interpreter, which does not
see the project's uv virtualenv. Since this is a personal, local-use build, the
script adds the repo's `.venv` site-packages to the path so `rumps`, `tts_mic`,
and the engine deps resolve. `__file__` resolves to the repo (alias mode execs
this file in place).
"""

import glob
import os
import site
import sys


def _ensure_venv_on_path() -> None:
    repo = os.path.dirname(os.path.realpath(__file__))
    pattern = os.path.join(repo, ".venv", "lib", "python*", "site-packages")
    for site_packages in glob.glob(pattern):
        if site_packages not in sys.path:
            site.addsitedir(site_packages)


_ensure_venv_on_path()

from tts_mic.app.menubar import main  # noqa: E402 - after path bootstrap

if __name__ == "__main__":
    main()
