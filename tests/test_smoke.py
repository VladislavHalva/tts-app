"""U1 smoke test: the package imports and exposes a version."""

import tts_mic


def test_package_exposes_version():
    assert isinstance(tts_mic.__version__, str)
    assert tts_mic.__version__
