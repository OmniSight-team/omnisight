"""Query's one call to pfm (OMNI-1106): which settings the served model forecasts for."""

import httpx

from app.settings import settings


class PfmUnavailableError(Exception):
    pass


def served_settings() -> dict:
    """pfm's `{model_run_id, settings: [{domain, event, ...}]}`; `PfmUnavailableError` if it does not answer."""
    try:
        resp = httpx.get(f"{settings.pfm_base_url}/settings", timeout=settings.pfm_timeout_s)
        resp.raise_for_status()
    except httpx.HTTPError as exc:
        raise PfmUnavailableError(str(exc)) from exc
    return resp.json()
