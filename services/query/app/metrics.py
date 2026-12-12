"""`GET /metrics/sm1` (OMNI-713) and `GET /metrics/sm5` (OMNI-1105): SM-1 and SM-5 as measured on Colab, read from
the result files committed beside this module. The API measures nothing: `scripts/measure_sm1.py` and
`scripts/write_sm5_result.py` wrote the files."""

import json
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status

from app.deps import get_current_user
from app.models import User
from app.schemas import Sm1Out, Sm5Out

router = APIRouter(prefix="/metrics", tags=["metrics"])

SM1_RESULT = Path(__file__).with_name("sm1_result.json")
NOT_MEASURED = "SM-1 has not been measured yet"
SM5_RESULT = Path(__file__).with_name("sm5_result.json")
SM5_NOT_MEASURED = "SM-5 has not been measured yet"


@router.get("/sm1", response_model=Sm1Out)
def sm1(_user: User = Depends(get_current_user)) -> Sm1Out:
    if not SM1_RESULT.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=NOT_MEASURED)
    return Sm1Out(**json.loads(SM1_RESULT.read_text(encoding="utf-8")))


@router.get("/sm5", response_model=list[Sm5Out])
def sm5(_user: User = Depends(get_current_user)) -> list[Sm5Out]:
    """SM-5 per seed and the mean (`seed` null), read-only (D-71, OMNI-1104)."""
    if not SM5_RESULT.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=SM5_NOT_MEASURED)
    return [Sm5Out(**row) for row in json.loads(SM5_RESULT.read_text(encoding="utf-8"))["rows"]]
