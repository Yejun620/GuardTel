"""Offline binning, BN, noise and sampling controls; not a private release."""
import argparse, copy, json, time
from pathlib import Path
import numpy as np
import pandas as pd
from research.privbayes_backend import load_backend
from research.bn_expectation import query_expectations, rounded_uniform_mean


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--out',required=True)
    a=p.parse_args(); run=Path(a.run); out=Path(a.out);out.mkdir(parents=True,exist_ok=False)
    start=time.perf_counter()
    noisy=json.loads((run/'retained/privbayes.json').read_text())
    old=json.loads((run/'results.json').read_text())
    data=pd.read_csv(run/'offline/source.csv'); n=len(data)
    Describer,Generator,DataType,backend=load_backend()
    d=Describer(histogram_bins=100)
    d.describe_dataset_in_correlated_attribute_mode(str(run/'offline/source.csv'),k=1,epsilon=0,
        attribute_to_datatype={c:DataType.INTEGER for c in data},
        attribute_to_is_categorical={c:c in ('protocol','port') for c in data},
        attribute_to_is_candidate_key={c:False for c in data},
        categorical_attribute_domain_file=str(run/'offline/domains.json'),
        numerical_attribute_ranges={'bytes':[0,1048576],'packets':[0,65536]},seed=old['seed'])
    d.save_dataset_description_to_file(str(out/'no_noise_learned.json'))
    from DataSynthesizer.lib.PrivBayes import construct_noisy_conditional_distributions
    fixed=copy.deepcopy(d.data_description)
    fixed['bayesian_network']=noisy['bayesian_network']
    fixed['conditional_probabilities']=construct_noisy_conditional_distributions(noisy['bayesian_network'],d.df_encoded,epsilon=0)
    (out/'no_noise_fixed_structure.json').write_text(json.dumps(fixed,indent=2))
    # Empirical joint retained exactly; replace bytes only with the within-bin expectation.
    attr=noisy['attribute_description']['bytes']; edges=np.asarray(attr['distribution_bins'])
    means=rounded_uniform_mean(edges,np.r_[edges[1:],attr['max']])
    byte_bin=np.searchsorted(edges,data['bytes'].to_numpy(),side='right')-1
    binned=[]
    for pr in range(4):
        for po in range(6):
            mask=((data.protocol==pr)&(data.port==po)).to_numpy()
            binned.append([int(mask.sum()),float(means[byte_bin[mask]].sum())])
    stages={'oracle':np.array([q['oracle'] for q in old['queries']]),
        'empirical_joint_binned':np.array(binned),
        'no_noise_learned_bn':query_expectations(d.data_description,n),
        'no_noise_fixed_noisy_structure':query_expectations(fixed,n),
        'noisy_bn_exact':query_expectations(noisy,n),
        'noisy_bn_sample_100k':np.array([q['private_representation_large'] for q in old['queries']]),
        'intermediate_sample_50k':np.array([q['private_table'] for q in old['queries']]),
        'vae_sample_100k':np.array([q['generator_large'] for q in old['queries']])}
    pairs=[('empirical_joint_binned','oracle'),('no_noise_fixed_noisy_structure','empirical_joint_binned'),
           ('no_noise_learned_bn','empirical_joint_binned'),('noisy_bn_exact','no_noise_fixed_noisy_structure'),
           ('noisy_bn_sample_100k','noisy_bn_exact'),('intermediate_sample_50k','noisy_bn_exact'),
           ('vae_sample_100k','intermediate_sample_50k')]
    contrasts={}
    for left,right in pairs:
        delta=stages[left]-stages[right]
        contrasts[left+' minus '+right]={'median_absolute_count_change':float(np.median(abs(delta[:,0]))),
        'p95_absolute_count_change':float(np.quantile(abs(delta[:,0]),.95)),
        'median_absolute_sum_change':float(np.median(abs(delta[:,1]))),
        'p95_absolute_sum_change':float(np.quantile(abs(delta[:,1]),.95)), 'signed_changes':delta.tolist()}
    results=dict(status='offline diagnostic controls; epsilon=0 disables noise',backend=backend,
        learned_network=d.bayesian_network,noisy_network=noisy['bayesian_network'],
        stages={k:v.tolist() for k,v in stages.items()},contrasts=contrasts,
        query_order=[{'protocol':q['protocol'],'port':q['port_category']} for q in old['queries']],
        seconds=time.perf_counter()-start)
    (out/'attribution.json').write_text(json.dumps(results,indent=2))
    print(json.dumps({k:v for k,v in results.items() if k in ('learned_network','noisy_network','seconds')},indent=2))
    for k,v in contrasts.items(): print(k,{a:b for a,b in v.items() if a!='signed_changes'})

if __name__=='__main__':main()
