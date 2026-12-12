"""Wan 2.2 TI2V-5B (Wan-AI, Apache-2.0) image-to-video on vast.ai — POC 2026-12-07.
Still image + motion prompt -> ~5s silent clip (no lip-sync). Rents one GPU for the whole batch, destroys it after.

Usage:
    python tools/wan_vast.py <shots.json> [--out DIR] [--budget 1.5] [--steps 50] [--offers]

shots.json:
    {"shots": [{"name": "duo-laugh", "image": "shared/characters/bank/reference/duo-anchor.png",
                "prompt": "the afro man laughs and points, the round-faced man smirks ...",
                "frames": 121}]}          # frames = 4n+1, 24 fps -> 121 = 5s
Paths are relative to the repo root. Clips are written to <out>/<name>.mp4 (default output/poc/wan/);
shots whose mp4 already exists are skipped. Stops before a shot if the run would pass --budget.

Flow: rent >=24GB Ampere+ GPU (RTX 3090/4090/A5000, ~$0.2-0.5/h) on pytorch 2.4.1 -> install Wan2.2 + deps
-> download TI2V-5B weights (~33GB) -> per shot: upload image, generate, download -> destroy (always).
"""
import argparse
import json
import os
import shlex
import sys
import time
from pathlib import Path

from media import ROOT
from timing import report, step
from vast import STAGE_FN, find_offers, print_offers, scp, session, ssh

IMAGE = "pytorch/pytorch:2.4.1-cuda12.1-cudnn9-runtime"  # runtime (~3GB): devel pull took >30 min (2026-12-08)
QUERY = ("num_gpus=1 geolocation!=CN compute_cap>=800 compute_cap<1000 cpu_arch=amd64 reliability>0.98 "
         "inet_down>2000 cuda_vers>=12.1 gpu_ram>=23 gpu_name in [RTX_4090] disk_space>=90 "
         "rentable=true verified=true")
MAX_DPH = 0.7  # 3090 took >40 min for one 121-frame shot (2026-12-08) -> 4090 only
DISK_GB = 90
SETUP_TIMEOUT_SEC = 3600
SHOT_TIMEOUT_SEC = 60 * 60
DIR = "/workspace/Wan2.2"
CKPT = "weights/Wan2.2-TI2V-5B"
SIZE = "704*1280"  # portrait 9:16-ish; TI2V-5B supports 704*1280 / 1280*704

SETUP_SCRIPT = f"""set -eo pipefail
{STAGE_FN}
export DEBIAN_FRONTEND=noninteractive PIP_ROOT_USER_ACTION=ignore PIP_NO_CACHE_DIR=1 HF_HUB_DISABLE_TELEMETRY=1 HF_HUB_DISABLE_XET=1
stage apt
apt-get update -qq && apt-get install -y -qq git ffmpeg libgl1 libglib2.0-0 > /dev/null
mkdir -p /workspace && cd /workspace
stage clone
[ -d Wan2.2 ] || git clone -q https://github.com/Wan-Video/Wan2.2.git
cd Wan2.2 && git log -1 --format='commit %H %cd'
stage pip
PYV=$(python -c 'import sys; print(f"cp{{sys.version_info[0]}}{{sys.version_info[1]}}")')
pip install -q --no-deps "https://github.com/Dao-AILab/flash-attention/releases/download/v2.7.4.post1/flash_attn-2.7.4.post1+cu12torch2.4cxx11abiFALSE-$PYV-$PYV-linux_x86_64.whl"
grep -viE '^(flash_attn|torch|torchvision|torchaudio)' requirements.txt > /tmp/req.txt
# same lesson as InfiniteTalk (2026-11-22): latest diffusers/transformers need torch>=2.6 -> pin
cat > /tmp/constraints.txt <<'PINS'
torch==2.4.1
torchvision==0.19.1
torchaudio==2.4.1
diffusers==0.33.1
transformers==4.51.3
tokenizers==0.21.0
accelerate==1.1.1
numpy<2
huggingface_hub<1.0
PINS
pip install -q -r /tmp/req.txt -c /tmp/constraints.txt einops decord librosa soundfile peft "huggingface_hub>=0.30"
[ -f requirements_s2v.txt ] && grep -viE "^(flash_attn|torch)" requirements_s2v.txt > /tmp/req2.txt && pip install -q -r /tmp/req2.txt -c /tmp/constraints.txt || true
python -c "import torch, flash_attn, diffusers, transformers; print('imports ok', torch.__version__, torch.cuda.is_available())"
python -c "import wan; print('wan import ok')"
stage weights
cat > /tmp/weights.py <<'PY'
from huggingface_hub import snapshot_download
snapshot_download("Wan-AI/Wan2.2-TI2V-5B", local_dir="{CKPT}", ignore_patterns=["assets/*", "examples/*"])
PY
for i in 1 2 3 4; do
  if timeout 900 python /tmp/weights.py; then break; fi
  echo "weights attempt $i failed or timed out — retrying (resumes)"
  [ "$i" = 4 ] && exit 1
done
du -sh {CKPT}
echo ready
"""


