"""Explicit frozen-score API mode; the original consensus API stays unchanged."""
from pathlib import Path
import sys

from .query_api import QueryEngine,QueryNotApproved
from .query_spec import canonical,validate_query,validate_rows
from .gate_features import features_from_batches
from .saved_zero_consensus import counts_from_rows
from .reliability_score import VERSION,decide_score
from .optin_artifacts import verify_optin_bundle,PINNED_CONFIG


class ReliabilityQueryEngine(QueryEngine):
    def __init__(self,bundle,*,generator_factory=None):
        verified=verify_optin_bundle(bundle)
        super().__init__(verified['root']/'base',generator_factory=generator_factory)
        self.artifact_version=verified['manifest']['artifact_version']
        self.rule=verified['rule'];self.seeds_by_role=dict(self.policy['seeds_by_role'])
        self.seeds_by_role['unseen_development']=verified['study']['inference_seeds']
        for query in verified['queries']:
            key=canonical(query)
            if key in self.roles:raise ValueError('New-development identity overlaps the original catalogue')
            self.roles[key]='unseen_development'

    def health(self):
        result=super().health()
        result.update(policy_version=VERSION,policy_mode='reliability_opt_in',approved_queries=len(self.roles),
                      operating_rule_sha256=PINNED_CONFIG['operating_rule.json'])
        return result

    def query(self,query):
        validate_query(query);role=self.roles.get(canonical(query))
        if role is None:raise QueryNotApproved('Only the540 approved development definitions are admitted')
        with self._lock:
            if role not in self._batches:
                if self._generator is None:
                    if self._factory is None:
                        from .generator import PrvTelGenerator
                        if Path(sys.modules['guardtel.generator'].__file__).resolve().parents[2]!=self.root:
                            raise RuntimeError('Launch the verified isolated opt-in bundle')
                        generator=PrvTelGenerator(self.root/'artifacts/model',device='cpu')
                    else:generator=self._factory(self.root/'artifacts/model')
                    if generator.artifact_version!=self.policy['model_artifact_version']:
                        raise ValueError('Generator model version changed')
                    self._generator=generator
                batches=[self._generator.sample(seed,self.policy['rows_per_seed']) for seed in self.seeds_by_role[role]]
                if any(len(batch)!=self.policy['rows_per_seed'] for batch in batches):
                    raise ValueError('Generator returned wrong sampling budget')
                for batch in batches:validate_rows(batch)
                self._batches[role]=batches
            primary=features_from_batches(self._batches[role],[query],self.policy['reference_rows'])[0]
            auxiliary=dict(query_id=query['id'],support_by_training_seed={
                seed:counts_from_rows(rows,[query])[query['id']] for seed,rows in self.auxiliary.items()})
            decision=decide_score(query,primary,auxiliary,self.rule['model'],self.rule['thresholds'])
            return dict(query_id=query['id'],decision='answer' if decision['answer'] else 'abstain',
                        estimate=decision['estimate'],reason=decision['reason'],artifact_version=self.artifact_version,
                        model_artifact_version=self.policy['model_artifact_version'],policy_version=VERSION,
                        scope='development_only',primary_backend='fresh_prvtel',auxiliary_backend='saved_synthetic_outputs',
                        privacy_guarantee_claimed=False,policy_mode='reliability_opt_in',
                        operating_rule_sha256=PINNED_CONFIG['operating_rule.json'])


def create_engine(bundle,policy='consensus',*,generator_factory=None):
    if policy not in ('consensus','reliability'):raise ValueError('Unknown API policy mode')
    if policy=='reliability':return ReliabilityQueryEngine(bundle,generator_factory=generator_factory)
    verified=verify_optin_bundle(bundle)
    return QueryEngine(verified['root']/'base',generator_factory=generator_factory)
