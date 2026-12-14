"""Check the vision-language model on Modal from the laptop (OMNI-1301, D-74).

Sends 8 frames of one clip to the OpenAI-compatible endpoint and prints the model's description
and the time of each call. The endpoint, the model and the key come from `.env` (`VLM_URL`,
`VLM_MODEL`, `VLM_API_KEY`: the Modal proxy auth token as `<token id>.<token secret>`); see
docs/operations-guide.md, section 10:

    uv run python scripts/check_vlm.py --video "<held-out crime clip>.mp4"
    uv run python scripts/check_vlm.py --video clip.mp4 --runs 6 --json out.json

The 8 frames are spread evenly over the clip (a check of the model, not Algorithm 6), each resized
to a long side of 448 px and sent as a JPEG, as D-74 sends evidence frames. Run it when the app has
scaled to zero (more than 10 minutes after the last call, or just after a deploy): the first call
is then the **cold** one (a container starts and the model loads); the others are **warm** and
give p50 and max. Nothing is sent before the first timed call, so it carries the whole start.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
from pathlib import Path

import cv2
import httpx

ROOT = Path(__file__).resolve().parents[1]
PROMPT = (
    "These are {n} frames from one surveillance camera, in time order. Describe in two or three "
    "sentences what happens, mentioning only what the frames show."
)


def read_env() -> dict[str, str]:
    env = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and not name.strip().startswith("#"):
            env[name.strip()] = value.strip().strip('"').strip("'")
    return env


def frames(video: Path, count: int, long_side: int) -> list[tuple[float, bytes]]:
    """`count` frames spread evenly over the clip: (seconds into it, JPEG bytes)."""
    capture = cv2.VideoCapture(str(video))
    if not capture.isOpened():
        raise SystemExit(f"cannot open {video}")
    total = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = capture.get(cv2.CAP_PROP_FPS) or 25.0
    picked = []
    for i in range(count):
        index = round((i + 0.5) * total / count)
        capture.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, image = capture.read()
        if not ok:
            continue
        height, width = image.shape[:2]
        scale = long_side / max(height, width)
        if scale < 1:
            image = cv2.resize(image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
        ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
        picked.append((index / fps, jpeg.tobytes()))
    capture.release()
    if len(picked) != count:
        raise SystemExit(f"read {len(picked)} of {count} frames from {video}")
    return picked


def describe(client: httpx.Client, url: str, model: str, picked: list[tuple[float, bytes]]) -> tuple[str, float, dict]:
    content: list[dict] = [{"type": "text", "text": PROMPT.format(n=len(picked))}]
    for seconds, jpeg in picked:
        content.append({"type": "text", "text": f"Frame at {seconds:.1f} s:"})
        content.append({"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}})
    body = {"model": model, "messages": [{"role": "user", "content": content}], "max_tokens": 200, "temperature": 0}
    start = time.perf_counter()
    response = client.post(url.rstrip("/") + "/chat/completions", json=body)
    elapsed = time.perf_counter() - start
    response.raise_for_status()
    answer = response.json()
    return answer["choices"][0]["message"]["content"].strip(), elapsed, answer.get("usage", {})


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--video", type=Path, required=True)
    parser.add_argument("--frames", type=int, default=8)
    parser.add_argument("--long-side", type=int, default=448)
    parser.add_argument("--runs", type=int, default=6, help="calls with the same frames: the first cold, the rest warm")
    parser.add_argument("--json", type=Path, help="also write the result here")
    args = parser.parse_args(argv)

    env = read_env()
    url, model, key = env.get("VLM_URL"), env.get("VLM_MODEL"), env.get("VLM_API_KEY")
    if not (url and model and key):
        raise SystemExit("set VLM_URL, VLM_MODEL and VLM_API_KEY in .env")

    picked = frames(args.video, args.frames, args.long_side)
    times, answers, usage = [], [], {}
    # A cold start loads about 16 GB of weights (the first ever also downloads them): wait long.
    with httpx.Client(headers={"Authorization": f"Bearer {key}"}, timeout=1500) as client:
        for run in range(args.runs):
            text, elapsed, usage = describe(client, url, model, picked)
            times.append(elapsed)
            answers.append(text)
            print(f"call {run + 1}: {elapsed:.2f} s" + (" (cold, if the app was scaled to zero)" if run == 0 else ""))
        served = client.get(url.rstrip("/") + "/models")
        served.raise_for_status()
        print("served:", [m["id"] for m in served.json()["data"]])
    warm = times[1:]
    print("\nclip:", args.video.name, "| frames at", ", ".join(f"{s:.1f} s" for s, _ in picked))
    print("description (call 1):\n ", answers[0])
    if any(a != answers[0] for a in answers[1:]):
        print("note: the description differed between calls")
    result = {
        "clip": args.video.name,
        "model": model,
        "frames": args.frames,
        "long_side": args.long_side,
        "runs": args.runs,
        "cold_s": round(times[0], 2),
        "warm_p50_s": round(percentile(warm, 0.5), 2) if warm else None,
        "warm_max_s": round(max(warm), 2) if warm else None,
        "usage_last_call": usage,
        "description": answers[0],
    }
    print(f"\ntime per call: cold {result['cold_s']} s; warm p50 {result['warm_p50_s']} s, max {result['warm_max_s']} s ({len(warm)} calls)")
    if args.json:
        args.json.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
