from dataclasses import dataclass

import numpy as np

from .basis import TimbreBasis


@dataclass
class RegisterModel:
    basis: TimbreBasis
    threshold: float
    train_count: int
    holdout_count: int
    lowest_note: int
    highest_note: int

    def summarize(self):
        return {
            "training_count": self.train_count,
            "holdout_count": self.holdout_count,
            "residual_threshold": round(self.threshold, 5),
            "note_range": [self.lowest_note, self.highest_note],
            "components": self.basis.summarize(),
        }


def calibrate(takes, count, residual_multiplier):
    # An entire note stays in the same fold so repeated takes cannot leak.
    notes = sorted({take.note for take in takes})
    if len(notes) < 12:
        raise ValueError(f"{takes[0].register}: at least 12 distinct approved notes are required")
    held_notes = set(notes[2::4])
    trained = [take.harmonics for take in takes if take.note not in held_notes]
    held = np.asarray([take.harmonics for take in takes if take.note in held_notes])
    training_matrix = np.asarray(trained)
    if np.linalg.matrix_rank(training_matrix) < count:
        raise ValueError(f"{takes[0].register}: reference spectra have too few independent profiles")

    basis = TimbreBasis(count).fit(training_matrix)
    _, residual = basis.decompose(held)
    q95 = float(np.quantile(np.linalg.norm(residual, axis=1), 0.95))
    threshold = max(0.02, residual_multiplier * q95)
    return RegisterModel(basis, threshold, len(trained), len(held), notes[0], notes[-1])
