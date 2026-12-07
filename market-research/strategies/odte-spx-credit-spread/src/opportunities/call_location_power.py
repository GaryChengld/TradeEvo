"""Scheduled-date assurance for the frozen exploratory C02 association."""
from math import ceil, sqrt
from statistics import NormalDist

import numpy as np

from feature_analysis.association import BLOCK, SEED

NORMAL = NormalDist()
Z95 = NORMAL.inv_cdf(.975)
EFFECTS = (.05,.10,.15,.20)
DRAWS = 5000
SCENARIOS = {"observed":(1.,1.),"moderate":(.85,1.25),"conservative":(.70,1.50)}


def circular_indices(length, block):
    return (np.arange(length)[:,None] + np.arange(block)) % length


def block_variance(residuals, block):
    scores = residuals[circular_indices(len(residuals),block)]
    return float(scores.sum(axis=1).var() / block)


def scheduled_count(variance, effect, target):
    return ceil(variance * ((Z95 + NORMAL.inv_cdf(target)) / effect)**2)


def stress_variance(residuals, block_variances, yield_rate, retention, inflate, use_longer):
    base = max(block_variances.values()) if use_longer else block_variances[str(BLOCK)]
    diagonal = float(np.mean(residuals**2))
    # Bernoulli support loss thins covariances by r², diagonals by r.
    return inflate * (retention**2*base + retention*(1-retention)*diagonal)/(yield_rate*retention)**2


def monte_carlo(values, support, pairs, length, retention, scale, planned_variance):
    rng = np.random.default_rng(SEED + 39)
    starts = rng.integers(len(values),size=(DRAWS,(length+BLOCK-1)//BLOCK,1))
    ids = ((starts + np.arange(BLOCK)) % len(values)).reshape(DRAWS,-1)[:,:length]
    retained = support[ids] & (rng.random(ids.shape) < retention)
    n = retained.sum(axis=1)
    residuals = values[ids] * retained * scale
    centered = np.divide(residuals.sum(axis=1),n,out=np.full(DRAWS,np.nan),where=n>0)
    blocks = []
    for positions in np.array_split(np.arange(length),3):
        count = retained[:,positions].sum(axis=1)
        blocks.append(np.divide(residuals[:,positions].sum(axis=1),count,
                                out=np.full(DRAWS,np.nan),where=count>0))
    periods = np.stack(blocks,axis=1)
    support_ok = (n >= max(30,ceil(length*.35))) & ((pairs[ids]*retained).sum(axis=1) >= 50)
    detectable = Z95 * sqrt(planned_variance/length)
    result = {}
    for effect in EFFECTS:
        estimate = effect+centered
        sig = estimate > detectable
        practical = estimate >= .10
        stability = ((periods+effect)>0).sum(axis=1) >= 2
        result[f"{effect:.2f}"] = {"positive_inference_proxy":float(sig.mean()),
            "positive_and_10pp":float((sig & practical).mean()),
            "positive_10pp_pair_date_support_stability":float((sig & practical & support_ok & stability).mean())}
    return {"draws":DRAWS,"supported_date_p05_p50_p95":np.quantile(n,[.05,.5,.95]).tolist(),
            "supported_pair_p05_p50_p95":np.quantile((pairs[ids]*retained).sum(axis=1),[.05,.5,.95]).tolist(),
            "pair_and_date_support_probability":float(support_ok.mean()),"effects":result}


def plan(daily):
    """Fit precision only to opened dates. Fixed effect scenarios drive the power sheet."""
    support = np.array([r["effect"] is not None for r in daily],dtype=bool)
    values = np.array([r["effect"] if r["effect"] is not None else 0. for r in daily])
    pairs = np.array([r["supported_pairs"] for r in daily])
    if len(values) < 2*BLOCK or support.sum() < 2 or np.any((pairs > 0) != support):
        raise ValueError("insufficient or inconsistent date support for planning")
    observed = values[support]
    q, mean = float(support.mean()), float(observed.mean())
    variance_supported = float(observed.var(ddof=1))
    if variance_supported <= 0:
        raise ValueError("degenerate date-level variance")
    residuals = (values-mean)*support
    variances = {str(n):block_variance(residuals,n) for n in (BLOCK,2*BLOCK)}
    pairs_per_date = float(pairs.sum()/support.sum())
    results = {}
    for name,(retention,inflation) in SCENARIOS.items():
        tau = stress_variance(residuals,variances,q,retention,inflation,name=="conservative")
        scenario_q = q*retention
        effective_rate = variance_supported/tau
        size = {}
        for effect in EFFECTS:
            size[f"{effect:.2f}"] = {}
            for p in (.80,.90):
                n = scheduled_count(tau,effect,p)
                size[f"{effect:.2f}"][f"{p:.2f}"] = {"scheduled":n,"matched_dates_expected":n*scenario_q,
                     "supported_pairs_expected":n*scenario_q*pairs_per_date,"variance_equivalent_dates":n*effective_rate}
        results[name] = {"retention":retention,"residual_variance_inflation":inflation,"yield":scenario_q,
                         "scheduled_variance":tau,"variance_equivalent_dates_per_slot":effective_rate,"requirements":size}
    n = 30*ceil(1.1*max(150,results["conservative"]["requirements"]["0.10"]["0.90"]["scheduled"])/30)
    for name,r in results.items():
        retention,tau = r["retention"],r["scheduled_variance"]
        drawn = stress_variance(residuals,variances,q,retention,1.,False)
        scale = sqrt(tau/drawn)
        r["at_fixed_schedule"] = monte_carlo(residuals,support,pairs,n,retention,scale,tau)
    return {"historical_effect":mean,"supported_date_variance":variance_supported,
            "unconditional_block_sum_variance_per_slot":variances,
            "matching_yield":q,"supported_pairs_per_matched_date":pairs_per_date,
            "fixed_scheduled_sessions":n,"scenarios":results}
