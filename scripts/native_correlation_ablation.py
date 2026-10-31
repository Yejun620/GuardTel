"""Runtime-only ablation: zero exactly two native correlation-loss multipliers.

The original source and all other loss terms, including covariance regularization,
remain unchanged. This is a non-private reference ablation, never a new DP claim.
"""
import ast
import hashlib
import inspect
import textwrap


def apply(expected_source_sha256):
    from prvtel.models.VAE_corr import VAE
    original=VAE.loss
    source=textwrap.dedent(inspect.getsource(original))
    if hashlib.sha256(source.encode()).hexdigest()!=expected_source_sha256:
        raise RuntimeError('Native loss source changed; refusing a blind ablation.')
    tree=ast.parse(source)
    class RemoveCorrelation(ast.NodeTransformer):
        def __init__(self):self.names=[]
        def visit_BinOp(self,node):
            self.generic_visit(node)
            if isinstance(node.op,ast.Mult) and isinstance(node.left,ast.Constant) and node.left.value==10 and isinstance(node.right,ast.Name) and node.right.id in ('cat_corr_penalty','corr_penalty'):
                self.names.append(node.right.id);node.left=ast.copy_location(ast.Constant(value=0),node.left)
            return node
    change=RemoveCorrelation();change.visit(tree)
    if sorted(change.names)!=['cat_corr_penalty','corr_penalty']:
        raise RuntimeError('Expected exactly the native categorical and continuous correlation penalties.')
    ast.fix_missing_locations(tree);namespace=dict(original.__globals__)
    exec(compile(tree,'<reviewed-native-correlation-ablation>','exec'),namespace)
    VAE.loss=namespace['loss']
    return dict(original_loss_sha256=expected_source_sha256,changed_multipliers=change.names,
                kept_covariance_regularization=True,source_file_modified=False)
