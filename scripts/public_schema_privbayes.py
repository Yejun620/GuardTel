"""Explicit PrvTel/PrivBayes privacy variant for an internal pilot.

Fixed-size replace-one records, public domains, independent fresh mechanism RNG,
and a conservative MI sensitivity bound. This is not unchanged paper reproduction
or a certification of floating-point DP. Native source stays untouched.
"""
from __future__ import annotations
import itertools
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

MECHANISM = 'public_schema_privbayes_replace_one_v1'


def bin_edges(schema, column):
    spec = schema['columns'][column]
    if spec['kind'] == 'protocol':
        return np.arange(257, dtype=np.int64)
    if spec['kind'] == 'port':
        return np.array(schema['port_edges'], dtype=np.int64)
    if spec['kind'] == 'log2_uint32':
        return np.array([0, *[2**i for i in range(33)]], dtype=np.int64)
    raise ValueError(f'Unknown public binning: {column}')


def encode_public(frame, schema):
    """Map each record independently; invalid/missing values map to public zero."""
    result = pd.DataFrame(index=frame.index)
    for column in schema['columns']:
        edges = bin_edges(schema, column)
        values = pd.to_numeric(frame[column], errors='coerce').to_numpy(dtype=float)
        values = np.nan_to_num(values, nan=0, neginf=0, posinf=float(edges[-1]-1))
        values = np.clip(np.floor(values), 0, edges[-1]-1)
        result[column] = np.searchsorted(edges, values, side='right') - 1
    return result.astype('int64')


def decode_public(encoded, schema, seed=42):
    """Sampling inside public bins is postprocessing; its seed may be public."""
    rng = np.random.default_rng(seed)
    result = pd.DataFrame(index=encoded.index)
    for column in schema['columns']:
        edges = bin_edges(schema, column)
        ids = encoded[column].to_numpy(dtype=int)
        if (ids < 0).any() or (ids >= len(edges)-1).any():
            raise RuntimeError('Generator returned an out-of-domain public bin.')
        result[column] = rng.integers(edges[ids], edges[ids+1])
    return result.astype('int64')


def public_noisy_counts(attributes, encoded, cardinalities, epsilon, rng):
    """Full public Cartesian table; replace-one L1 sensitivity is exactly <=2."""
    count_tables = len(encoded.columns) - 1  # degree-one BN needs d-1 joint tables
    shape = tuple(cardinalities[name] for name in attributes)
    counts = np.zeros(shape, dtype=float)
    np.add.at(counts, tuple(encoded[name].to_numpy(dtype=int) for name in attributes), 1)
    scale = 2 * count_tables / epsilon
    noisy = np.maximum(0, counts + rng.laplace(0, scale, size=shape))
    grid = pd.DataFrame(itertools.product(*(range(n) for n in shape)), columns=attributes)
    grid['count'] = noisy.reshape(-1)
    return grid


