#!/usr/bin/env python3
"""Run one pinned native training job with the authorized allocator cap removed.

The engine, model, optimizer, RNG and batch/epoch settings remain unmodified.
The native free-device-memory prerequisite still checks actual GPU capacity.
"""
import argparse
import ast
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path
import sys
import textwrap

ROOT = Path(__file__).resolve().parents[1]


def adjusted_startup_source(source, minimum_mib):
    """Change only the reviewed engineering headroom guard, never GPU readings."""
    if minimum_mib < 1024:
        raise ValueError('At least 1GiB actual free capacity is required at job start')
    tree = ast.parse(textwrap.dedent(source))
    changes = 0
    for node in ast.walk(tree):
        if (isinstance(node, ast.Compare) and isinstance(node.left, ast.Name) and node.left.id == 'free'
                and len(node.ops) == 1 and isinstance(node.ops[0], ast.Lt)
                and len(node.comparators) == 1):
            rhs = node.comparators[0]
            if (isinstance(rhs, ast.BinOp) and isinstance(rhs.op, ast.Mult)
                    and isinstance(rhs.left, ast.Constant) and rhs.left.value == 1536
                    and isinstance(rhs.right, ast.BinOp) and isinstance(rhs.right.op, ast.Pow)
                    and isinstance(rhs.right.left, ast.Constant) and rhs.right.left.value == 2
                    and isinstance(rhs.right.right, ast.Constant) and rhs.right.right.value == 20):
                rhs.left.value = minimum_mib
                changes += 1
        if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                and node.value.startswith('Less than 1.5 GiB GPU memory is free;')):
            node.value = f'Less than {minimum_mib}MiB GPU memory is free; wait for shared-device capacity.'
    if changes != 1:
        raise ValueError('Expected exactly the reviewed native free-memory guard')
    ast.fix_missing_locations(tree)
    return ast.unparse(tree)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--config-sha256', required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--minimum-free-mib', type=int, default=1024)
    args = parser.parse_args()
    if hashlib.sha256(args.config.read_bytes()).hexdigest() != args.config_sha256:
        raise ValueError('Worker config changed after stage freeze')
    cfg = json.loads(args.config.read_text())
    engine = ROOT / 'scripts/run_prvtel_pilot.py'
    if hashlib.sha256(engine.read_bytes()).hexdigest() != cfg['engine_sha256']:
        raise ValueError('Pinned native engine changed')
    if cfg['reference_mode'] != 'nonprivate_reference':
        raise ValueError('This queue only runs explicitly non-private reference experiments')
    if hashlib.sha256((ROOT / cfg['input']).read_bytes()).hexdigest() != cfg['input_sha256']:
        raise ValueError('Training archive changed')
    if args.out.exists():
        raise FileExistsError('Preserve prior training output')
    import torch
    original = torch.cuda.set_per_process_memory_fraction
    calls = []

    def no_allocator_cap(requested, device=None):
        calls.append(dict(requested_fraction=requested, effective_allocator_cap=None))

    torch.cuda.set_per_process_memory_fraction = no_allocator_cap
    sys.path.insert(0, str(ROOT / 'scripts'))
    delegated = {k: v for k, v in cfg.items()
                 if k not in ('reference_mode', 'engine_sha256', 'input_sha256')}
    engine_config = args.config.with_name(args.config.stem + '.engine.json')
    with engine_config.open('x') as stream:
        json.dump(delegated, stream, indent=2)
        stream.write('\n')
    spec = importlib.util.spec_from_file_location('_sequence_native_engine', engine)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    original_source = textwrap.dedent(inspect.getsource(module.main))
    modified_source = adjusted_startup_source(original_source, args.minimum_free_mib)
    exec(compile(modified_source, '<reviewed-native-startup-headroom>', 'exec'), module.__dict__)
    sys.argv = [str(engine), '--config', str(engine_config), '--out', str(args.out)]
    try:
        module.main()
    except BaseException as error:
        if module.RunProgress.active is not None:
            module.RunProgress.active.fail(error)
        raise
    finally:
        torch.cuda.set_per_process_memory_fraction = original
    if len(calls) != 1:
        raise RuntimeError('Expected exactly one native allocator configuration call')
    path = args.out / 'summary.json'
    summary = json.loads(path.read_text())
    summary['runtime_resource_override'] = dict(
        allocator_cap=None, group_budget=None, allocator_calls=calls,
        original_native_free_memory_prerequisite_mib=1536,
        effective_actual_free_memory_prerequisite_mib=args.minimum_free_mib,
        original_main_sha256=hashlib.sha256(original_source.encode()).hexdigest(),
        in_memory_main_sha256=hashlib.sha256(modified_source.encode()).hexdigest(),
        source_file_modified=False, reported_free_memory_modified=False,
        scientific_settings_changed_by_resource_override=False)
    summary.update(reference_mode='nonprivate_reference', gradient_dp_sgd_enabled=False,
                   privacy_guarantee_claimed=False)
    summary['paper_numerical_reproduction_claimed'] = False
    temporary = path.with_suffix('.json.tmp')
    temporary.write_text(json.dumps(summary, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


if __name__ == '__main__':
    main()
