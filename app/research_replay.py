"""Fixed CPU comparison arms on retained generated pools and summaries only."""
import math

from app.team_scale import ScaleService
from guardtel.estimate import pooled_estimate
from guardtel.features import sampling_variation
from studio.guard3 import tolerance


class ResearchReplay(ScaleService):
    def describe(self, query):
        row = super().describe(query)
        estimate = pooled_estimate(query, self.pools, self.contract['archive_rows'])
        row['variation_score'] = sampling_variation(estimate, query, self.contract)
        return row

    def ask(self, query):
        row = super().ask(query)
        variable_cutoff = self.index.get('variation_threshold')
        if variable_cutoff is None:
            raise ValueError('Freeze the label-free variation calibration cutoff first')
        precise = bool(row['summary_supported'] and row['summary_sd'] is not None and
                       2*row['summary_sd'] <= tolerance(row['summary_estimate'], query['aggregate']['function']))
        model = row['model_estimate']
        g2 = model if row['g2_decision'] == 'ANSWER' else None
        variation = model if row['variation_score'] <= variable_cutoff else None
        summary = row['summary_estimate'] if precise else None
        row['estimates'] = dict(
            answer_all=model, g2=g2, old_summary_only=row['summary_estimate'], hybrid=row['estimate'],
            summary_first_all=summary if precise else model,
            summary_first_g2=summary if precise else g2,
            variation=variation, summary_first_variation=summary if precise else variation)
        return row
