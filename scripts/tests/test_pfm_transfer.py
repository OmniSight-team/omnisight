"""OMNI-1102 (D-71): the frozen backbone, the fresh head, scratch, training on some videos, and the slice. CPU,
stand-in vectors (the committed slice is checked against the committed samples)."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest
import torch

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


model_mod = _load("pfm_model", ROOT / "scripts" / "pfm_model.py")
train_mod = _load("train_pfm", ROOT / "scripts" / "train_pfm.py")
transfer = _load("pfm_transfer", ROOT / "scripts" / "pfm_transfer.py")
samples_mod = _load("pfm_samples", ROOT / "scripts" / "pfm_samples.py")
Config, PFM = model_mod.Config, model_mod.PFM


class FakeStore:
    def __init__(self, sequences):
        self.sequences, self.dim = sequences, sequences[0].shape[1]

    def batch(self, index, max_length):
        x = np.zeros((len(index), max_length, self.dim), np.float32)
        mask = np.zeros((len(index), max_length), bool)
        for row, i in enumerate(index):
            n = len(self.sequences[i])
            x[row, :n], mask[row, :n] = self.sequences[i], True
        return x, mask


def _data(domain: str, n: int, seed: int = 0, dim: int = 16):
    """`n` samples in windows of 4, alternately event and normal, random vectors; video `v{i // 4}`."""
    rng = np.random.default_rng(seed)
    event = "Crash" if domain == "ccd" else "Abuse"
    samples, sequences = [], []
    for i in range(n):
        is_event, k = (i // 4) % 2 == 0, i % 4 + 1
        samples.append({"label": event if is_event else "Normal", "tau_s": str(10.0 - k) if is_event else "",
                        "clip_key": f"v{i // 4}", "nominal_length_s": "30", "t_s": str(float(k)), "split": "train"})
        sequences.append(rng.normal(size=(k, dim)).astype(np.float32))
    return train_mod.Data(FakeStore(sequences), samples, range(n), domain).for_labels("event")


def _config(domain: str, **kw):
    return Config(**{"input_dim": 16, "domains": [domain], "max_length": 10, "width": 32, "heads": 2, "ff": 64,
                     "batch": 8, "epochs": 3, "labels": "event", "input": "minus_first", **kw})


def _source(tmp_path, seed: int = 0) -> Path:
    """A CCD-only run, 2 epochs; its `last.pt` stands for the source's `best.pt`."""
    out = tmp_path / f"source{seed}"
    train_mod.train(_config("ccd", epochs=2), {"ccd": _data("ccd", 32, seed)}, out, seed=seed, log=lambda *_: None)
    return out / "last.pt"


def _head(model):
    return {n: p.detach().clone() for n, p in model.named_parameters() if n.startswith("heads.")}


def test_a_frozen_backbone_is_bit_identical_after_training_and_only_the_head_learns(tmp_path):
    source = _source(tmp_path)
    before = train_mod.backbone_digest(train_mod.load(source)[0])
    config = _config("ucf_crime", freeze_backbone=True)
    torch.manual_seed(0)
    start_head = _head(PFM(config))  # the head train() starts from (same seed, same architecture)
    model, history = train_mod.train(config, {"ucf_crime": _data("ucf_crime", 48, 1)}, tmp_path / "tr", seed=0,
                                     backbone=source, log=lambda *_: None)
    assert len(history) == 3
    assert train_mod.backbone_digest(model) == before  # every backbone tensor, bit for bit
    assert train_mod.backbone_digest(train_mod.load(tmp_path / "tr" / "last.pt")[0]) == before  # and as saved
    assert any(not torch.equal(start_head[n], p) for n, p in _head(model).items())  # the head did learn
    assert set(train_mod.load(tmp_path / "tr" / "last.pt")[1]["backbone"]["digest"].values()) == set(before.values())


