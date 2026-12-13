"""Synthetic false-positive diagnostic. No Salarium outcomes or model fitting."""
from lab.validation import _estimate, _critical
from lab.sensitivity import guard
import numpy as np


def simulate(paths=10000, seed=20261212):
    rng = np.random.default_rng(seed)
    critical = _critical(5)
    for rho in [0, .3, .6]:
        # independent null hypotheses, autocorrelated within each hypothesis
        z = rng.normal(size=(paths,5,36))
        for j in range(1,36):
            z[:,:,j] = rho*z[:,:,j-1] + np.sqrt(1-rho**2)*z[:,:,j]
        counts = guarded = 0
        for family in z:
            candidates = [(row,_estimate(.05*row,critical)["decision"]) for row in family]
            findings = [(row,d) for row,d in candidates if d!="inconclusive"]
            counts += bool(findings)
            guarded += any(guard(.05*row,d,critical)["decision"]!="inconclusive" for row,d in findings)
        print("AR", rho, "any false decision", counts, "after veto", guarded, "/",paths)


if __name__=="__main__":
    simulate()
