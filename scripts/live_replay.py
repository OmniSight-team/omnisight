"""Live replay (OMNI-919): a stored clip plays as a live camera, and its alert pops up while it plays.

The laptop has no GPU, so a real camera gets no clip vectors (OMNI-X04 is the real fix, later). The held-out
clips added in OMNI-911 already have their InternVideo2 vectors from Colab. This streams one of them **as a camera**
at real speed and feeds its stored vectors to the forecaster in step with the stream, so the model's alert appears
on screen **before** the crash or the crime, as it will with a GPU making the vectors live. The camera says so on
screen: "Replay: vectors computed in advance on Colab".

    uv run python scripts/live_replay.py 5 --camera "..." --wait   # slow setup first, then Enter starts the camera
    docker compose up -d                                  # the stack; mediamtx recreated once for the replay path
    uv run python scripts/live_replay.py 5 --camera "Demo · crash (replay)"       # video id 5, once, no loop
    uv run python scripts/live_replay.py --reset          # delete the replay alerts, to run again

Open the camera wall (Live Monitoring) or the Alerts page first: the camera tile appears when the run starts.

What it does, in order:

1. **Camera:** creates or reuses the camera with that name (group "Replay", stream `rtsp://mediamtx:8554/replay<id>`);
   its rule detector is off (sustained motion 3600 s), so only the model raises alerts on it. Real cameras are untouched.
2. **Stream:** the clip is copied into `mediamtx` and published with `ffmpeg` at real speed, once. It starts with a
   still of the clip's first frame for `--lead` seconds (default 15), so the camera is already being captured when the
   clip begins; the clip's own clock starts after the still.
3. **Capture:** `ingestion` starts capturing the camera, so it shows on the wall like any camera.
4. **Replay:** `python -m pfm.replay` in the `pfm` service waits for the clip's first second, then every second `t`
   reads the clip vectors up to `t` (never later ones) and scores them with the served forecaster (`θ_d`, D-68
   window, D-69 runs); the first point of a run raises one model alert for the replay camera.
5. At the end the capture stops (the tile says Stopped; `--keep` leaves it running) and the times print:
   when each alert came in clip time, and the clip's own event time is in `docs/demo.md`.

Needs the video's clip vectors (added with `scripts/add_from_drive.py --clip ...`) and the served forecaster. The
alert's expected time and score come from the model as in OMNI-912.
"""

import argparse
import json
import queue
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

MARK = "LIVE_REPLAY "
GROUP = "Replay"
LOCATION = "Replay: vectors computed in advance on Colab"
PATH_PREFIX = "replay"

# --- inside query ---------------------------------------------------------------------------