def test_only_the_heads_parameters_get_gradients_and_the_backbone_stays_without_dropout(tmp_path):
    model = PFM(_config("ucf_crime", freeze_backbone=True, dropout=0.5))
    train_mod.start_from_backbone(model, _source(tmp_path))
    model.train()
    assert model.heads.training and not model.backbone.training
    data = _data("ucf_crime", 16, 2)
    x, mask, y, tau = data.tensors(np.arange(16), 10, "cpu")
    assert torch.equal(model.backbone_out(x, mask), model.backbone_out(x, mask))  # no dropout: the same twice
    total, _ = model_mod.loss({"ucf_crime": model(x, mask, "ucf_crime")}, {"ucf_crime": (y, tau)}, model.config)
    total.backward()
    for name, p in model.named_parameters():
        if name.startswith("heads."):
            assert p.requires_grad and p.grad is not None and p.grad.abs().sum() > 0, name
        else:
            assert not p.requires_grad and p.grad is None, name
    assert {n for n, _ in model.backbone_parameters()} == {n for n, _ in model.named_parameters()
                                                           if not n.startswith("heads.")}


def test_the_transfer_head_is_fresh_and_the_same_seed_gives_both_arms_the_same_starting_head(tmp_path):
    source = _source(tmp_path)
    frozen = PFM(_config("ucf_crime", freeze_backbone=True))
    torch.manual_seed(3)
    transfer_model = PFM(_config("ucf_crime", freeze_backbone=True))
    torch.manual_seed(3)
    scratch_model = PFM(_config("ucf_crime"))
    for a, b in zip(_head(transfer_model).values(), _head(scratch_model).values()):
        assert torch.equal(a, b)
    head = _head(frozen)
    train_mod.start_from_backbone(frozen, source)
    assert all(torch.equal(head[n], p) for n, p in _head(frozen).items())  # loading the backbone leaves the head
    assert "heads.ucf_crime.weight" not in torch.load(source, weights_only=False)["model"]  # the source had none


def test_scratch_trains_the_backbone_too(tmp_path):
    config = _config("ucf_crime")
    torch.manual_seed(0)
    start = train_mod.backbone_digest(PFM(config))
    model, _ = train_mod.train(config, {"ucf_crime": _data("ucf_crime", 48, 1)}, tmp_path / "sc", seed=0,
                               log=lambda *_: None)
    assert train_mod.backbone_digest(model) != start
    assert all(p.requires_grad for p in model.parameters())


def test_a_frozen_backbone_needs_a_source_with_the_same_architecture(tmp_path):
    data = {"ucf_crime": _data("ucf_crime", 16)}
    with pytest.raises(ValueError, match="needs `backbone`"):
        train_mod.train(_config("ucf_crime", freeze_backbone=True), data, tmp_path / "a", seed=0)
    with pytest.raises(ValueError, match="width"):
        train_mod.train(_config("ucf_crime", freeze_backbone=True, width=64), data, tmp_path / "b", seed=0,
                        backbone=_source(tmp_path))


def test_a_transfer_run_resumes_as_if_never_stopped_and_refuses_another_backbone(tmp_path):
    source, other = _source(tmp_path, 0), _source(tmp_path, 1)
    config, data = _config("ucf_crime", freeze_backbone=True), {"ucf_crime": _data("ucf_crime", 48, 1)}
    quiet = lambda *_: None
    _, whole = train_mod.train(config, data, tmp_path / "whole", seed=0, backbone=source, log=quiet)
    train_mod.train(config, data, tmp_path / "cut", seed=0, backbone=source, stop_after=1, log=quiet)
    _, resumed = train_mod.train(config, data, tmp_path / "cut", seed=0, backbone=source, log=quiet)
    assert [h["loss"] for h in resumed] == pytest.approx([h["loss"] for h in whole])
    with pytest.raises(RuntimeError, match="another backbone"):
        train_mod.train(config, data, tmp_path / "cut", seed=0, backbone=other, log=quiet)
    scratch = _config("ucf_crime")
    train_mod.train(scratch, data, tmp_path / "sc", seed=0, stop_after=1, log=quiet)
    with pytest.raises(RuntimeError, match="another backbone"):  # a run started without one resumed with one
        train_mod.train(scratch, data, tmp_path / "sc", seed=0, backbone=source, log=quiet)


