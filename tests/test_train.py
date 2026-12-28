import torch

from degrees import train


def test_leftovers_of_a_failed_run_do_not_reach_the_next():
    model = torch.nn.Linear(2, 1)
    model.weight.grad = torch.ones_like(model.weight)
    train.fit(model, None, [], 1e-3, 16, 0, "cpu")
    assert model.weight.grad is None
