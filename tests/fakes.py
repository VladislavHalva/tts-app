"""Shared test doubles."""

import numpy as np

from tts_mic.audio import AudioClip


class FakeEngine:
    """A TTSEngine stand-in: records calls; can fail the next synthesize once."""

    name = "piper"

    def __init__(self):
        self.calls = []
        self.fail_next = False

    def synthesize(self, text, language):
        self.calls.append((text, language))
        if self.fail_next:
            self.fail_next = False
            raise RuntimeError("boom")
        return AudioClip(np.zeros(2, dtype=np.int16), 22050)