def run_variant(frame, schema, output, runtime_loader):
    """Only sanitized DP candidates + public metadata leave this function."""
    expected_n = schema['rows']
    if len(frame) != expected_n or list(frame.columns) != list(schema['columns']):
        raise ValueError('This mechanism requires exactly the fixed public row count and schema.')
    budgets = schema['epsilon_split']
    if any(not math.isfinite(v) or v <= 0 for v in budgets.values()):
        raise ValueError('Every privacy allocation must be positive and finite.')
    if not math.isclose(sum(budgets.values()), schema['epsilon_total']):
        raise ValueError('Privacy allocations do not sum to epsilon_total.')
    if schema['adjacency'] != 'fixed_size_replace_one_record' or schema['bayesian_degree'] != 1:
        raise ValueError('Only the reviewed fixed-size degree-one mechanism is implemented.')
    _, provenance = runtime_loader(workers=1)
    from DataSynthesizer.DataDescriber import DataDescriber
    from DataSynthesizer.DataGenerator import DataGenerator
    import DataSynthesizer.lib.PrivBayes as lib
    encoded = encode_public(frame, schema)
    cardinalities = {c: len(bin_edges(schema,c))-1 for c in schema['columns']}
    # The private intermediate is never placed in the serving candidate folder.
    private = output.parent / 'private'
    private.mkdir(exist_ok=True)
    encoded_path = private / 'encoded_raw.csv'
    encoded.to_csv(encoded_path, index=False)
    domain_path = output / 'public_domains.json'
    domain_path.write_text(json.dumps({c:list(range(n)) for c,n in cardinalities.items()},indent=2)+'\n')
    describer = DataDescriber()
    columns = list(schema['columns'])
    describer.describe_dataset_in_independent_attribute_mode(
        str(encoded_path), epsilon=budgets['marginals'],
        attribute_to_datatype={c:'Integer' for c in columns},
        attribute_to_is_categorical={c:True for c in columns},
        attribute_to_is_candidate_key={c:False for c in columns},
        categorical_attribute_domain_file=str(domain_path), seed=None)
    # Empirical MI is in [0, ln(n)], so ln(n) is a deliberately loose uniform
    # replace-one sensitivity bound, independent of observed binary categories.
    # The native exp mechanism divides this budget over d-1 ordered selections.
    old_sensitivity, old_counts = lib.calculate_sensitivity, lib.get_noisy_distribution_of_attributes
    lib.calculate_sensitivity = lambda *args, **kwargs: math.log(expected_n)
    fresh_counts_rng = np.random.default_rng()  # independent OS entropy, never persisted
    lib.get_noisy_distribution_of_attributes = lambda attrs,data,epsilon: public_noisy_counts(
        attrs,data,cardinalities,epsilon,fresh_counts_rng)
    try:
        bn = lib.greedy_bayes(encoded, k=1, epsilon=budgets['network'], seed=None)
        conditionals = lib.construct_noisy_conditional_distributions(bn, encoded, budgets['conditionals'])
    finally:
        lib.calculate_sensitivity, lib.get_noisy_distribution_of_attributes = old_sensitivity, old_counts
    describer.data_description['bayesian_network'] = bn
    describer.data_description['conditional_probabilities'] = conditionals
    description = output / 'description.json'
    describer.save_dataset_description_to_file(str(description))
    generator = DataGenerator()
    generator.generate_dataset_in_correlated_attribute_mode(expected_n, str(description), seed=42)
    synthetic = decode_public(generator.synthetic_dataset, schema, seed=42)
    synthetic.to_csv(output/'synthetic.csv', index=False)
    # Nothing data-derived but unnoised may be included in this description.
    meta = describer.data_description['meta']
    assert meta['num_tuples'] == expected_n and meta['candidate_keys'] == []
    for column, record in describer.data_description['attribute_description'].items():
        assert record['distribution_bins'] == list(range(cardinalities[column]))
        assert record['min'] == 0 and record['max'] == cardinalities[column]-1
        assert record['missing_rate'] == 0 and not record['is_candidate_key']
    ledger = dict(mechanism=MECHANISM, adjacency=schema['adjacency'], protected_unit='one selected flow record',
                  public_rows=expected_n, public_schema=True, public_ranges=True,
                  epsilon_total=schema['epsilon_total'], delta_analytical=0, allocations=budgets,
                  marginal_l1_sensitivity=2/expected_n,
                  marginal_laplace_scale=2*len(columns)/(expected_n*budgets['marginals']),
                  mi_sensitivity_bound=math.log(expected_n),
                  network_steps=len(columns)-1, network_epsilon_per_step=budgets['network']/(len(columns)-1),
                  joint_histogram_l1_sensitivity=2, joint_tables=len(columns)-1,
                  joint_laplace_scale=2*(len(columns)-1)/budgets['conditionals'],
                  mechanism_rng='fresh OS entropy; no mechanism seeds stored', postprocessing_seed=42,
                  analytical_status='composition bound under listed assumptions; implementation not independently certified',
                  privacy_guarantee_claimed=False, runtime=provenance,
                  limitations=['Selected fixed-size record table only, not user/IP privacy or full source archive',
                               'Floating-point/RNG side-channel proof and independent implementation review remain open',
                               'Offline raw-query metrics and private logs are not covered by this release boundary'])
    return synthetic, ledger
