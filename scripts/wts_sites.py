"""Make the three WTS scenarios of OMNI-1404 into sites, one site per scenario, one member per overhead view (D-75).

The views must be in the system first, with their vectors (the Colab route: `notebooks/encode_upload_gpu.ipynb`,
then `scripts/add_from_drive.py`). Each view is found by the SHA-256 of its file (D-47), read from the local copy
under `data/wts/videos/train/{scenario}/overhead_view/`, so a renamed upload still matches. A site that exists
already is left alone; run it again after adding more views.

    docker compose up -d
    uv run python scripts/wts_sites.py          # create what is missing, print every site
    uv run python scripts/wts_sites.py --check  # only say which views are in the system

**Overlaps (set by hand, OMNI-1404, written in D-75).** Each view was given a visibility of the scenario's event
(where the car meets the pedestrian), judged by eye on frames at the start of the captioned event and during the
collision phase: 0.8 the event in full view; 0.5 in view but at the frame's edge or partly hidden; 0.2 far in the
background. The overlap of two views is the lower of their two visibilities. Members are listed most visible first
(the first is the one a manual incident proposes). Every view of a scenario has the same number of frames and the
event happens at the same second in each, so all offsets are 0.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WTS = ROOT / "data" / "wts" / "videos" / "train"
MARK = "WTS_SITES_RESULT "

# scenario -> [(view file, visibility)], most visible first.
SCENARIOS: dict[str, list[tuple[str, float]]] = {
    "20231006_27_SN19_T1": [
        ("20231006_27_SN19_T1_192.168.0.12_2.mp4", 0.8),
        ("20231006_27_SN19_T1_192.168.0.13_1.mp4", 0.5),
        ("20231006_27_SN19_T1_192.168.0.14_1.mp4", 0.5),
        ("20231006_27_SN19_T1_192.168.0.11_1.mp4", 0.2),
    ],
    "20230707_25_SY1_T1": [
        ("20230707_25_SY1_T1_Camera3_2.mp4", 0.8),
        ("20230707_25_SY1_T1_Camera2_1.mp4", 0.5),
        ("20230707_25_SY1_T1_Camera4_0.mp4", 0.2),
    ],
    "20230929_31_CY5_T1": [
        ("20230929_31_CY5_T1_192.168.0.13_4.mp4", 0.8),
        ("20230929_31_CY5_T1_192.168.0.11_1.mp4", 0.5),
        ("20230929_31_CY5_T1_192.168.0.12_3.mp4", 0.2),
        ("20230929_31_CY5_T1_192.168.0.12_4.mp4", 0.2),
    ],
}


def site_name(scenario: str) -> str:
    return f"WTS {scenario}"


def overlaps(views: list[tuple[str, float]]) -> list[dict]:
    """Every pair of positions (1-based), with the lower of the two visibilities."""
    return [
        {"a": i + 1, "b": j + 1, "overlap": min(views[i][1], views[j][1])}
        for i in range(len(views)) for j in range(i + 1, len(views))
    ]


# --- inside query ---------------------------------------------------------------------------------------------------


def _inside(payload: dict, check_only: bool) -> dict:
    sys.path.insert(0, "/workspace/services/query")
    from app.db import SessionLocal
    from app.models import Site, Video
    from app.sites import MemberIn, OverlapIn, SiteIn, create_site, site_out
    from sqlalchemy import select

    out: dict = {"missing": [], "sites": []}
    with SessionLocal() as db:
        for scenario, spec in payload.items():
            ids = []
            for name, fingerprint in spec["views"]:
                video_id = db.scalar(select(Video.id).where(Video.fingerprint == fingerprint).order_by(Video.id))
                if video_id is None:
                    out["missing"].append(name)
                ids.append(video_id)
            site = db.scalar(select(Site).where(Site.name == spec["name"]))
            if site is None and not check_only and None not in ids:
                site = create_site(db, SiteIn(
                    name=spec["name"], kind="video", domain="traffic",
                    description=f"WTS train scenario {scenario}, overhead views (OMNI-1404)",
                    members=[MemberIn(video_id=v) for v in ids],
                    overlaps=[OverlapIn(**o) for o in spec["overlaps"]],
                ))
                db.commit()
            if site is not None:
                out["sites"].append(site_out(db, site).model_dump(mode="json"))
    return out


# --- on the laptop --------------------------------------------------------------------------------------------------


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(8 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main(check_only: bool) -> int:
    payload = {}
    for scenario, views in SCENARIOS.items():
        folder = WTS / scenario / "overhead_view"
        payload[scenario] = {
            "name": site_name(scenario),
            "views": [(name, _sha256(folder / name)) for name, _ in views],
            "overlaps": overlaps(views),
        }
    done = subprocess.run(
        ["docker", "compose", "exec", "-T", "query", "uv", "run", "--package", "omnisight-query", "python", "-",
         "--inside", json.dumps(payload), "--check" if check_only else "--create"],
        input=Path(__file__).read_bytes(), capture_output=True, check=False,
    )
    result = None
    for line in done.stdout.decode("utf-8", "replace").splitlines():
        if line.startswith(MARK):
            result = json.loads(line[len(MARK):])
    if result is None:
        sys.stderr.write(done.stdout.decode("utf-8", "replace")[-3000:] + done.stderr.decode("utf-8", "replace")[-3000:])
        return 1
    for name in result["missing"]:
        print(f"not in the system yet: {name}")
    for site in result["sites"]:
        print(f"\nsite {site['id']}: {site['name']} ({site['kind']}, {site['domain']})")
        for m in site["members"]:
            print(f"  {m['position']}. video {m['video_id']}  {m['name']}  offset {m['offset_s']:g} s")
        print("  overlaps: " + ", ".join(f"{o['a']}-{o['b']} {o['overlap']:g}" for o in site["overlaps"]))
    return 1 if result["missing"] else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]:
        print(MARK + json.dumps(_inside(json.loads(sys.argv[2]), sys.argv[3] == "--check")))
        sys.exit(0)
    if sys.argv[1:] in (["-h"], ["--help"]):
        print(__doc__)
        sys.exit(0)
    sys.exit(main(check_only=sys.argv[1:] == ["--check"]))
