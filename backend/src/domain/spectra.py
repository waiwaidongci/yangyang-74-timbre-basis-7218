from dataclasses import dataclass

import numpy as np

from .spec import HARMONICS, NOISE_BANDS


@dataclass
class Take:
    key: str
    register: str
    note: int
    label: str
    harmonics: np.ndarray
    noise_fraction: float
    total_energy: float


def read_take(row):
    values = row["values"]
    note = int(values["note_midi"])
    if not 0 <= note <= 127:
        raise ValueError(f"{row['key']}: note_midi must fall between 0 and 127")
    harmonic_energy = np.asarray([values[field] for field in HARMONICS], dtype=float)
    noise_energy = sum(values[field] for field in NOISE_BANDS)
    tonal_energy = float(harmonic_energy.sum())
    total_energy = tonal_energy + noise_energy
    if not np.isfinite(total_energy):
        raise ValueError(f"{row['key']}: invalid total spectral energy")
    harmonics = harmonic_energy if tonal_energy == 0.0 else harmonic_energy / tonal_energy
    return Take(
        key=row["key"], register=values["register"], note=note, label=values["take_label"],
        harmonics=harmonics, noise_fraction=0.0 if total_energy == 0 else noise_energy / total_energy,
        total_energy=total_energy,
    )


def split_takes(rows):
    references = {}
    candidates = []
    seen = set()
    for row in rows:
        take = read_take(row)
        coordinate = (take.register, take.note, take.label)
        if coordinate in seen:
            raise ValueError(f"{take.key}: duplicate take for register and note")
        seen.add(coordinate)
        if row["group"] == "reference":
            if take.harmonics.sum() == 0:
                raise ValueError(f"{take.key}: approved reference has no harmonic signal")
            references.setdefault(take.register, []).append(take)
        elif row["group"] == "candidate":
            candidates.append(take)
        else:
            raise ValueError(f"{take.key}: invalid sample group")
    if not references or not candidates:
        raise ValueError("reference and candidate samples are required")
    for takes in references.values():
        takes.sort(key=lambda take: (take.note, take.key))
    candidates.sort(key=lambda take: take.key)
    return references, candidates
