"""py2app build config for the tts-mic menu-bar app.

Personal use (recommended) — a double-clickable .app that references this venv,
fast to build and sidesteps native-dependency bundling:

    uv run python setup_app.py py2app -A

The app lands in dist/tts-mic.app. Because alias mode references the venv, the
app only runs on this machine with the venv intact — which is exactly the
personal, unsigned, local-use scope.

Standalone distribution (heavier, not the current scope) would drop `-A` and
needs the native libraries (onnxruntime, sounddevice/PortAudio) and Piper's
espeak-ng data collected — see the commented options below.
"""

from py2app.build_app import py2app as _py2app
from setuptools import setup


class py2app(_py2app):
    """Clear install_requires so py2app tolerates a PEP 621 pyproject.toml.

    setuptools populates `install_requires` from `[project].dependencies`, which
    py2app rejects; the runtime deps are resolved by the venv, not the bundle.
    """

    def finalize_options(self):
        self.distribution.install_requires = None
        super().finalize_options()


APP = ["tts_mic_app.py"]

OPTIONS = {
    "argv_emulation": False,
    "plist": {
        "CFBundleName": "tts-mic",
        "CFBundleDisplayName": "tts-mic",
        "CFBundleIdentifier": "com.vladislavhalva.tts-mic",
        "LSUIElement": True,  # menu-bar app: no Dock icon
    },
    "packages": ["tts_mic"],
    # For a standalone (non-alias) build, also collect the native deps:
    # "packages": ["tts_mic", "rumps", "sounddevice", "soundfile", "piper",
    #              "numpy", "onnxruntime"],
}

setup(
    app=APP,
    name="tts-mic",
    options={"py2app": OPTIONS},
    cmdclass={"py2app": py2app},
)
