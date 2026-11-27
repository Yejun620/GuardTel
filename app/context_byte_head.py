"""Conditional native-codec byte distribution; no retained rows or oracle access.

Uses the component/censored-residual likelihood previously explored in the
personal pilot, now independently trained on native 100k contexts. This version
does not change categorical outputs or the frozen backbone.
"""
import math
import torch
from torch import nn

BOUND=.99


class ContextByteHead(nn.Module):
    def __init__(self,n_dst,n_proto,n_components,conditioned=True,hidden=128):
        super().__init__();self.conditioned=conditioned
        self.dst=nn.Embedding(n_dst,16);self.proto=nn.Embedding(n_proto,8)
        self.net=nn.Sequential(nn.Linear(24,hidden),nn.Tanh(),nn.Linear(hidden,hidden),nn.Tanh())
        self.component=nn.Linear(hidden,n_components);self.location=nn.Linear(hidden,n_components)
        self.logscale=nn.Linear(hidden,n_components)
        nn.init.zeros_(self.logscale.weight);nn.init.constant_(self.logscale.bias,math.log(.25))

    def forward(self,dst,proto):
        d,p=self.dst(dst),self.proto(proto)
        if not self.conditioned:d,p=torch.zeros_like(d),torch.zeros_like(p)
        h=self.net(torch.cat((d,p),dim=1))
        return self.component(h),3*torch.tanh(self.location(h)/3),self.logscale(h).clamp(-5,.7)


def censored_nll(location,logscale,target):
    scale=logscale.exp();a=(-BOUND-location)/scale;b=(BOUND-location)/scale
    density=.5*((target-location)/scale).square()+logscale+.5*math.log(2*math.pi)
    return torch.where(target<=-BOUND+1e-6,-torch.special.log_ndtr(a),
        torch.where(target>=BOUND-1e-6,-torch.special.log_ndtr(-b),density))


def loss(output,component,normalized):
    logits,location,logscale=output;row=torch.arange(len(component),device=component.device)
    return nn.functional.cross_entropy(logits,component)+censored_nll(location[row,component],logscale[row,component],normalized).mean()