def test_old_configs_and_checkpoints_load_as_before(tmp_path):
    old = {k: v for k, v in _config("ccd").to_dict().items() if k != "freeze_backbone"}
    model = PFM(Config(**old))
    assert not model.config.freeze_backbone and all(p.requires_grad for p in model.parameters())
    out, data = tmp_path / "old", {"ccd": _data("ccd", 32)}
    train_mod.train(Config(**old), data, out, seed=0, stop_after=1, log=lambda *_: None)
    state = torch.load(out / "last.pt", weights_only=False)
    del state["backbone"]  # a checkpoint saved before OMNI-1102
    state["config"] = old
    torch.save(state, out / "last.pt")
    _, history = train_mod.train(Config(**old), data, out, seed=0, log=lambda *_: None)
    assert len(history) == 3
    train_mod.load(out / "last.pt")


def test_of_videos_keeps_every_window_of_the_chosen_videos_and_refuses_an_unknown_one():
    data = _data("ucf_crime", 32)
    part = data.of_videos(["v1", "v4"])
    assert sorted(set(part.clip_key)) == ["v1", "v4"] and len(part) == 8
    assert set(part.window) == {"v1|30", "v4|30"}
    with pytest.raises(ValueError, match="no ucf_crime sample"):
        data.of_videos(["v1", "nope"])


def _samples(n_event: int, n_normal: int) -> list[dict]:
    rows = [{"clip_key": f"E{i:03d}", "label": "Abuse", "split": "train"} for i in range(n_event)]
    rows += [{"clip_key": f"N{i:03d}", "label": "Normal", "split": "train"} for i in range(n_normal)]
    rows += [{"clip_key": "V000", "label": "Abuse", "split": "validation"}]
    return rows + rows[:5]  # a video has several samples


def test_the_slice_takes_ten_percent_of_each_kind_by_a_fixed_seed():
    rows = transfer.draw_slice(_samples(301, 680))
    kinds = [k for _, k in rows]
    assert kinds.count("event") == 30 and kinds.count("normal") == 68
    assert rows == sorted(rows) and len({k for k, _ in rows}) == 98
    assert all(k[0] == ("E" if kind == "event" else "N") for k, kind in rows)  # train only, kind right
    assert transfer.draw_slice(_samples(301, 680)) == rows
    assert transfer.draw_slice(_samples(301, 680), seed=1) != rows


def test_a_video_with_event_and_normal_samples_is_refused():
    with pytest.raises(ValueError, match="event and normal"):
        transfer.video_kinds([{"clip_key": "a", "label": "Abuse", "split": "train"},
                              {"clip_key": "a", "label": "Normal", "split": "train"}])


def test_the_committed_slice_is_d71s_rule_on_the_committed_samples():
    expected = transfer.draw_slice(samples_mod.read_samples(transfer.SAMPLES_FILE))
    assert transfer.read_slice() == [k for k, _ in expected]
    assert len(expected) == 98


def test_the_arms_differ_only_in_the_frozen_backbone_and_the_source_is_ccd_only():
    t, s = transfer.arm_config("transfer", 0.05), transfer.arm_config("scratch", 0.05)
    assert t.freeze_backbone and not s.freeze_backbone
    assert {k: v for k, v in t.to_dict().items() if k != "freeze_backbone"} == \
        {k: v for k, v in s.to_dict().items() if k != "freeze_backbone"}
    assert t.domains == ["ucf_crime"] and t.epochs == 120 and t.rank_gaps == {}
    assert t.distance_weights == {"ucf_crime": [8.0, 10.0]} and t.input == "minus_first" and t.labels == "event"
    src = transfer.source_config(3.0)
    assert src.domains == ["ccd"] and src.distance_weights == {"ccd": [0.0, 1.0]} and src.rank_gaps == {}
    assert all(getattr(src, k) == getattr(t, k) for k in train_mod.ARCHITECTURE)
    with pytest.raises(ValueError):
        transfer.arm_config("both", 0.05)
    assert transfer.run_id("transfer", 1, 37) == "pfm-sm5-tr-s1-e37"
    assert transfer.alpha_of(np.array([1.0, 3.0, np.nan])) == 1.0
