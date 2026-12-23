# Operating OmniSight by hand

Where everything is, how it is stored, and the commands to run, inspect and reset the system.
All commands run in a terminal opened in the `phase-b` folder.

---

## 1. Start and stop

| What | Command |
|---|---|
| First time only: create the settings file | `cp .env.example .env`, then fill in the passwords |
| Start everything | `docker compose up -d` |
| Start after code changes (rebuild images) | `docker compose up -d --build` |
| See what is running and healthy | `docker compose ps` |
| Stop (keeps all data) | `docker compose stop` |
| Start again after a stop | `docker compose start` |
| Restart one service | `docker compose restart query` |
| Remove the containers (keeps all data) | `docker compose down` |
| **Remove containers and ALL data** | `docker compose down -v` (cannot be undone, see section 8) |
| Watch a service's log | `docker compose logs -f query` (Ctrl+C to stop watching) |
| Open a shell inside a service | `docker compose exec query bash` |

`ai-workers` takes about 1–2 minutes to load its models after a start; search answers "model
unavailable" until `docker compose ps` shows it **healthy**.

---

## 2. The services, and where to open them

| Service | Job | Open it at |
|---|---|---|
| `nginx` | HTTPS entry point | **https://localhost** (use this one) |
| `frontend` | The dashboard (Next.js) | http://localhost:3000 (playback only works through nginx) |
| `query` | The API: login, cameras, videos, search | http://localhost:8000/docs |
| `ingestion` | Reads every video and camera, runs the motion gate | (internal) |
| `consumer`, `consumer-live` | Store each frame's row (files, cameras) | (internal) |
| `ai-workers` | The models: SigLIP 2, InternVideo2 text, YOLO-World | (internal) |
| `postgres` | The database | `localhost:5432` (DBeaver) |
| `qdrant` | The vectors | (no port, see section 5) |
| `rabbitmq` | The queues between services | http://localhost:15672 |
| `mediamtx` | Simulated RTSP cameras | `rtsp://mediamtx:8554/…` (inside Docker) |

User names and passwords for Postgres, RabbitMQ and the admin login are in `.env`.

---

## 3. Where everything is stored

Data lives in **Docker volumes** (on your disk, managed by Docker), not in the project folder.

| Volume | Inside the containers | What it holds |
|---|---|---|
| `postgres_data` | `/var/lib/postgresql/data` | The database (section 4) |
| `video_storage` | `/data/videos` | Uploaded and dataset videos, as received |
| `frame_storage` | `/data/frames` | Full-size JPEG of every **kept** frame |
| `thumb_storage` | `/data/thumbs` | Small thumbnail of every kept frame |
| `preview_storage` | `/data/previews` | One current picture per live camera (overwritten) |
| `qdrant_data` | `/qdrant/storage` | The vectors (section 5) |
| `rabbitmq_data` | `/var/lib/rabbitmq` | Messages waiting in the queues |
| `frontend_node_modules` | `/app/node_modules` | Frontend packages (rebuilt, no data) |

**Folders in the project, not in Docker:**

| Folder | What it holds |
|---|---|
| `.env` | Settings and passwords (never committed) |
| `data/` | Local copy of the dataset clips the system loads (`/datasets` in `query`) |
| `datasets/` | Committed lists: splits, windows, hand-check and VIRAT samples |
| `models/pretrained/` | The downloaded model weights (SigLIP 2, InternVideo2, YOLO-World) |
| `infra/` | Config for nginx (incl. the HTTPS certificate), Qdrant, RabbitMQ, MediaMTX |

**How frame files are named:**

- An uploaded or dataset video: `/data/frames/<video_id>/<frame number, 6 digits>.jpg`, e.g.
  `/data/frames/3229/000137.jpg`; the thumbnail has the same name under `/data/thumbs/`
- A live camera: `/data/frames/camera-<camera_id>/<session>/<frame>.jpg`

Look at them: `docker compose exec query ls /data/frames` · copy one out:
`docker compose cp query:/data/frames/3229/000137.jpg .`

---

## 4. The database (Postgres)

Open it in DBeaver: host `localhost`, port `5432`, database, user and password from `.env`.

