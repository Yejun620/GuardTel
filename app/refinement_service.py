"""Deployment adapter for an exported synopsis or calibrated model extension."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from app.backend_api import checked_query
from app.refined_guard import record


class RefinementService:
    def __init__(self, directory):
        self.root=Path(directory).resolve()
        manifest=json.loads((self.root/'manifest.json').read_text())
        if manifest['privacy_guarantee_claimed'] is not False:
            raise ValueError('Only the declared non-private export is supported')
        for name,expected in manifest['files'].items():
            path=self.root/name
            if path.is_symlink() or not path.resolve().is_relative_to(self.root):
                raise ValueError('Unsafe bundle entry')
            if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
                raise ValueError('Export changed: '+name)
        self.config=json.loads((self.root/'service.json').read_text())
        self.contract=self.config['contract']
        specification=self.config['synopsis']
        from app.grid_synopsis import GridSynopsis
        from app.adaptive_synopsis import AdaptiveSynopsis
        cls=AdaptiveSynopsis if specification['kind']=='boxes' else GridSynopsis
        self.summary=cls(self.root/specification['path'])
        if self.summary.meta['archive_sha256']!=self.contract['archive_sha256']:
            raise ValueError('Archive provenance mismatch')
        self.model=None
        if self.config.get('runtime'):
            from app.team_scale import ScaleService
            path=ROOT/self.config['runtime']['path']
            if hashlib.sha256((path/'serving_index.json').read_bytes()).hexdigest()!=self.config['runtime']['index_sha256']:
                raise ValueError('Model runtime index changed')
            self.model=ScaleService(path)
            if self.model.contract['archive_sha256']!=self.contract['archive_sha256']:
                raise ValueError('Model provenance mismatch')
        elif self.config['method']!='summary':
            raise ValueError('A model method requires retained model evidence')
        self.versions=dict(method='guard-refinement-v1',archive_sha256=self.contract['archive_sha256'],
                           export_manifest_sha256=hashlib.sha256((self.root/'manifest.json').read_bytes()).hexdigest())

    def ask(self, query):
        checked_query(query)
        query=dict(id=query.get('id','adhoc'),aggregate=dict(query['aggregate']),
                   predicates=[{k:v[k] for k in ('column','operator','value')} for v in query.get('predicates',[])])
        feature=(self.model.ask(query) if self.model is not None else dict(query=query,model_estimate=None,
                 g2_decision='ABSTAIN',g2_score=None,g2_threshold=None))
        summary=self.summary.ask(query,self.contract)
        cutoff=self.config.get('cutoffs',{}).get(query['aggregate']['function'])
        return record(feature,summary,self.contract,cutoff,self.config['method'],self.versions)
