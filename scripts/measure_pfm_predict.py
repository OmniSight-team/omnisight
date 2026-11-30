"""OMNI-910 / NFR-3: time per forecast, `GET /predict/{segment_id}` on the running `pfm` service (this laptop's CPU).

Every segment with a clip vector is asked once, in footage and time order, over HTTP inside the service's container
(the service has no host port). The time is the whole request: the window read from Qdrant (D-68), the model, the
answer. The first request is reported apart (warm-up) and kept in the numbers.

    docker compose exec -T pfm uv run --package omnisight-pfm python - < scripts/measure_pfm_predict.py
"""

import collections
import json
import statistics
import time
import urllib.request

from qdrant_client import QdrantClient

q = QdrantClient(host="qdrant", port=6333, timeout=30)
points, offset = [], None
while True:
    page, offset = q.scroll("clip_vectors", limit=2000, offset=offset, with_payload=["footage", "timestamp_s", "domain"])
    points += [(p.payload["footage"], p.payload["timestamp_s"], int(p.id), p.payload["domain"]) for p in page]
    if offset is None:
        break
points.sort()
health = json.loads(urllib.request.urlopen("http://localhost:8000/health").read())
print("model:", health["model"])

secs, answers, refused = [], [], collections.Counter()
for footage, _t, sid, domain in points:
    start = time.perf_counter()
    try:
        answers.append((footage, domain, json.loads(urllib.request.urlopen(f"http://localhost:8000/predict/{sid}").read())))
    except urllib.error.HTTPError as e:
        refused[(domain, e.code)] += 1
    secs.append(time.perf_counter() - start)

print(f"{len(points)} segments, {len({p[0] for p in points})} footage; answered {len(answers)}, refused {dict(refused)}")
print(f"first request {secs[0] * 1000:.0f} ms")
s = sorted(secs)
print(f"time per forecast: p50 {statistics.median(s) * 1000:.0f} ms, p95 {s[int(0.95 * (len(s) - 1))] * 1000:.0f} ms, "
      f"max {s[-1] * 1000:.0f} ms")
for d in sorted({a[2]["domain"] for a in answers}):
    mine = [a[2] for a in answers if a[2]["domain"] == d]
    n = collections.Counter(a["vectors"] for a in mine)
    print(f"{d}: {len(mine)} forecasts, event coming {sum(a['event_coming'] for a in mine)}, "
          f"score median {statistics.median(a['score'] for a in mine):.3f}, θ {mine[0]['theta']:.4f}, "
          f"window points: full {n[max(n)]} of {len(mine)} at {max(n)}, median {statistics.median(a['vectors'] for a in mine)}")
print("example:", answers[len(answers) // 2][2])
