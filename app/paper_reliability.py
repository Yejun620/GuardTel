"""Pure retained-evidence policies for a separate, non-private CPU study."""
from fractions import Fraction
import math
from app.paper_stats import absolute_floor,hybrid,tolerance


def certified(query,point,interval,relative=.5):
    if interval is None or point is None or not math.isfinite(point):return False
    lower,upper=map(int,interval)
    if lower<0 or upper<lower:raise ValueError('Ordered nonnegative interval required')
    r=Fraction(str(relative));floor=Fraction(str(absolute_floor(query)));x=Fraction(str(point))
    if not 0<=r<1:raise ValueError('Relative tolerance must lie in [0,1)')
    return (lower<=x<=upper and
            Fraction(upper)-max(r*upper,floor)<=x<=Fraction(lower)+max(r*lower,floor))


def scores(query,point,evidence,others):
    disagreement=max((abs(float(x)-point)/tolerance(query,point) for x in others),default=0.)
    return dict(base=evidence['gate_score'],hetero=evidence['gate_score']+4*math.log1p(min(disagreement,1e6)),
                hetero_disagreement=disagreement)


def decide(method,query,item,summary,thresholds):
    point=item['point'];accepted=item['base_accepted'];evidence=item['evidence']
    sy=None if summary['interval'] is None else dict(interval=summary['interval'],estimate=summary['point'])
    summary_ok=certified(query,summary['point'],summary['interval'])
    model_ok=certified(query,point,summary['interval'])
    if method=='off':return point,'MODEL'
    if method=='guard_quantile':return (point,'MODEL') if accepted else (None,'ABSTAIN')
    if method=='hybrid':return hybrid(point,accepted,sy,query)
    if method=='summary_only':return (summary['point'],'SUMMARY') if summary_ok else (None,'ABSTAIN')
    if method=='summary_first':
        return (summary['point'],'SUMMARY') if summary_ok else hybrid(point,accepted,sy,query)
    if method=='interval_certificate':
        if summary['interval'] is None:return (point,'MODEL') if accepted else (None,'ABSTAIN')
        if model_ok:return point,'MODEL_CERTIFIED'
        return (summary['point'],'SUMMARY') if summary_ok else (None,'ABSTAIN')
    if method=='heterogeneous_veto':
        return hybrid(point,accepted and item['scores']['hetero_disagreement']<=1,sy,query)
    if method.startswith(('calibrated_','combined_')):
        parts=method.split('_');target=parts[-1];hetero=('hetero' in parts or parts[0]=='combined')
        key=('hetero' if hetero else 'base')+'_'+target
        rule=thresholds[key][query['family']]
        allow=(rule['cutoff'] is not None and evidence['support']>0 and
               item['scores']['hetero' if hetero else 'base']<=rule['cutoff'])
        if parts[0]=='combined' and summary['interval'] is not None:
            if summary_ok:return summary['point'],'SUMMARY'
            if model_ok:return point,'MODEL_CERTIFIED'
            return None,'ABSTAIN'
        return (point,'MODEL') if allow else (None,'ABSTAIN')
    raise ValueError('Unknown registered method: '+method)
