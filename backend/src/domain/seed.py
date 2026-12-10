import numpy as np

from .spec import HARMONICS, NOISE_BANDS

PROFILES = {
    "principal8": (
        (56, 25, 10, 5, 2, 1, 0.65, 0.35),
        (30, 21, 17, 13, 9, 6, 2.5, 1.5),
    ),
    "flute4": (
        (74, 15, 6, 2.6, 1.4, 0.6, 0.25, 0.15),
        (49, 30, 11, 5, 2.8, 1.4, 0.5, 0.3),
    ),
}


def _row(key, group, register, note, label, energies, gaps):
    return {
        "key": key, "group": group,
        "values": {
            "register": register, "note_midi": note, "take_label": label,
            **{field: round(float(value), 5) for field, value in zip(HARMONICS, energies, strict=True)},
            **dict(zip(NOISE_BANDS, gaps, strict=True)),
        },
    }


def demo() -> list[dict]:
    rng = np.random.default_rng(7419)
    rows = []
    for register, (soft, bright) in PROFILES.items():
        for note in range(48, 80):
            for capture in (1, 2):
                share = rng.uniform(0.06, 0.94)
                shape = share * np.asarray(soft) + (1 - share) * np.asarray(bright)
                profile = np.maximum(0.01, shape + rng.normal(0, 0.21, len(shape)))
                gain = rng.uniform(0.76, 1.21)
                rows.append(_row(f"{register}-{note}-R{capture}", "reference", register, note,
                                 f"archive-{capture}", profile * gain, (0.38, 0.2)))

    principal = np.asarray(PROFILES["principal8"]).mean(axis=0)
    flute = np.asarray(PROFILES["flute4"]).mean(axis=0)
    rows.extend((
        _row("XC-P60", "candidate", "principal8", 60, "2026-11-25-A", principal, (0.45, 0.28)),
        _row("XC-P63-N", "candidate", "principal8", 63, "2026-11-25-A",
             principal, (6.5, 5.5)),
        _row("XC-F67-H", "candidate", "flute4", 67, "2026-11-25-A",
             (48, 20, 4, 5, 3, 2, 12, 6), (0.45, 0.28)),
        _row("XC-F70", "candidate", "flute4", 70, "2026-11-25-A", flute * 0.82, (0.3, 0.2)),
        _row("XC-R64", "candidate", "reed8", 64, "2026-11-25-A", principal, (0.35, 0.21)),
        _row("XC-F71-S", "candidate", "flute4", 71, "2026-11-25-A", (0,) * 8, (0.0, 0.0)),
    ))
    return rows
