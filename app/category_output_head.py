"""Learned destination/protocol outputs on frozen native decoder features."""
import torch
from torch import nn


class CategoryOutputHead(nn.Module):
    def __init__(self,feature_dim,n_destination,n_protocol,hidden=128):
        super().__init__()
        self.shared=nn.Sequential(nn.Linear(feature_dim,hidden),nn.Tanh())
        self.destination=nn.Linear(hidden,n_destination);self.protocol=nn.Linear(hidden,n_protocol)

    def forward(self,features):
        hidden=self.shared(features)
        return self.destination(hidden),self.protocol(hidden)


def sample_categories(logits,generator):
    return torch.multinomial(logits.softmax(-1),1,generator=generator).squeeze(-1)