def _handle(command: str, args: list[str]) -> dict:
    sys.path.insert(0, "/workspace/services/query")
    from app import ingestion_client
    from app.db import SessionLocal
    from app.models import Alert, Camera, Video
    from omnisight_common import CameraStatus, Domain
    from omnisight_common.frame_vectors import qdrant_client
    from qdrant_client import models
    from sqlalchemy import delete, select

    from app.settings import settings

    def say(**data) -> dict:
        return data

    with SessionLocal() as db:
        if command == "prepare":
            video_id, name, run = int(args[0]), args[1], args[2]
            video = db.get(Video, video_id)
            if video is None:
                return say(problem=f"no video {video_id}")
            page, _ = qdrant_client(settings).scroll(
                settings.clip_collection, limit=1, with_vectors=False, with_payload=["domain"],
                scroll_filter=models.Filter(must=[
                    models.FieldCondition(key="footage", match=models.MatchValue(value=f"video:{video_id}"))]),
            )
            if not page:
                return say(problem=f"video {video_id} has no clip vectors: add it with add_from_drive.py --clip")
            domain = Domain(page[0].payload["domain"])
            # A new stream path for every run (`replay<video>_<run>`): the wall's player and MediaMTX's HLS session are
            # then new too. A player left open from an earlier run kept its old session and got 401 on every reload.
            stream = f"{PATH_PREFIX}{video_id}_{run}"
            url = f"rtsp://mediamtx:8554/{stream}"
            # One replay camera per clip: found by its stream's start, so a different name (or a typo) never makes a
            # second camera for the same clip; the name given then renames it.
            mine = f"rtsp://mediamtx:8554/{PATH_PREFIX}{video_id}\\_%"
            camera = db.scalars(select(Camera).where(Camera.rtsp_url.like(mine, escape="\\"), Camera.group_name == GROUP)
                                .order_by(Camera.id)).first()
            if camera is None:
                camera = db.scalars(select(Camera).where(Camera.name == name)).first()
            if camera is not None and camera.group_name == GROUP:
                camera.name = name
            if camera is None:
                camera = Camera(name=name, rtsp_url=url, location=LOCATION, group_name=GROUP, domain=domain,
                                status=CameraStatus.REGISTERED)
                db.add(camera)
            elif camera.group_name != GROUP:
                return say(problem=f"camera {name!r} exists and is not a replay camera: pick another name")
            # The location names the stream, which the wall plays as video (`replay<video id>`).
            camera.rtsp_url, camera.location, camera.domain = url, f"{LOCATION} ({stream})", domain
            # The rule detector is off for it: only the model raises alerts on a replay.
            camera.sustained_motion_s, camera.active_from, camera.active_until = 3600.0, None, None
            if camera.status == CameraStatus.DISABLED:
                camera.status = CameraStatus.REGISTERED
            db.commit()
            return say(camera_id=camera.id, path=video.path, filename=video.filename, duration_s=video.duration_s,
                       rtsp_path=stream, rtsp_url=url, domain=domain.value)

        if command == "start":
            camera = db.get(Camera, int(args[0]))
            # Watch-only (OMNI-919): the picture on the wall, nothing ingested. `capture_enabled` stays off, so
            # the resume check never turns it into a normal worker.
            result = ingestion_client.start_worker(camera.id, camera.rtsp_url, watch_only=True)
            if result.get("already_running") or result.get("ok"):
                camera.status = CameraStatus.CONNECTED
                db.commit()
            return say(ok=bool(result.get("ok") or result.get("already_running")), error=result.get("error"))

        if command == "stop":
            camera = db.get(Camera, int(args[0]))
            camera.capture_enabled = False
            db.commit()
            ingestion_client.stop_worker(camera.id)
            return say(ok=True)

        if command == "check":
            # What a replay must leave alone (OMNI-919): the vectors and what a search over them returns.
            client, out = qdrant_client(settings), {}
            for col in client.get_collections().collections:
                out[col.name] = client.count(col.name, exact=True).count
            probe = {}
            for col in (settings.frame_collection, settings.clip_collection):
                if col in out and out[col]:
                    first = client.scroll(col, limit=1, with_vectors=True)[0][0]
                    probe[col] = [int(p.id) for p in client.query_points(col, query=first.vector, limit=10).points]
            from sqlalchemy import func

            ids = db.scalars(select(Camera.id).where(Camera.group_name == GROUP)).all()
            from app.models import Segment

            stored = db.scalar(select(func.count()).select_from(Segment).where(Segment.camera_id.in_(ids))) if ids else 0
            return say(vectors=out, nearest=probe, replay_segments=stored)

        if command == "delete":
            from sqlalchemy import text

            ids = list(db.scalars(select(Camera.id).where(Camera.group_name == GROUP)).all())
            for camera_id in ids:
                try:
                    ingestion_client.stop_worker(camera_id)
                except Exception:  # no worker, or ingestion down: the rows go anyway
                    pass
            gone = 0
            if ids:
                gone = len(db.execute(delete(Alert).where(Alert.camera_id.in_(ids)).returning(Alert.id)).all())
                for table in ("camera_stats", "segments"):  # a replay stores no frames; stats only if reported
                    db.execute(text(f"delete from {table} where camera_id = any(:ids)"), {"ids": ids})
                db.execute(text("delete from cameras where id = any(:ids)"), {"ids": ids})
            db.commit()
            return say(cameras=len(ids), alerts=gone)

        if command == "reset":
            ids = db.scalars(select(Camera.id).where(Camera.group_name == GROUP)).all()
            gone = db.execute(delete(Alert).where(Alert.camera_id.in_(ids)).returning(Alert.id)).all() if ids else []
            db.commit()
            return say(deleted=len(gone), cameras=len(ids))
    return say(problem=f"unknown command {command}")


