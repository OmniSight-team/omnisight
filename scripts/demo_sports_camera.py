"""A sports camera for the demo (OMNI-1107): shows that a setting with no forecasting model raises no alert.

The served model forecasts surveillance and traffic only (D-71 dropped sports forecasting); the page marks a sports
camera "Search only, no forecasting" (OMNI-1106). This makes one, set up like the replay cameras (OMNI-919) so the only
difference is the setting: **watch-only** (on the wall, nothing ingested) and the rule detector off (sustained motion
3600 s), in group "Replay". Its picture is the simulator's `cam04` loop, not sports footage: no sports clip has
vectors, so a sports camera has nothing the forecaster could score, and pfm's registry has no sports entry anyway.

    uv run python scripts/demo_sports_camera.py          # create or reuse, and start watching
    uv run python scripts/demo_sports_camera.py --stop   # stop watching (the camera stays, Stopped)

Needs the stack up (`docker compose up -d`).
"""

import argparse
import json
import subprocess
import sys

NAME = "Demo · sports (search only)"
URL = "rtsp://mediamtx:8554/cam04"
GROUP = "Replay"
LOCATION = "Simulator feed cam04, set to sports"

INSIDE = r"""
import json, sys
sys.path.insert(0, "/workspace/services/query")
from app import ingestion_client
from app.db import SessionLocal
from app.models import Camera
from omnisight_common import CameraStatus, Domain
from sqlalchemy import select

stop, name, url, group, location = sys.argv[1] == "stop", *sys.argv[2:6]
with SessionLocal() as db:
    camera = db.scalars(select(Camera).where(Camera.name == name)).first()
    if stop:
        if camera is not None:
            ingestion_client.stop_worker(camera.id)
        print(json.dumps({"stopped": camera is not None}))
        sys.exit(0)
    if camera is None:
        camera = Camera(name=name, rtsp_url=url, location=location, group_name=group, domain=Domain.SPORTS,
                        status=CameraStatus.REGISTERED)
        db.add(camera)
    camera.domain, camera.capture_enabled = Domain.SPORTS, False
    camera.sustained_motion_s, camera.active_from, camera.active_until = 3600.0, None, None
    db.commit()
    result = ingestion_client.start_worker(camera.id, camera.rtsp_url, watch_only=True)
    if result.get("ok") or result.get("already_running"):
        camera.status = CameraStatus.CONNECTED
        db.commit()
    print(json.dumps({"camera_id": camera.id, "domain": camera.domain.value, "watching": bool(result.get("ok") or result.get("already_running")), "error": result.get("error")}))
"""


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--stop", action="store_true", help="stop watching the camera")
    args = parser.parse_args(argv)
    done = subprocess.run(
        ["docker", "compose", "exec", "-T", "query", "uv", "run", "--package", "omnisight-query", "python", "-",
         "stop" if args.stop else "start", NAME, URL, GROUP, LOCATION],
        input=INSIDE, capture_output=True, text=True, encoding="utf-8", check=False,
    )
    if done.returncode != 0:
        print(done.stderr, file=sys.stderr)
        return done.returncode
    print(json.dumps(json.loads(done.stdout.strip().splitlines()[-1]), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
