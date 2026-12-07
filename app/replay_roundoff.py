"""Offline replay diagnostic; the retained bank is always the output source.

Native decoder/codec math uses float32. Cross-run bitwise reconstruction of
decoded large integers is not claimed. This check accepts a declared small
numeric drift, rejects changed categorical values, and never repairs a bank.
"""
import numpy as np

RELATIVE_BUDGET=32*np.finfo(np.float32).eps
ABSOLUTE_BUDGET=1.


def check_replay(native,replayed,categorical):
    if set(native)!=set(replayed):raise ValueError('Replay schema mismatch')
    report={}
    for col,original in native.items():
        original=np.asarray(original);again=np.asarray(replayed[col])
        if original.shape!=again.shape or not np.isfinite(again).all():raise ValueError('Replay shape/finite mismatch: '+col)
        if col in categorical:
            if not np.array_equal(original,again):raise ValueError('Categorical replay changed: '+col)
            report[col]=dict(changed=0,bitwise_equal=True)
        else:
            delta=np.abs(original.astype(np.float64)-again.astype(np.float64))
            allowance=ABSOLUTE_BUDGET+RELATIVE_BUDGET*np.maximum(1,np.abs(original.astype(np.float64)))
            if np.any(delta>allowance):raise ValueError('Numeric replay exceeds declared roundoff budget: '+col)
            report[col]=dict(changed=int(np.count_nonzero(delta)),max_absolute_delta=float(delta.max(initial=0)),
                max_budget_ratio=float((delta/allowance).max(initial=0)),bitwise_equal=bool(np.all(delta==0)))
    return report
