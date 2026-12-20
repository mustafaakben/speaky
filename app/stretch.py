"""Change the speed of speech without changing its pitch.

The speech is played in short blocks taken closer together or further apart
than normal. Each block is nudged a few milliseconds to where the sound wave
lines up with the block before it, then crossfaded (the WSOLA method).
"""

import numpy as np

HOP = 480       # samples per block: 20 ms at 24 kHz
SEARCH = 240    # how far a block may be nudged, either way: 10 ms
WINDOW = SEARCH + 2 * HOP + SEARCH   # samples next_block() looks at

FADE_IN = np.sin(np.linspace(0, np.pi / 2, HOP, endpoint=False)) ** 2
FADE_OUT = 1 - FADE_IN


def next_block(window: np.ndarray, tail: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
    """Return the next HOP samples to play, and the tail for the call after it.

    `window` is WINDOW samples of audio that start SEARCH samples before the
    position to play. `tail` is what followed the last block in the recording,
    or None for the first block.
    """
    if tail is None:
        tail = window[SEARCH:SEARCH + HOP]
    candidates = window[:HOP + 2 * SEARCH]
    likeness = np.correlate(candidates, tail, "valid")
    loudness = np.sqrt(np.convolve(candidates ** 2, np.ones(HOP), "valid"))
    score = likeness / np.maximum(loudness, 1)
    # After silence nothing lines up better than anything else: do not nudge.
    start = int(np.argmax(score)) if score.max() > 0 else SEARCH
    end = start + HOP
    return tail * FADE_OUT + window[start:end] * FADE_IN, window[end:end + HOP]
