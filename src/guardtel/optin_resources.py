"""Aggregate the fixed six-process schedule without oracle/correctness inputs."""
from .resource_audit import latency_summary

ORDER=('consensus','reliability','reliability','consensus','consensus','reliability')


def summarize(runs):
    if tuple(r['mode'] for r in runs)!=ORDER:raise ValueError('Wrong fixed paired process schedule')
    result={}
    for mode in ('consensus','reliability'):
        selected=[r for r in runs if r['mode']==mode]
        if any(len(r['warm_requests'])!=45 for r in selected):raise ValueError('Incomplete warm schedule')
        warm=[q for r in selected for q in r['warm_requests']]
        by_category={}
        for arity in (1,2,3):
            for fn in ('count','sum','mean'):
                values=[q['seconds'] for q in warm if q['arity']==arity and q['aggregate']==fn]
                if len(values)!=15:raise ValueError('Unbalanced common workload')
                by_category[f'{fn};arity={arity}']=latency_summary(values)
        result[mode]=dict(processes=3,warm_requests=135,
          startup=latency_summary([r['startup_seconds'] for r in selected]),
          first_calibration=latency_summary([r['first_calibration_seconds'] for r in selected]),
          first_validation=latency_summary([r['first_validation_seconds'] for r in selected]),
          warm=latency_summary([q['seconds'] for q in warm]),warm_by_aggregate_arity=by_category,
          common_two_role_peak_main_rss_bytes=[r['common_peak_main_rss_bytes'] for r in selected],
          common_two_role_peak_tree_rss_bytes=[r['common_peak_tree_rss_bytes'] for r in selected],
          full_peak_main_rss_bytes=[r['peak_main_rss_bytes'] for r in selected],
          max_sample_gaps_seconds=[r['maximum_sample_gap_seconds'] for r in selected],
          sample_counts=[r['samples'] for r in selected])
        if mode=='reliability':
            result[mode]['first_new_development_role']=latency_summary([r['new_role_seconds'] for r in selected])
    paired=[]
    for index in range(3):
        pair=runs[index*2:index*2+2]
        medians={r['mode']:latency_summary([q['seconds'] for q in r['warm_requests']])['median_seconds'] for r in pair}
        paired.append(dict(pair=index+1,order=[r['mode'] for r in pair],
                           warm_median_seconds=medians,reliability_minus_consensus_seconds=medians['reliability']-medians['consensus']))
    return dict(modes=result,paired_warm_medians=paired,final_queries_evaluated=False,
                no_oracle_scoring=True,thresholds_changed=False)
