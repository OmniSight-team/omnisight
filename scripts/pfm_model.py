"""The PFM model (OMNI-904) lives in `services/pfm/pfm/model.py` since OMNI-910, so the service that serves it and
the scripts that train it share one copy. This re-exports it for `train_pfm.py`, the tests and the notebooks.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "services" / "pfm"))

from pfm.model import *  # noqa: E402,F403
from pfm.model import (  # noqa: E402,F401
    CLASSES, DISTANCE_WEIGHTS, INPUTS, LABELS, PFM, RANK_GAPS, Config, backbone_digest, class_names, distance_weight,
    domain_loss, kappa, loss, ranking_loss,
)
