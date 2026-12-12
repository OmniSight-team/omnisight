"""`GET /forecasting/settings` (OMNI-1106): for every setting a camera can have, whether the model forecasts for it.

The answer is pfm's registry (D-72), passed on: the page never decides by itself which setting has a model, so a
setting added to the registry gets its forecasts and loses its "search only" mark without touching the page.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from omnisight_common import Domain

from app import pfm_client
from app.deps import get_current_user
from app.models import User
from app.schemas import ForecastingSettingOut

router = APIRouter(prefix="/forecasting", tags=["forecasting"])


@router.get("/settings", response_model=list[ForecastingSettingOut])
def forecasting_settings(_user: User = Depends(get_current_user)) -> list[ForecastingSettingOut]:
    try:
        served = pfm_client.served_settings()
    except pfm_client.PfmUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=f"pfm unavailable: {exc}") from exc
    by_domain = {row["domain"]: row for row in served["settings"]}
    return [
        ForecastingSettingOut(
            domain=d,
            forecasting=d.value in by_domain,
            event=by_domain.get(d.value, {}).get("event"),
            model_run_id=served["model_run_id"],
        )
        for d in Domain
    ]
