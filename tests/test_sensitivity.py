import numpy as np
from lab.sensitivity import envelope, guard


def test_known_rho_intervals_are_contained():
    rng = np.random.default_rng(62)
    x = rng.normal(size=36)
    lo, hi = envelope(x,2.73)
    for rho in rng.uniform(-.6,.6,100):
        a = np.eye(36)-np.eye(36,k=-1)*rho
        a[0,0]=np.sqrt(1-rho*rho)
        y,b = a@x,a@np.ones(36)
        beta=(b@y)/(b@b)
        radius=2.73*np.linalg.norm(y-b*beta)/np.sqrt(35*(b@b))
        assert lo <= beta-radius and hi >= beta+radius


def test_veto_only():
    x = np.linspace(0.5,0.7,36)
    assert guard(x,"inconclusive",3)["decision"]=="inconclusive"
    assert guard(x,"negative",3)["decision"]=="inconclusive"
    assert guard(x,"positive",3)["decision"]=="positive"
    assert guard(x-x.mean(),"positive",3)["decision"]=="inconclusive"
