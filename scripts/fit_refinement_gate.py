"""Offline finite-family screening; no deployment risk guarantee is asserted."""
import math
from scipy.stats import beta


def upper_bound(errors, trials, alpha):
    if not 0 < alpha < 1 or not 0 <= errors <= trials:
        raise ValueError('Invalid binomial counts')
    if trials==0 or errors==trials:
        return 1.0
    if errors==0:
        return -math.expm1(math.log(alpha)/trials)
    return float(beta.ppf(1-alpha,errors+1,trials-errors))


def fit(scores, errors, candidates, family_size, target=.10, empirical_target=.05, minimum=32):
    if len(scores)!=len(errors) or family_size<1:
        raise ValueError('Aligned calibration samples and a finite family required')
    alpha = .05/family_size
    rows = []
    for cutoff in sorted(set(candidates)):
        accepted = [bad for score,bad in zip(scores,errors) if score<=cutoff]
        n,k = len(accepted),sum(accepted)
        bound = upper_bound(k,n,alpha)
        eligible = bool(n>=minimum and k/n<=empirical_target and bound<=target)
        rows.append(dict(cutoff=cutoff,accepted=n,errors=k,upper=bound,eligible=eligible))
    valid = [r for r in rows if r['eligible']]
    selected = max(valid,key=lambda r:(r['accepted'],-r['cutoff'])) if valid else None
    return dict(threshold=selected['cutoff'] if selected else None,selected=selected,candidates=rows,
                target=target,empirical_target=empirical_target,family_size=family_size,
                qualification='Bonferroni/binomial screening diagnostic assumes exchangeable query groups; structured workload and one archive do not establish deployment risk control')
