"""Regression fixtures for TND support and route provenance (synthetic only)."""
import json
import itertools
from pathlib import Path
import sys
import numpy as np
import pytest
import tnd_core as core
import tnd_assumptions as dash
import tnd_gen

def rows(a,b,c,d):
    return {"tested":[1]*(a+b+c+d),"case":[1]*(a+b)+[0]*(c+d),
            "vaccinated":[1]*a+[0]*b+[1]*c+[0]*d}

@pytest.mark.parametrize("a,b,c,d",list(itertools.product(range(4),repeat=4)))
def test_all_small_tables(a,b,c,d):
    x=rows(a,b,c,d)
    if min(a+b,c+d,a+c,b+d)==0:
        with pytest.raises(core.TndInputError): core.full_tnd(x)
        with pytest.raises(core.TndInputError): dash.run_dashboard(x)
        return
    r=core.full_tnd(x,lang="en")
    expected=(a+.5)*(d+.5)/((b+.5)*(c+.5))
    se=np.sqrt(sum(1/(n+.5) for n in (a,b,c,d)))
    assert r["or_tnd"]==pytest.approx(expected)
    assert r["ve_tnd"]==pytest.approx(1-expected)
    assert r["ci_tnd"]==pytest.approx([1-expected*np.exp(1.96*se),1-expected*np.exp(-1.96*se)])
    assert r["ve_true"] is None and r["ve_naive"] is None
    assert r["n_tested"]==r["n_case"]+r["n_control"]==a+b+c+d
    assert r["table"]==dict(vax_case=a,unvax_case=b,vax_ctrl=c,unvax_ctrl=d)
    assert r["warning"]
    assert dash.run_dashboard(x)["checks"][-1]["status"]=="red"

@pytest.mark.parametrize("field",["tested","case","vaccinated"])
@pytest.mark.parametrize("bad",[2,-1,np.nan,np.inf,"unknown",None,0.25,complex(1,1)])
def test_bad_tested_values(field,bad):
    x=rows(1,1,1,1);x[field][0]=bad
    with pytest.raises(core.TndInputError): core.full_tnd(x)

@pytest.mark.parametrize("field",["tested","case","vaccinated"])
def test_length_and_missing(field):
    x=rows(1,1,1,1);x[field].append(1)
    with pytest.raises(core.TndInputError): core.full_tnd(x)
    del x[field]
    with pytest.raises(core.TndInputError): core.full_tnd(x)

def test_optional_comparison():
    x=rows(2,2,2,2)
    x["tested"] += [0,0]
    x["case"] += [-1,None]
    x["vaccinated"] += [1,0]
    x["infected"]=[1]*4+[0]*6
    r=core.full_tnd(x)
    assert r["n_tested"]==8 and r["ve_naive"] is not None and r["naive_warning"]
    x["infected"][0]=0
    r=core.full_tnd(x);assert r["ve_naive"] is None and r["naive_unavailable"]
    x["infected"][0]=1;x["infected"][-2:]=[1,1]
    assert core.full_tnd(x)["ve_naive"] is None
    x["infected"][-2:]=[0,0]; x["vaccinated"][-1]=None
    assert core.full_tnd(x)["ve_naive"] is None
    del x["infected"]
    assert core.full_tnd(x)["ve_naive"] is None

def test_large_degenerate_and_sparse():
    with pytest.raises(core.TndInputError): core.full_tnd(rows(0,250,0,250))
    x=rows(10,1,1,10); r=core.full_tnd(x)
    assert r["ve_tnd"]==pytest.approx(-48)
    assert dash.run_dashboard(rows(1,299,200,100))["checks"][-1]["status"]=="amber"
    assert dash.run_dashboard(rows(100,100,100,100))["checks"][-1]["status"]=="green"
    assert dash.run_dashboard(rows(0,250,250,0))["checks"][-1]["status"]=="red"

def test_example_reference_explicit_only():
    x=tnd_gen.generate()
    assert core.full_tnd(x)["ve_true"] is None
    assert core.full_tnd(x,ve=tnd_gen.VE_TRUE)["ve_true"]==0.6
