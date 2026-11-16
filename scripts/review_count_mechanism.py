"""Pinned OpenDP API smoke on internally invented counts only; no dataset input."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import count_privacy_contract as contract


def review():
    if importlib.metadata.version('opendp') != '0.16.0':
        raise ValueError('Review requires exactly OpenDP 0.16.0 in an isolated environment')
    import opendp.prelude as dp
    import opendp._lib as lib
    # Only the reviewed integer constructor is exercised. This opt-in is why
    # the result MUST NOT say that full OpenDP vetting is complete.
    dp.enable_features('contrib')
    invented = contract.encoded_histogram([
        dict(PROTOCOL='6',L4_DST_PORT='80',L4_SRC_PORT='12345')]*20000)
    checks = []
    for epsilon,scale in contract.EPSILON_SCALES.items():
        mechanism = dp.m.make_geometric(
            dp.vector_domain(dp.atom_domain(T='i64'),size=contract.CELLS),
            dp.l1_distance(T='i64'),scale=float(scale),bounds=None)
        epsilon_float = float(contract.Fraction(epsilon))
        mapped = mechanism.map(2)
        if mapped > epsilon_float or not mechanism.check(2,epsilon_float):
            raise ValueError('Library privacy map exceeds the COUNT allocation')
        noisy = mechanism(list(invented))
        manifest = contract.candidate_manifest(noisy,epsilon)
        region = contract.integer_region(noisy,20000,manifest['radius'])
        interval = contract.interval_for_public_cells(region,{6*17+contract.PORTS.index(80)},
                                                      {6*17+contract.PORTS.index(80)})
        checks.append(dict(count_epsilon=epsilon,scale=scale,library_map_at_l1_two=mapped,
            library_check=True,input_domain=str(mechanism.input_domain),
            input_metric=str(mechanism.input_metric),output_measure=str(mechanism.output_measure),
            output_coordinates=len(noisy),output_signed_integers=all(type(v) is int for v in noisy),
            integer_radius=manifest['radius'],manifest_allowlist_passed=True,
            integer_confidence_region_consistent=region['consistent'],
            interval_computed=interval is not None))
    binary = Path(lib.lib._name)
    return dict(status='review_complete_private_release_gate_not_passed',
        real_data_accessed=False,real_oracle_batches=0,models_trained=0,
        scientific_finals_reopened=False,dp_implementation_certified=False,
        fully_vetted_component=False,required_feature_opt_in=['contrib'],
        noise_seed_supplied_or_recorded=False,opendp_version='0.16.0',
        platform=platform.platform(),python_version=platform.python_version(),
        binary_name=binary.name,binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest(),
        source_hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in (
            'src/guardtel/count_privacy_contract.py','scripts/review_count_mechanism.py')},
        checks=checks,limitations=[
            'Only the COUNT measurement API was exercised on fixed invented input',
            'API map checks and output types do not independently prove DP or randomness security',
            'Contrib component vetting and known-issue assessment remain conditions on any real release',
            'Sampler is not constant-time; trusted-host timing/cache/memory threat model required',
            'No full generator, calibration, budget accountant or isolated real-data controller exists',
            'Prior float-simulation intervals and accuracy numbers do not validate this discrete path'])


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():
        raise FileExistsError('Preserve the prior review record')
    result=review()
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as stream:
        json.dump(result,stream,indent=2,allow_nan=False);stream.write('\n')
    print(json.dumps({k:result[k] for k in ('status','opendp_version','fully_vetted_component','real_data_accessed')},indent=2))
