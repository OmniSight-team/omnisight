"""The vision-language model for incident reports, served on Modal (OMNI-1301, D-74).

Qwen2.5-VL-7B-Instruct at a pinned revision, behind vLLM's OpenAI-compatible server, on one GPU in
our own Modal account: an L4, else an A10G, else an L40S, whichever Modal has free (all 24 GB or more). Not part of the Docker stack: it is deployed from the laptop and the
reporter reaches it over HTTPS with `VLM_URL` and `VLM_API_KEY` (docs/operations-guide.md, section 10).

    uv run --with modal modal deploy services/reporter/modal_app.py      # deploy or update
    uv run --with modal modal app logs omnisight-vlm                     # its log
    uv run --with modal modal app stop omnisight-vlm                     # stop it for good

- **Scales to zero:** a container stops 10 minutes after its last request and costs nothing until
  the next one; the first call after that waits for the model to load (the cold start).
- **At most one container:** the cost can never multiply.
- **Protected:** `unauthenticated=False` (Modal's default) makes Modal refuse any request without a
  proxy auth token of our workspace, before a container starts. The token is sent as
  `Authorization: Bearer <token id>.<token secret>`, which is what an OpenAI client sends as its key.
- **Weights:** downloaded once into the `omnisight-hf-cache` volume at the pinned revision, then
  read from there at every start.
- **Warm for a demo:** `VLM_MIN_CONTAINERS=1` at deploy time keeps one container running (and
  billing) until it is deployed again without it.
"""

import os
import subprocess

import modal

MODEL = "Qwen/Qwen2.5-VL-7B-Instruct"
MODEL_REVISION = "cc594898137f460bfe9f0759e9844b3ce807cfb5"  # D-74, the repo's head on 14 Dec 2026
GPU = ["L4", "A10G", "L40S"]  # fallback order: Modal takes the first one that is free (all fit Qwen2.5-VL-7B)
PORT = 8000
MINUTES = 60
# D-74: up to 12 evidence frames per report, long side 448 px; room for a few more.
MAX_IMAGES = 16
MAX_PIXELS = 448 * 448
MAX_MODEL_LEN = 16384

image = (
    modal.Image.from_registry("nvidia/cuda:12.9.0-devel-ubuntu22.04", add_python="3.12")
    .entrypoint([])
    .uv_pip_install("vllm==0.21.0", "transformers==5.8.1")
    .env({"HF_XET_HIGH_PERFORMANCE": "1"})
)
hf_cache = modal.Volume.from_name("omnisight-hf-cache", create_if_missing=True)
vllm_cache = modal.Volume.from_name("omnisight-vllm-cache", create_if_missing=True)

app = modal.App("omnisight-vlm")


@app.server(
    image=image,
    gpu=GPU,
    cpu=4,
    memory=32 * 1024,
    volumes={"/root/.cache/huggingface": hf_cache, "/root/.cache/vllm": vllm_cache},
    port=PORT,
    startup_timeout=20 * MINUTES,  # the first start downloads about 16 GB of weights
    scaledown_window=10 * MINUTES,
    min_containers=int(os.environ.get("VLM_MIN_CONTAINERS", "0")),
    max_containers=1,
    unauthenticated=False,
)
class Server:
    @modal.enter()
    def start(self) -> None:
        command = [
            "vllm", "serve", MODEL,
            "--revision", MODEL_REVISION,
            "--served-model-name", MODEL,
            "--host", "0.0.0.0",
            "--port", str(PORT),
            "--dtype", "bfloat16",
            "--max-model-len", str(MAX_MODEL_LEN),
            "--limit-mm-per-prompt", f'{{"image": {MAX_IMAGES}, "video": 0}}',
            "--mm-processor-kwargs", f'{{"max_pixels": {MAX_PIXELS}}}',
        ]  # fmt: skip
        # Which GPU of the fallback list this container got, in `modal app logs omnisight-vlm` (D-74).
        subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"], check=False)
        self.process = subprocess.Popen(command)

    @modal.exit()
    def stop(self) -> None:
        self.process.terminate()
