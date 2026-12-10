import warnings

import numpy as np
from sklearn.decomposition import NMF
from sklearn.exceptions import ConvergenceWarning

from .spec import HARMONICS


class TimbreBasis:
    def __init__(self, count):
        self.model = NMF(n_components=count, init="nndsvda", solver="mu", random_state=7419,
                         max_iter=1500, tol=1e-4)

    def fit(self, spectra):
        with warnings.catch_warnings():
            warnings.simplefilter("error", ConvergenceWarning)
            try:
                self.model.fit(spectra)
            except ConvergenceWarning as exc:
                raise ValueError("timbre basis did not converge for the reference spectra") from exc
        return self

    def decompose(self, spectra):
        weights = self.model.transform(spectra)
        reconstruction = weights @ self.model.components_
        residuals = spectra - reconstruction
        coefficients = weights * self.model.components_.sum(axis=1)
        return coefficients, residuals

    def summarize(self):
        rows = []
        for index, component in enumerate(self.model.components_, start=1):
            total = float(component.sum())
            normalized = component / total if total else np.zeros_like(component)
            largest = np.argsort(-normalized, kind="stable")[:3]
            rows.append({
                "basis": index,
                "peak_harmonics": [HARMONICS[i] for i in largest],
                "harmonic_shares": [round(float(share), 5) for share in normalized],
            })
        return rows
