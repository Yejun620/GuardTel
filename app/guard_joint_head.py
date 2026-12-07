"""Matched independent/autoregressive heads on frozen decoder features."""
import torch
from torch import nn
from app.context_byte_head import censored_nll


class JointOutputHead(nn.Module):
    def __init__(self,feature_dim,n_dst,n_proto,n_components,conditioned=True,hidden=128):
        super().__init__();self.conditioned=conditioned
        self.shared=nn.Sequential(nn.Linear(feature_dim,hidden),nn.Tanh())
        self.protocol=nn.Linear(hidden,n_proto);self.proto_embedding=nn.Embedding(n_proto,8)
        self.dst_embedding=nn.Embedding(n_dst,16)
        self.port_hidden=nn.Sequential(nn.Linear(hidden+8,hidden),nn.Tanh());self.port=nn.Linear(hidden,n_dst)
        self.byte_hidden=nn.Sequential(nn.Linear(hidden+24,hidden),nn.Tanh())
        self.component=nn.Linear(hidden,n_components);self.location=nn.Linear(hidden,n_components)
        self.logscale=nn.Linear(hidden,n_components)

    def context(self,ids,embedding):
        value=embedding(ids)
        return value if self.conditioned else torch.zeros_like(value)

    def destination(self,h,proto):
        return self.port(self.port_hidden(torch.cat((h,self.context(proto,self.proto_embedding)),dim=1)))

    def byte(self,h,proto,dst):
        value=self.byte_hidden(torch.cat((h,self.context(proto,self.proto_embedding),self.context(dst,self.dst_embedding)),dim=1))
        return self.component(value),3*torch.tanh(self.location(value)/3),self.logscale(value).clamp(-5,.7)

    def forward(self,features,proto,dst):
        h=self.shared(features)
        return self.protocol(h),self.destination(h,proto),self.byte(h,proto,dst)


def joint_loss(output,proto,dst,component,normal):
    pl,dl,(cl,loc,logs)=output;row=torch.arange(len(proto),device=proto.device)
    return (nn.functional.cross_entropy(pl,proto)+nn.functional.cross_entropy(dl,dst)+
            nn.functional.cross_entropy(cl,component)+censored_nll(loc[row,component],logs[row,component],normal).mean())