| Table | One row per | Main columns |
|---|---|---|
| `users` | account | email, role (operator, analyst, admin), lock state |
| `cameras` | camera | name, RTSP URL, state |
| `videos` | uploaded or dataset video | file path, size, length, fps, `source` (upload / dataset), `retention_until` |
| `segments` | frame (files: every frame; cameras: kept frames) | video or camera, time, motion score, kept or not and why, `frame_path`, `thumb_path` |
| `segment_hourly`, `camera_stats` | hour / camera | the dashboard's counts (kept up to date by triggers) |
| `dataset_manifest` | dataset clip (UCF-Crime, CCD, VIRAT) | dataset, clip name, event class and times, split, `video_id` if loaded |
| `event_windows` | lead-up window | start, end, class, split, **your hand-check verdict** |

Useful queries:

```sql
SELECT * FROM videos ORDER BY id;
SELECT video_id, count(*) AS frames, count(*) FILTER (WHERE frame_path IS NOT NULL) AS kept
  FROM segments GROUP BY video_id ORDER BY video_id;
```

---

## 5. The vectors (Qdrant)

| Collection | One point per | Size | Point id |
|---|---|---|---|
| `frame_vectors` | kept frame, **scene** vector (SigLIP 2) | 1152 numbers | the frame's `segments.id` |
| `clip_vectors` | kept frame, **action** vector (InternVideo2) | 512 numbers | the same `segments.id` |

Each point also carries: video or camera, time, source, dataset, frame and thumbnail paths, model.

Qdrant has no port open to your computer (on purpose). Ask it from inside `query`:

```bash
docker compose exec query uv run --package omnisight-query python -c "from qdrant_client import QdrantClient; c=QdrantClient('qdrant'); print({n: c.count(n).count for n in ['frame_vectors','clip_vectors']})"
```

Per-video progress is on screen: the "searchable so far" line under each video.

---

## 6. What happens to an upload, and where each step leaves its mark

| Step | Done by | Leaves |
|---|---|---|
| 1. The file arrives | `query` | a `videos` row; the file in `/data/videos` |
| 2. Every frame is checked by the motion gate (Algorithm 1) | `ingestion` | messages in RabbitMQ |
| 3. Each frame's row is written | `consumer` | `segments` rows; kept frames in `/data/frames` and `/data/thumbs` |
| 4. Each kept frame is encoded | `ai-workers` (about 9 s a frame on this laptop) | a point in `frame_vectors` |
| 5. Action vectors | Colab only (D-32), then `scripts/import_clip_vectors.py` | points in `clip_vectors` |

---

## 7. Scripts you will use

Run from `phase-b` with `uv run python scripts/<name>.py` (each script's top comment says how).

| Script | Does |
|---|---|
| `seed_admin.py` | Creates the admin account from `.env` |
| `copy_dataset_subsets.py` | Copies the chosen dataset clips from Drive into `data/` |
| `run_dataset_load.py <dataset>` | Loads them into the system |
| `import_frame_vectors.py`, `import_clip_vectors.py` | Copy vectors made on Colab from Drive into Qdrant |
| `backfill_embeddings.py` | Queues every kept frame that has no vector yet |
| `backfill_dashboard_rollup.py` | Rebuilds the dashboard counts |
| `uv run pytest` | All tests |

---

## 8. Resetting

**A. Everything** (users, cameras, datasets list, hand-check verdicts, footage, vectors):

```bash
docker compose down -v
docker compose up -d
uv run python scripts/seed_admin.py
```

**B. Footage only** (keeps users, cameras, the datasets list, windows and verdicts). Ask Claude
Code to check these steps against the code before the first time you run them:

1. In DBeaver: `DELETE FROM segments; DELETE FROM videos; TRUNCATE segment_hourly, camera_stats;`
2. Files: `docker compose exec query sh -c "rm -rf /data/videos/* /data/frames/* /data/thumbs/*"`
3. Vectors: delete the two collections (Qdrant), then `docker compose restart query`, which creates
   them again empty

---

## 9. My measurements

Fill in as you go through the system step by step.

| Date | What I did | What I measured | Result | Notes |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |

---

## 10. The vision–language model for reports, on Modal (slice 13)

The model that writes incident reports (D-74) runs on **Modal**, a serverless GPU service, in our own account:
`Qwen/Qwen2.5-VL-7B-Instruct` at a pinned revision, vLLM's OpenAI-compatible server, one GPU (an L4, else an A10G,
else an L40S). The code is
`services/reporter/modal_app.py`. It is not part of `docker compose`: it is deployed from the laptop and called
over HTTPS. Frames go only to this deployment.

