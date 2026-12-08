"""OMNI-1102 (D-71): what SM-5's runs share, so the notebook, the dry run and the tests use one copy.

- **The slice:** 10% of UCF-Crime's training videos, event and normal drawn separately (`round(0.1 × n)` of each),
  `numpy.random.default_rng(0)` choosing from the sorted clip keys. A video's kind comes from its train samples
  (no video has both). Written to `datasets/splits/ucf_crime_slice10.csv` (`clip_key,kind`, sorted)
- **The source:** CCD only, D-65's recipe A without UCF-Crime (Fix 1, no Fix 2), up to 120 epochs, patience 30
- **The arms:** UCF-Crime only, Fix 1, no Fix 2, exactly 120 epochs, no early stop. `transfer` freezes the backbone
  (loaded from the source's `best.pt` of the same seed); `scratch` trains everything from random weights. With the
  same seed both start from the same random head (the head is made after the backbone)
- `α` is `1 / var(τ)` of the training data's event samples (the slice's for the arms), 3 significant figures, as
  OMNI-X21

Make the slice file (once; it is committed):

    uv run python scripts/pfm_transfer.py

Tests: `uv run pytest scripts/tests/test_pfm_transfer.py`.
"""

import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pfm_model import DISTANCE_WEIGHTS, Config

ROOT = Path(__file__).resolve().parents[1]
SAMPLES_FILE = ROOT / "datasets" / "samples" / "ucf_crime.csv"
SLICE_FILE = ROOT / "datasets" / "splits" / "ucf_crime_slice10.csv"
SLICE_SHARE, SLICE_SEED = 0.10, 0
SEEDS = (0, 1, 2)
EPOCHS, SOURCE_PATIENCE = 120, 30
ARMS = ("transfer", "scratch")
RUN_PREFIX = {"source": "pfm-sm5-src", "transfer": "pfm-sm5-tr", "scratch": "pfm-sm5-sc"}
FOLDER = {"source": "sm5-src", "transfer": "sm5-transfer", "scratch": "sm5-scratch"}


def video_kinds(samples: list[dict], split: str = "train") -> dict[str, str]:
    """`{clip_key: "event" | "normal"}` for the videos with samples in `split`; a video with both is an error."""
    kinds: dict[str, set] = {}
    for s in samples:
        if s["split"] == split:
            kinds.setdefault(s["clip_key"], set()).add("normal" if s["label"] == "Normal" else "event")
    mixed = [k for k, v in kinds.items() if len(v) > 1]
    if mixed:
        raise ValueError(f"{len(mixed)} videos have event and normal samples, e.g. {mixed[0]}")
    return {k: v.pop() for k, v in kinds.items()}


def draw_slice(samples: list[dict], share: float = SLICE_SHARE, seed: int = SLICE_SEED) -> list[tuple[str, str]]:
    """D-71's slice: `round(share × n)` of the event videos and of the normal videos, each drawn without repeats
    by `default_rng(seed)` from that kind's sorted keys (event first, then normal, one generator). Sorted by key."""
    kinds = video_kinds(samples)
    rng = np.random.default_rng(seed)
    chosen = []
    for kind in ("event", "normal"):
        keys = sorted(k for k, v in kinds.items() if v == kind)
        picked = rng.choice(len(keys), size=round(share * len(keys)), replace=False)
        chosen += [(keys[i], kind) for i in picked]
    return sorted(chosen)


def write_slice(rows: list[tuple[str, str]], path: Path = SLICE_FILE) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["clip_key", "kind"])
        writer.writerows(rows)


def read_slice(path: Path = SLICE_FILE) -> list[str]:
    with open(path, newline="", encoding="utf-8") as f:
        return [r["clip_key"] for r in csv.DictReader(f)]


def alpha_of(tau: np.ndarray) -> float:
    """`1 / var(τ)` of the event samples (`τ` NaN on normal ones), to 3 significant figures (OMNI-X21)."""
    return float(f"{1.0 / np.nanvar(tau):.3g}")


def _config(domain: str, alpha: float, epochs: int, freeze: bool) -> Config:
    return Config(input_dim=512, domains=[domain], alphas={domain: alpha}, input="minus_first", labels="event",
                  epochs=epochs, distance_weights={domain: DISTANCE_WEIGHTS[domain]}, freeze_backbone=freeze)


def source_config(alpha_ccd: float, epochs: int = EPOCHS) -> Config:
    """The CCD-only source backbone: D-65's recipe A without UCF-Crime."""
    return _config("ccd", alpha_ccd, epochs, freeze=False)


def arm_config(arm: str, alpha_ucf: float, epochs: int = EPOCHS) -> Config:
    """A UCF-Crime arm: `transfer` (frozen backbone, fresh head) or `scratch` (all of it from random weights)."""
    if arm not in ARMS:
        raise ValueError(f"arm {arm!r}, expected one of {ARMS}")
    return _config("ucf_crime", alpha_ucf, epochs, freeze=arm == "transfer")


def run_id(part: str, seed: int, epoch: int) -> str:
    return f"{RUN_PREFIX[part]}-s{seed}-e{epoch}"


def folder(models_dir: Path, part: str, seed: int) -> Path:
    """`{models_dir}/pfm/{sm5-src | sm5-transfer | sm5-scratch}/seed{seed}`."""
    return Path(models_dir) / "pfm" / FOLDER[part] / f"seed{seed}"


def main() -> None:
    import pfm_samples

    rows = draw_slice(pfm_samples.read_samples(SAMPLES_FILE))
    write_slice(rows)
    events = sum(kind == "event" for _, kind in rows)
    print(f"{SLICE_FILE.relative_to(ROOT)}: {len(rows)} videos ({events} event, {len(rows) - events} normal)")


if __name__ == "__main__":
    main()
