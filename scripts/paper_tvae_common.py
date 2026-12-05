"""Separate, append-only TVAE supplement to the already completed paper run."""
from pathlib import Path
import hashlib
import importlib.metadata
import json
import subprocess
import sys
from scripts.paper_common import ROOT,OUT as BASE_OUT,DEFS as BASE_DEFS,FLAGS,read,write,sha,now,BASELINE_PYTHON,CPU_ENV

OUT=ROOT/'runs/paper_tvae_2026-12-03'
DEFS=ROOT/'configs/paper_tvae_2026-12-03'
SEEDS=[42,43,44,48,49]


def freeze():
    path=DEFS/'protocol.json'
    if path.exists():
        protocol=read(path)
        verify(protocol)
        return protocol
    base=read(BASE_DEFS/'protocol.json')
    # This extension is registered AFTER the original run; never relabel its
    # existing evaluation queries as unseen or change an original comparison.
    base_files=[BASE_DEFS/'protocol.json',BASE_DEFS/'queries.json',
                BASE_OUT/'serving/predictions.json',BASE_OUT/'serving/seal.json',
                BASE_OUT/'evaluation/graded.json',BASE_OUT/'evaluation/metrics.json',
                BASE_OUT/'evaluation/official_fidelity.json',BASE_OUT/'statistics/results.json',
                BASE_OUT/'offline_labels/truth.json',BASE_OUT/'stage9/completed.json']
    code=[ROOT/'scripts'/n for n in ('paper_tvae_common.py','paper_tvae_train.py','paper_tvae_queue.py')]
    code += [ROOT/'tests/test_app_paper_tvae.py']
    code += [ROOT/'app/paper_stats.py']
    env=subprocess.check_output([BASELINE_PYTHON,'-B','-c',
        'import importlib.metadata as m,json;print(json.dumps({p:m.version(p) for p in ("sdv","ctgan","rdt","copulas","torch","numpy","pandas","scipy")}))'],text=True)
    protocol=dict(version='tvae-port-uniform-supplement-v1',created_utc=now(),**FLAGS,
        base_protocol_sha256=sha(BASE_DEFS/'protocol.json'),base_evaluation_already_completed=True,
        evaluation_scope='Supplemental model, fixed prior 796-query workload (498 evaluation queries); not a new blind test',
        policy_change=False,query_change=False,threshold_change=False,
        archive=base['archive'],seeds=SEEDS,epochs=300,profile_epochs=2,
        retained=base['retained'],environment=json.loads(env),
        implementation=dict(library='SDV TVAESynthesizer + RDT UniformEncoder for high-cardinality ports',
            metadata_categorical=['L4_SRC_PORT','L4_DST_PORT','PROTOCOL'],
            port_transformer='UniformEncoder(order_by=None); learned vocabularies and intervals retained and costed',
            protocol_transformer='SDV default categorical (TVAE one-hot, 223 observed categories)',
            rationale='Vanilla port one-hot would require >72k dimensions and ~58GB float64 transformed data; explicitly adapted baseline, not vanilla TVAE',
            parameters=dict(embedding_dim=128,compress_dims=[128,128],decompress_dims=[128,128],
                l2scale=1e-5,batch_size=500,loss_factor=2,enforce_min_max_values=True,enforce_rounding=True),
            training='Global NumPy/Python/PyTorch seeds set before preprocessing and fit; five independently fitted models',
            sampling='Five new 20k draws per model; CPU after training; same total 100k generated rows as other generators',
            selection='No quality-based early stopping, checkpoint selection, or result-based parameter tuning'),
        scheduling=dict(max_tvae_jobs=2,job_process_memory_limit_mib=5120,
            reserve_mib=2048,minimum_free_mib=3072,
            own_exclusive_job_cap=4,shared_gpu_own_job_cap=2,
            authorization='2026-12-03 user requests immediate additional concurrent small jobs while exclusively owning TITAN; other research queue settings unchanged',
            profile_must_pass_before_training=True),
        scoring=dict(floors=base['serious_error']['floors'],tau_rel=base['serious_error']['tau_rel'],
            independent='All frozen truths and all TVAE estimates checked using a separate SQLite/stdlib implementation',
            comparison='Reuse sealed original scores, append only this TVAE comparator; do not rescore or rerun original methods'),
        analysis_code='Separate immutable execution manifest required before generating any TVAE benchmark predictions',
        task_groups=dict(conditional=['count','sum'],general_statistics=['quantile','entropy','cardinality','frequency'],
            note='Capability matrix required: summary supports conditional COUNT/SUM; sketches lack conditional COUNT/SUM and cardinality; never count unsupported as correct'),
        primary_claim='Assess whether protection improves reliability and at what coverage/storage cost; a negative result is valid',
        code_files={str(p.relative_to(ROOT)):sha(p) for p in code},
        base_files={str(p.relative_to(ROOT)):sha(p) for p in base_files})
    write(path,protocol,exclusive=True)
    return protocol


def verify(protocol):
    for key in ('code_files','base_files'):
        for name,expected in protocol[key].items():
            if sha(ROOT/name)!=expected:raise ValueError('Supplement input changed: '+name)
    base=read(BASE_DEFS/'protocol.json')
    from scripts.paper_common import verify as verify_files
    verify_files(base['pinned_inputs']);verify_files(base['protected_files'])


def canonical(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