| | |
|---|---|
| App | `omnisight-vlm` (one class, `Server`), one GPU from the fallback list **L4 → A10G → L40S**: Modal takes the first that is free (on 18 Dec no L4 was, and the container got an A10G). All have 24 GB or more; 4 CPU cores, 32 GiB |
| Model | `Qwen/Qwen2.5-VL-7B-Instruct` @ `cc594898…`, bf16, `vllm==0.21.0`, `transformers==5.8.1` |
| Weights | the volume `omnisight-hf-cache` (downloaded once, about 16 GB) |
| Idle | stops 10 minutes after the last request (scales to zero); never more than one container |
| Protection | Modal refuses any request without a proxy token of our workspace, before anything starts |
| Laptop `.env` | `VLM_URL` (the deployed URL + `/v1`), `VLM_MODEL`, `VLM_API_KEY` (`wk-….ws-…`), `MODAL_TOKEN_ID`, `MODAL_TOKEN_SECRET` |
| Cost | while a container runs, by the GPU it got: **L4 about $1.19 an hour**, **A10G about $1.44**, **L40S about $2.44** (the GPU $0.74 / $0.99 / $1.99, plus 4 cores $0.19 and 32 GiB $0.26; Modal's prices on 18 Dec 2026); nothing while scaled to zero. The Starter plan includes $30 a month. A report run that wakes it costs at least the load time plus the 10 idle minutes, about $0.25 |

### Set up (once)

1. Create the Modal account and set up billing (Ahmad, in the browser).
2. A token for this laptop: `uv run --with modal modal token new` (opens the browser), then copy the token id
   (`ak-…`) and secret (`as-…`) from `~/.modal.toml` into `.env` as `MODAL_TOKEN_ID` and `MODAL_TOKEN_SECRET`.
3. A proxy token for calling the endpoint:
   `uv run --env-file .env --with modal modal workspace proxy-tokens create`; put it in `.env` as
   `VLM_API_KEY=wk-….ws-…` (token id, a dot, token secret). On our workspace a new proxy token is **scoped to
   environments** and starts with none, so Modal refuses it (401) until it is allowed into the `main` environment,
   where the app is deployed: `uv run --env-file .env --with modal modal workspace proxy-tokens allow <token id> main`
   (the `wk-…` part)
4. Deploy (below). The first deploy builds the image (several minutes); it prints the server's URL. Put it in
   `.env` as `VLM_URL=<that URL>/v1`.
5. Run the check (below). The very first call also downloads the weights into the volume, so it is much slower
   than a normal cold start.

### Every day

All in Git Bash, in `phase-b`:

| What | Command |
|---|---|
| Deploy, or update after a change to `modal_app.py` | `uv run --env-file .env --with modal modal deploy services/reporter/modal_app.py` |
| The check (8 frames → a description; cold and warm times) | `uv run python scripts/check_vlm.py --video "G:/My Drive/omnisight/uploads_to_encode/Shoplifting027_x264.mp4"` |
| Is it deployed? Running? | `uv run --env-file .env --with modal modal app list` |
| Its log (vLLM's output) | `uv run --env-file .env --with modal modal app logs omnisight-vlm` |
| Which GPU it is on | its log prints the GPU's name at each start; or, while a container runs: `… modal container list`, then `… modal container exec <container id> -- nvidia-smi --query-gpu=name,memory.total --format=csv` |
| **Keep it warm for a demo** (bills the whole time) | `VLM_MIN_CONTAINERS=1 uv run --env-file .env --with modal modal deploy services/reporter/modal_app.py` |
| Back to scale-to-zero after the demo | deploy again without `VLM_MIN_CONTAINERS` |
| **Stop it for good** (until the next deploy) | `uv run --env-file .env --with modal modal app stop omnisight-vlm` |

Nothing needs stopping after work: 10 minutes after the last call it costs nothing. Before a demo, warm it 5
minutes early (the cold start loads 16 GB). If the app is stopped or Modal cannot be reached, a report ends
`failed` with "vision–language model not reachable"; nothing else in the system depends on it.

Until the endpoint works, `VLM_BACKEND=fake` in `.env` (then `docker compose up -d reporter`) writes reports with
fixed sentences that say no model wrote them, stored with `model = fake`: enough to build and show the pages,
never a real report. Back to `VLM_BACKEND=openai` once the check passes.