def _session() -> int:
    """Inside query, for the whole run: one line of JSON in `[command, args...]`, one `MARK` line out. Query's code
    is imported once, so `start` costs the call and not a few seconds of start-up while the clip plays."""
    for line in sys.stdin:
        command, *args = json.loads(line)
        try:
            answer = _handle(command, args)
        except Exception as exc:  # reported to the host, which decides
            answer = {"problem": f"{type(exc).__name__}: {exc}"}
        print(MARK + json.dumps(answer), flush=True)
    return 0


# --- on the host ----------------------------------------------------------------------------


def _compose(*args: str, **kwargs) -> subprocess.CompletedProcess:
    kwargs.setdefault("stdin", subprocess.DEVNULL)  # never read the terminal: `--wait` needs the Enter
    return subprocess.run(["docker", "compose", *args], **kwargs)


class Query:
    """A process inside `query` that answers `ask(command, ...)` (see `_session`)."""

    def __init__(self) -> None:
        _compose("cp", str(Path(__file__).resolve()), "query:/tmp/live_replay.py", check=True, capture_output=True)
        self.process = subprocess.Popen(
            ["docker", "compose", "exec", "-T", "query", "uv", "run", "--package", "omnisight-query", "python",
             "/tmp/live_replay.py", "--inside"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
        )
        self.lock = threading.Lock()

    def ask(self, *command: str) -> dict:
        with self.lock:
            self.process.stdin.write(json.dumps(list(command)) + "\n")
            self.process.stdin.flush()
            seen = []
            for line in iter(self.process.stdout.readline, ""):
                if line.startswith(MARK):
                    return json.loads(line[len(MARK):])
                seen.append(line)
        raise RuntimeError(f"query did not answer {command[0]}: {''.join(seen)[-2000:]}")

    def close(self) -> None:
        self.process.stdin.close()
        self.process.wait(timeout=30)


def _snapshot(query: "Query") -> dict:
    """The things a replay must not change: the embedding queue, the vectors and what a nearest-vector search over them
    returns, the replay cameras' stored frames, the AI workers' CPU."""
    state = query.ask("check")
    queues = _compose("exec", "-T", "rabbitmq", "rabbitmqctl", "list_queues", "name", "messages",
                      capture_output=True, text=True).stdout
    embed = next((int(line.split()[1]) for line in queues.splitlines()
                  if line.split() and line.split()[0] == "omnisight.embed"), None)
    stats = subprocess.run(["docker", "stats", "--no-stream", "--format", "{{.Name}} {{.CPUPerc}}"],
                           capture_output=True, text=True).stdout
    cpu = next((float(line.split()[1].rstrip("%")) for line in stats.splitlines() if "ai-workers" in line), None)
    return {**state, "embed_queue": embed, "ai_workers_cpu": cpu}


def _verdict(before: dict, after: dict) -> list[str]:
    """What changed that must not have: empty if the replay left everything alone."""
    bad = []
    if after["embed_queue"] != 0:
        bad.append(f"embedding queue {before['embed_queue']} -> {after['embed_queue']} (must stay 0)")
    if after["vectors"] != before["vectors"]:
        bad.append(f"vector counts {before['vectors']} -> {after['vectors']}")
    if after["nearest"] != before["nearest"]:
        bad.append("a nearest-vector search returns other results")
    if after["replay_segments"] != 0:
        bad.append(f"{after['replay_segments']} frames stored for the replay cameras")
    if after["ai_workers_cpu"] is not None and after["ai_workers_cpu"] > 25:
        bad.append(f"ai-workers at {after['ai_workers_cpu']}% CPU (idle expected)")
    return bad


def _pump(stream, out: "queue.Queue[str | None]") -> None:
    for line in iter(stream.readline, ""):
        out.put(line.rstrip("\n"))
    out.put(None)


def _ffmpeg_command(file: str, rtsp_path: str, lead_s: float) -> list[str]:
    """Publish `file` once at real speed: the first frame held for `lead_s`, then the clip. `realtime` paces the
    output (a plain `-re` would let the held frames through in a burst)."""
    return [
        "ffmpeg", "-nostdin", "-loglevel", "error", "-progress", "pipe:1", "-stats_period", "0.2",
        "-i", file, "-an",
        "-vf", f"tpad=start_duration={lead_s}:start_mode=clone,fps=25,realtime,format=yuv420p",
        "-c:v", "libx264", "-preset", "veryfast", "-tune", "zerolatency", "-bf", "0", "-g", "25",
        "-f", "rtsp", "-rtsp_transport", "tcp", f"rtsp://localhost:8554/{rtsp_path}",
    ]


def replay(video_id: int, name: str, lead_s: float, tick_s: float, keep: bool, wait: bool = False,
           delay_s: float = 0.0) -> int:
    query = Query()
    held: dict = {}
    try:
        return _replay(query, video_id, name, lead_s, tick_s, keep, wait, delay_s, held)
    finally:
        # However the run ends (an error, Ctrl-C), no worker is left reconnecting to a stream that is gone, and no
        # publisher is left on the path.
        if held.get("camera_id") is not None and not keep:
            try:
                query.ask("stop", str(held["camera_id"]))
            except Exception:
                pass
        if held.get("rtsp_path"):
            _compose("exec", "-T", "mediamtx", "pkill", "-f", f"8554/{held['rtsp_path']}",
                     check=False, capture_output=True)
        query.close()


def _replay(query: Query, video_id: int, name: str, lead_s: float, tick_s: float, keep: bool, wait: bool,
            delay_s: float = 0.0, held: dict | None = None) -> int:
    held = held if held is not None else {}
    before = _snapshot(query)
    print(f"before: embed queue {before['embed_queue']}, ai-workers {before['ai_workers_cpu']}% CPU, "
          f"vectors {before['vectors']}")
    prep = query.ask("prepare", str(video_id), name, str(int(time.time()) % 1_000_000))
    if prep.get("problem"):
        print(prep["problem"])
        return 1
    camera_id, rtsp_path = prep["camera_id"], prep["rtsp_path"]
    held.update(camera_id=camera_id, rtsp_path=rtsp_path)
    # A clean start: nothing of an earlier or interrupted run on this camera or this stream.
    query.ask("stop", str(camera_id))
    _compose("exec", "-T", "mediamtx", "pkill", "-f", f"8554/{PATH_PREFIX}{video_id}_", check=False, capture_output=True)
    print(f"camera {camera_id} {name!r}: {prep['filename']} ({prep['domain']}), stream /{rtsp_path}")

    inside_file = f"/tmp/{rtsp_path}.mp4"
    with tempfile.TemporaryDirectory() as scratch:
        local = Path(scratch) / f"{rtsp_path}.mp4"
        _compose("cp", f"query:{prep['path']}", str(local), check=True, capture_output=True)
        _compose("cp", str(local), f"mediamtx:{inside_file}", check=True, capture_output=True)

    # The forecaster side first: its model loads while the held frame plays, and waits for "go".
    pfm = subprocess.Popen(
        ["docker", "compose", "exec", "-T", "-w", "/workspace/services/pfm", "pfm", "uv", "run", "--package",
         "omnisight-pfm", "python", "-m", "pfm.replay", str(video_id), str(camera_id), "--tick", str(tick_s)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    pfm_lines: "queue.Queue[str | None]" = queue.Queue()
    threading.Thread(target=_pump, args=(pfm.stdout, pfm_lines), daemon=True).start()
    seen: list[str] = []
    deadline = time.monotonic() + 90
    while True:
        try:
            line = pfm_lines.get(timeout=max(0.1, deadline - time.monotonic()))
        except queue.Empty:
            line = None
        if line is None:
            print("pfm.replay did not become ready:\n" + "\n".join(seen[-15:]))
            pfm.kill()
            return 1
        seen.append(line)
        if line.startswith("REPLAY_READY"):
            print(line)
            break

    if wait:  # everything slow is done: the model is loaded, the clip is in place
        input("ready: press Enter to start the camera ")
    ffmpeg = subprocess.Popen(
        ["docker", "compose", "exec", "-T", "mediamtx", *_ffmpeg_command(inside_file, rtsp_path, lead_s)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    progress: "queue.Queue[str | None]" = queue.Queue()
    threading.Thread(target=_pump, args=(ffmpeg.stdout, progress), daemon=True).start()

    started = went = False
    t_go = None
    problems: list[str] = []
    capture = {}

    def start_capture() -> None:
        time.sleep(1.0)  # the stream is up a moment after the first progress line
        for _ in range(3):
            capture.update(query.ask("start", str(camera_id)))
            if capture.get("ok"):
                return
            time.sleep(2)

    thread = None
    t_begin = time.monotonic()
    while True:
        line = progress.get()
        if line is None:
            break
        if not line.startswith(("out_time_us=", "progress=")):
            if "=" not in line.split(" ")[0]:  # ffmpeg's own words, not its progress keys
                problems.append(line)
            continue
        if line.startswith("out_time_us=") and line[12:].lstrip("-").isdigit():
            out_s = int(line[12:]) / 1e6
            if not started and out_s >= 0:
                started = True
                print(f"stream up after {time.monotonic() - t_begin:.1f} s: capturing the camera")
                thread = threading.Thread(target=start_capture, daemon=True)
                thread.start()
            if not went and out_s >= lead_s:
                went = True
                t_go = time.monotonic()
                time.sleep(delay_s)  # the wall's player runs a little behind the stream (HLS)
                pfm.stdin.write("go\n")
                pfm.stdin.flush()
                print(f"the clip starts (stream at {out_s:.1f} s): replay of its vectors started")
    ffmpeg.wait()
    if thread is not None:
        thread.join(timeout=60)
    if problems:
        print("ffmpeg said:\n" + "\n".join(problems[-10:]))
    captured = bool(capture.get("ok"))
    if not captured:
        print(f"WARNING: the camera was not captured ({capture.get('error')}); alerts still raised, no tile")

    pfm.stdin.close()
    while True:
        line = pfm_lines.get()
        if line is None:
            break
        print(line)
        seen.append(line)
    pfm.wait()
    _compose("exec", "-T", "mediamtx", "rm", "-f", inside_file, check=False, capture_output=True)
    if not keep and captured:
        query.ask("stop", str(camera_id))
    alerts = [line for line in seen if line.startswith("REPLAY_ALERT")]
    if t_go is None:
        print("the clip never started")
        return 1
    print(f"{len(alerts)} alert(s) raised for camera {camera_id} during the clip")
    time.sleep(3)  # let anything the replay might have queued show up
    after = _snapshot(query)
    print(f"after:  embed queue {after['embed_queue']}, ai-workers {after['ai_workers_cpu']}% CPU, "
          f"vectors {after['vectors']}")
    bad = _verdict(before, after)
    for line in bad:
        print("CHANGED: " + line)
    print("the replay left the embedding queue, the vectors, search and the AI workers alone" if not bad
          else "FAIL: the replay changed what it must not")
    return 0 if alerts and pfm.returncode == 0 and not bad else 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("video_id", type=int, nargs="?", help="the id of a video that has clip vectors")
    parser.add_argument("--camera", default="Demo (replay)", help="the replay camera's name (created or reused)")
    parser.add_argument("--lead", type=float, default=15.0, help="seconds of the still frame before the clip: the wall needs about 10 s to show the camera and load its player")
    parser.add_argument("--tick", type=float, default=1.0, help="seconds between the forecaster's steps")
    parser.add_argument("--wait", action="store_true",
                        help="do the slow setup (model load), then wait for Enter before the camera starts")
    parser.add_argument("--delay", type=float, default=1.0,
                        help="seconds the forecaster waits after the clip starts, for the wall's video player, "
                             "which runs about this far behind the stream (default 1)")
    parser.add_argument("--keep", action="store_true", help="leave the camera being captured at the end")
    parser.add_argument("--delete", action="store_true", help="delete every replay camera and its alerts, and exit")
    parser.add_argument("--reset", action="store_true", help="delete the replay cameras' alerts and exit")
    args = parser.parse_args(argv)
    if args.delete:
        query = Query()
        try:
            result = query.ask("delete")
        finally:
            query.close()
        print(f"deleted {result['cameras']} replay camera(s) and {result['alerts']} alert(s)")
        return 0
    if args.reset:
        query = Query()
        try:
            result = query.ask("reset")
        finally:
            query.close()
        print(f"deleted {result['deleted']} replay alert(s) on {result['cameras']} replay camera(s)")
        return 0
    if args.video_id is None:
        parser.error("a video id is needed (or --reset)")
    return replay(args.video_id, args.camera, args.lead, args.tick, args.keep, args.wait, args.delay)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]:
        sys.exit(_session())
    sys.exit(main(sys.argv[1:]))