def generate(c: dict, shot: dict, out: Path, steps: int) -> None:
    img = ROOT / shot["image"]
    job = f"/tmp/wan/{shot['name']}"
    with step(f"upload {img.name}"):
        ssh(c, f"mkdir -p {job}")
        scp(c, str(img), f"{c['dest']}:{job}/in{img.suffix.lower()}")
    cmd = (f"cd {DIR} && python generate.py --task ti2v-5B --size {SIZE} --ckpt_dir {CKPT}"
           f" --offload_model True --convert_model_dtype --t5_cpu"
           f" --frame_num {int(shot.get('frames', 121))} --sample_steps {steps}"
           f" --image {job}/in{img.suffix.lower()} --save_file {job}/out.mp4"
           f" --prompt {shlex.quote(shot['prompt'])}")
    with step(f"Wan2.2 generate {shot['name']}"):
        try:  # full log kept on the instance so a timeout still shows the step rate
            log = ssh(c, f"bash -c {shlex.quote(cmd + f' > {job}/log.txt 2>&1; s=$?; tail -n 30 {job}/log.txt; exit $s')}",
                      timeout=SHOT_TIMEOUT_SEC)
        except Exception:
            print(ssh(c, f"tail -c 3000 {job}/log.txt | tr '\\r' '\\n' | tail -n 15; nvidia-smi --query-gpu=memory.used,utilization.gpu --format=csv"))
            raise
        if not ssh(c, f"test -s {job}/out.mp4 && echo ok").strip():
            raise RuntimeError(f"Wan produced no mp4 for {shot['name']}. Last log lines:\n{log}")
    with step("download"):
        scp(c, f"{c['dest']}:{job}/out.mp4", str(out))


def main() -> None:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    ap = argparse.ArgumentParser()
    ap.add_argument("shots", nargs="?")
    ap.add_argument("--out", default="output/poc/wan")
    ap.add_argument("--budget", type=float, default=1.5)
    ap.add_argument("--steps", type=int, default=50)
    ap.add_argument("--offers", action="store_true")
    a = ap.parse_args()
    if a.offers:
        print_offers(find_offers(QUERY, MAX_DPH))
        return
    if not a.shots:
        sys.exit(__doc__)
    shots = json.loads((ROOT / a.shots).read_text(encoding="utf-8"))["shots"]
    out_dir = ROOT / a.out
    out_dir.mkdir(parents=True, exist_ok=True)
    todo = [s for s in shots if not (out_dir / f"{s['name']}.mp4").exists()]
    for s in todo:
        if not (ROOT / s["image"]).exists():
            sys.exit(f"missing image: {s['image']}")
    if not todo:
        print("all shots already rendered")
        return
    print(f"{len(todo)} shot(s) -> {out_dir}  budget ${a.budget:.2f}")
    t_last = None
    with session(label="vdio-wan", image=IMAGE, disk_gb=DISK_GB, query=QUERY, max_dph=MAX_DPH,
                 setup_name="install Wan2.2 + weights", setup_script=SETUP_SCRIPT,
                 setup_timeout=SETUP_TIMEOUT_SEC, budget_usd=a.budget) as (c, cost):
        for s in todo:
            est = cost() + (t_last or 15 * 60) / 3600 * c["dph"]
            if est > a.budget:
                print(f"stop: next shot would bring cost to ~${est:.2f} > budget ${a.budget:.2f}")
                break
            t0 = time.time()
            generate(c, s, out_dir / f"{s['name']}.mp4", a.steps)
            t_last = time.time() - t0
            print(f"  {s['name']} done in {t_last / 60:.1f} min, cost so far ${cost():.2f}")
    report()


if __name__ == "__main__":
    main()
