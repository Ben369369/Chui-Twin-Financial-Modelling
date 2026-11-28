"""The permutation test behind scripts/ablation.py."""

import numpy as np

from scripts.ablation import sign_flip_p


def test_sign_flip_exact_small_sample():
    # All 4 differences positive: only the identity and the full flip are as extreme (2 of 16).
    assert sign_flip_p(np.array([1.0, 1.0, 1.0, 1.0])) == 2 / 16


def test_sign_flip_no_effect():
    assert sign_flip_p(np.array([1.0, -1.0, 1.0, -1.0])) == 1.0
    assert sign_flip_p(np.zeros(5)) == 1.0
