#!/usr/bin/env python3
"""Split an image into ordered RGBA layers with Ming-Image-0.2-Design-Layer (inclusionAI, MIT licence, 6B DiT).

    python3 tools/ming_layers.py cover.png --backend space  --mode design --layers 6 --out work/me/ming
    python3 tools/ming_layers.py char.png  --backend space  --mode rig --out work/me/ming
    python3 tools/ming_layers.py scene.png --backend space  --mode bbox --boxes "cat:0.49,0.55,0.62,0.81" --out work/me/ming
    python3 tools/ming_layers.py cover.png --backend sglang --server http://gpu-box:30000 --layers 5 --out work/me/ming
    python3 tools/ming_layers.py cover.png --backend local  --ming-repo ~/Ming-Image --layers 5 --out work/me/ming

Model:  https://huggingface.co/inclusionAI/Ming-Image-0.2-Design-Layer  (MIT, released 2026-12-01)
Code:   https://github.com/inclusionAI/Ming-Image  (infer.py --task layer-decompose)
SGLang: https://docs.sglang.io/cookbook/diffusion/inclusionAI/Ming-Image

Three prompt modes (the model was trained on these formats):
  design  general graphic-design decomposition. No prompt: "Decompose this image into N layers." (or --prompt-file)
  rig     character-rigging decomposition: semantic, occlusion-ordered body parts, front to back
          (front hair, eyes, brows, mouth, head, topwear, arms, bottomwear, legs, back hair, background).
          --parts "Front Hair|Eyes|..." overrides the list; --subject adds a one-line look description.
  bbox    box-guided extraction: --boxes "id:x0,y0,x1,y1[:target text]" (repeatable or ';'-separated), normalized
          xyxy in 0..1 (values > 1 are read as the model's own 0..999 scale). A final background layer is added.

Backends (the model needs an 80 GB GPU, so it never runs inside a small sandbox):
  space   the public Hugging Face Space inclusionAI/Ming-Image-0.2-Design-Layer (ZeroGPU, 1-12 layers, res 512/1024,
          12 steps, CFG 2.0) through gradio_client, endpoint /decompose. HF_TOKEN in the environment is optional
          but anonymous ZeroGPU quota runs out fast: a token gives more.
  sglang  your own `sglang serve --model-path .../Ming-Image-0.2-Design-Layer`: POST /v1/images/edits (multipart:
          image, prompt, num_layers, response_format=b64_json). Every entry of data[] is one ordered layer; all saved.
  local   the official infer.py in a clone of inclusionAI/Ming-Image (--ming-repo or $MING_IMAGE_REPO).

Output (--out DIR): layer_01.png .. layer_NN.png exactly as the model returned them (RGBA, the input's aspect
ratio, layer 1 = front-most, last = back-most), plus ming.json: backend, mode, prompt, layer names, order, and each
layer's alpha bounding box in % of the image. Nothing is invented: if the backend fails, this exits non-zero
with its error and writes no layers.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

try:
    from PIL import Image
    import numpy as np
except ImportError:  # pragma: no cover
    sys.exit("ming_layers.py needs Pillow + numpy: pip install pillow numpy")

MODEL_ID = "inclusionAI/Ming-Image-0.2-Design-Layer"
SPACE_ID = "inclusionAI/Ming-Image-0.2-Design-Layer"
SPACE_RES = {512: "512 · fastest", 1024: "1024 · high quality"}
MAX_LAYERS = 12

# the official character-rigging categories (assets/layer_samples/rigging_prompt.txt), front to back
RIG_PARTS = [
    ("Front Hair", "the front bangs and top hair framing the upper face"),
    ("Eyes", "both eyes with irises, pupils, highlights, sclera and upper eyelids"),
    ("Eyebrows", "both eyebrows above the eyes"),
    ("Mouth", "the mouth"),
    ("Head (Source Base)", "the skin base forming the face, ears and neck"),
    ("Topwear", "the top garment"),
    ("Arms, Sleeves and Hands", "both arms with their sleeves and hands, and anything the hands hold"),
    ("Bottomwear", "the bottom garment"),
    ("Legs and Footwear (Both)", "both legs and feet with any footwear"),
    ("Back Hair", "the hair behind the head and shoulders"),
    ("Background", "everything that is not the character"),
]


class MingError(RuntimeError):
    pass


# ------------------------------------------------------------------------------------------------ prompts
def parse_boxes(specs: list[str]) -> list[dict]:
    out = []
    for spec in specs:
        for part in filter(None, (p.strip() for p in spec.split(";"))):
            bits = part.split(":")
            if len(bits) < 2:
                raise SystemExit(f"--boxes {part!r}: use id:x0,y0,x1,y1[:target text]")
            vals = [float(v) for v in bits[1].split(",")]
            if len(vals) != 4:
                raise SystemExit(f"--boxes {part!r}: need 4 numbers x0,y0,x1,y1")
            scale = 1.0 if max(vals) > 1.0 else 999.0
            x0, y0, x1, y1 = (int(round(min(999, max(0, v * scale)))) for v in vals)
            if x1 <= x0 or y1 <= y0:
                raise SystemExit(f"--boxes {part!r}: x1/y1 must be greater than x0/y0")
            out.append({"id": bits[0], "xyxy": [x0, y0, x1, y1], "target": ":".join(bits[2:]) or bits[0]})
    return out


def build_prompt(mode: str, layers: int, parts: str = "", subject: str = "", boxes: list[dict] | None = None,
                 prompt_file: str = "") -> tuple[str, list[str], int]:
    """Return (prompt, layer names front-to-back, layer count). An empty prompt = the model's default request."""
    if prompt_file:
        text = Path(prompt_file).read_text(encoding="utf-8").strip()
        names, n = [], layers
        for line in text.splitlines():
            s = line.strip()
            if s.lower().startswith("number of layers:"):
                n = int(s.split(":", 1)[1])
            elif s.lower().startswith("layer ") and ":" in s:
                names.append(s.split(":", 1)[1].strip().split(".")[0][:40])
        return text, names or [f"layer {i + 1}" for i in range(n)], n
    if mode == "design":
        return "", [f"layer {i + 1}" for i in range(layers)], layers
    if mode == "rig":
        chosen = RIG_PARTS
        if parts:
            want = [p.strip() for p in parts.split("|") if p.strip()]
            lookup = {k.lower(): (k, d) for k, d in RIG_PARTS}
            chosen = [lookup.get(w.lower(), (w, w.lower())) for w in want]
            if not any(k.lower() == "background" for k, _ in chosen):
                chosen.append(RIG_PARTS[-1])
        n = len(chosen)
        lines = [f"Decompose this image into {n} layers with the following specifications:", "", f"Number of layers: {n}"]
        for i, (k, d) in enumerate(chosen, 1):
            extra = f" {subject}." if subject and k.startswith("Topwear") else ""
            lines.append(f"Layer {i}: {k}. {d[0].upper() + d[1:]}.{extra}")
        return "\n".join(lines), [k for k, _ in chosen], n
    if mode == "bbox":
        if not boxes:
            raise SystemExit("--mode bbox needs --boxes id:x0,y0,x1,y1")
        n = len(boxes) + 1
        lines = [f"Decompose this image into {n} layers with the following specifications:", "", f"Number of layers: {n}"]
        for i, b in enumerate(boxes, 1):
            lines.append(f"Layer {i}: The foreground element at bbox [{', '.join(map(str, b['xyxy']))}] (normalized 0-999 "
                         f"coordinates on a 1000x1000 scale, xyxy); target: {b['target']}.")
        lines.append(f"Layer {n}: The remaining background.")
        return "\n".join(lines), [b["id"] for b in boxes] + ["background"], n
    raise SystemExit(f"unknown mode {mode}")


# ------------------------------------------------------------------------------------------------ backends
def run_space(image: Path, prompt: str, n: int, res: int, steps: int, cfg: float, seed: int, space: str,
              timeout: int) -> tuple[list[Image.Image], dict]:
    try:
        from gradio_client import Client
    except ImportError as e:
        raise MingError("the space backend needs gradio_client: pip install gradio_client") from e
    data = "data:image/png;base64," + base64.b64encode(_png_bytes(image)).decode("ascii")
    token = os.environ.get("HF_TOKEN") or None
    try:
        client = Client(space, token=token, verbose=False) if token else Client(space, verbose=False)
        job = client.submit(data, SPACE_RES[res], steps, cfg, seed, n, prompt, api_name="/decompose")
        r = job.result(timeout=timeout)
    except Exception as e:  # noqa: BLE001  (quota, queue, Space asleep, model error)
        msg = str(e).strip().split("\n")[0]
        if "ZeroGPU" in msg and "limit" in msg:
            msg += " (set HF_TOKEN to a Hugging Face token for more quota, or use --backend sglang/local/chroma)"
        raise MingError(f"Space {space}: {msg}") from e
    if not isinstance(r, dict) or not r.get("layers"):
        raise MingError(f"Space {space} returned no layers: {str(r)[:300]}")
    base = client.src.rstrip("/")
    import urllib.request
    imgs = []
    for url in r["layers"]:
        full = url if url.startswith("http") else base + url
        req = urllib.request.Request(full, headers={"Authorization": f"Bearer {token}"} if token else {})
        with urllib.request.urlopen(req, timeout=120) as resp:
            imgs.append(Image.open(io.BytesIO(resp.read())).convert("RGBA"))
    return imgs, {"seed": r.get("seed"), "info": r.get("info"), "space": space}


def run_sglang(image: Path, prompt: str, n: int, res: int, server: str, api_key: str, timeout: int,
               steps: int, cfg: float, seed: int) -> tuple[list[Image.Image], dict]:
    try:
        import requests
    except ImportError as e:
        raise MingError("the sglang backend needs requests: pip install requests") from e
    url = server.rstrip("/") + "/v1/images/edits"
    form = {"prompt": prompt or f"Decompose this image into {n} layers.", "num_layers": str(n),
            "response_format": "b64_json", "num_inference_steps": str(steps), "guidance_scale": str(cfg),
            "seed": str(seed)}
    if res == 512:
        form["size"] = "512x512"  # picks the 512 aspect buckets; the PNGs come back in the input's aspect
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        with open(image, "rb") as fh:
            r = requests.post(url, data=form, files={"image": (image.name, fh, "image/png")}, headers=headers,
                              timeout=timeout)
    except requests.RequestException as e:
        raise MingError(f"SGLang server {server}: {e}") from e
    if r.status_code != 200:
        raise MingError(f"SGLang server {server}: HTTP {r.status_code} {r.text[:300]}")
    data = r.json().get("data") or []
    imgs = [Image.open(io.BytesIO(base64.b64decode(d["b64_json"]))).convert("RGBA") for d in data if d.get("b64_json")]
    if not imgs:
        raise MingError(f"SGLang server {server} returned no b64_json layers")
    return imgs, {"server": server}


def run_local(image: Path, prompt: str, n: int, res: int, repo: str, model: str, steps: int, cfg: float, seed: int,
              out: Path, extra: list[str]) -> tuple[list[Image.Image], dict]:
    repo = repo or os.environ.get("MING_IMAGE_REPO", "")
    if not repo or not (Path(repo) / "infer.py").exists():
        raise MingError("--backend local needs --ming-repo (or $MING_IMAGE_REPO) pointing at a clone of "
                        "github.com/inclusionAI/Ming-Image with infer.py")
    tmp = out / "_infer"
    tmp.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "infer.py", "--model", model, "--task", "layer-decompose", "--input-image", str(image.resolve()),
           "--resolution", str(res), "--output-dir", str(tmp.resolve()), "--seed", str(seed)]
    if prompt:
        pf = tmp / "prompt.txt"
        pf.write_text(prompt, encoding="utf-8")
        cmd += ["--prompt", str(pf.resolve())]
    else:
        cmd += ["--num-layers", str(n)]
    cmd += extra
    print("  $", " ".join(cmd), f"(in {repo})")
    p = subprocess.run(cmd, cwd=repo)
    if p.returncode:
        raise MingError(f"infer.py exited {p.returncode}")
    files = sorted(tmp.glob("layer_*.png"))
    if not files:
        raise MingError(f"infer.py wrote no layer_*.png in {tmp}")
    return [Image.open(f).convert("RGBA") for f in files], {"repo": repo, "model": model}


def _png_bytes(path: Path) -> bytes:
    buf = io.BytesIO()
    Image.open(path).convert("RGBA" if Image.open(path).mode in ("RGBA", "LA", "P") else "RGB").save(buf, "PNG")
    return buf.getvalue()


# ------------------------------------------------------------------------------------------------ main
def alpha_box(im: Image.Image) -> list[float] | None:
    """Alpha bounding box as [x, y, w, h] in % of the layer canvas (None when the layer is empty)."""
    a = np.asarray(im.getchannel("A"))
    ys, xs = np.nonzero(a > 12)
    if not len(xs):
        return None
    h, w = a.shape
    return [round(xs.min() * 100 / w, 2), round(ys.min() * 100 / h, 2),
            round((xs.max() + 1 - xs.min()) * 100 / w, 2), round((ys.max() + 1 - ys.min()) * 100 / h, 2)]


def decompose(image: Path, out: Path, backend: str, mode: str = "design", layers: int = 5, res: int = 512,
              parts: str = "", subject: str = "", boxes: list[str] | None = None, prompt_file: str = "",
              steps: int = 12, cfg: float = 2.0, seed: int = 42, space: str = SPACE_ID, server: str = "http://localhost:30000",
              api_key: str = "", ming_repo: str = "", model: str = MODEL_ID, timeout: int = 900,
              extra: list[str] | None = None) -> dict:
    if not 1 <= layers <= MAX_LAYERS and not prompt_file:
        raise SystemExit(f"--layers must be 1..{MAX_LAYERS}")
    prompt, names, n = build_prompt(mode, layers, parts, subject, parse_boxes(boxes or []), prompt_file)
    if n > MAX_LAYERS and backend == "space":
        raise SystemExit(f"the Space allows at most {MAX_LAYERS} layers; this request has {n}")
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    if backend == "space":
        imgs, meta = run_space(image, prompt, n, res, steps, cfg, seed, space, timeout)
    elif backend == "sglang":
        imgs, meta = run_sglang(image, prompt, n, res, server, api_key or os.environ.get("SGLANG_API_KEY", ""),
                                timeout, steps, cfg, seed)
    elif backend == "local":
        imgs, meta = run_local(image, prompt, n, res, ming_repo, model, steps, cfg, seed, out, extra or [])
    else:
        raise SystemExit(f"unknown backend {backend}")
    if len(names) < len(imgs):
        names += [f"layer {i + 1}" for i in range(len(names), len(imgs))]
    entries = []
    for i, im in enumerate(imgs, 1):
        f = out / f"layer_{i:02d}.png"
        im.save(f)
        entries.append({"file": f.name, "name": names[i - 1], "order": i, "size": list(im.size), "bbox_pct": alpha_box(im)})
    manifest = {"model": MODEL_ID, "license": "MIT", "backend": backend, "mode": mode, "prompt": prompt or
                f"Decompose this image into {n} layers.", "requested_layers": n, "returned_layers": len(imgs),
                "source": str(image.resolve()), "source_size": list(Image.open(image).size), "resolution": res,
                "steps": steps, "cfg": cfg, "seed": seed, "seconds": round(time.time() - t0, 1),
                "order": "layer_01 is front-most, the last layer is back-most", "layers": entries, **meta}
    (out / "ming.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


def add_args(p: argparse.ArgumentParser, with_backend: bool = True) -> None:
    if with_backend:
        p.add_argument("--backend", choices=["space", "sglang", "local"], default="space")
    p.add_argument("--mode", choices=["design", "rig", "bbox"], default="design")
    p.add_argument("--layers", type=int, default=5, help="layer count for design mode (1-12, default 5)")
    p.add_argument("--resolution", type=int, choices=[512, 1024], default=512)
    p.add_argument("--parts", default="", help="rig mode: 'Front Hair|Eyes|...' front to back (default: official 11)")
    p.add_argument("--subject", default="", help="rig mode: a one-line look description added to the prompt")
    p.add_argument("--boxes", action="append", default=[], help="bbox mode: id:x0,y0,x1,y1[:target] normalized 0-1")
    p.add_argument("--prompt-file", default="", help="a full Ming layer specification (overrides mode/layers)")
    p.add_argument("--steps", type=int, default=12)
    p.add_argument("--cfg", type=float, default=2.0)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--space", default=SPACE_ID, help=f"Hugging Face Space id (default {SPACE_ID})")
    p.add_argument("--server", default="http://localhost:30000", help="SGLang server base URL")
    p.add_argument("--api-key", default="", help="SGLang bearer key (or $SGLANG_API_KEY)")
    p.add_argument("--ming-repo", default="", help="clone of inclusionAI/Ming-Image for --backend local")
    p.add_argument("--model", default=MODEL_ID, help="model path or HF id for --backend local")
    p.add_argument("--timeout", type=int, default=900, help="seconds to wait for the backend")


def main() -> int:
    ap = argparse.ArgumentParser(description="Ming-Image-0.2-Design-Layer layer splitter (Space / SGLang / local).",
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n\n", 1)[1])
    ap.add_argument("image")
    ap.add_argument("--out", required=True)
    add_args(ap)
    ap.add_argument("--print-prompt", action="store_true", help="print the Ming prompt and exit (no backend call)")
    a = ap.parse_args()
    if a.print_prompt:
        prompt, names, n = build_prompt(a.mode, a.layers, a.parts, a.subject, parse_boxes(a.boxes), a.prompt_file)
        print(prompt or f"Decompose this image into {n} layers.")
        return 0
    try:
        m = decompose(Path(a.image), Path(a.out), a.backend, a.mode, a.layers, a.resolution, a.parts, a.subject, a.boxes,
                      a.prompt_file, a.steps, a.cfg, a.seed, a.space, a.server, a.api_key, a.ming_repo, a.model, a.timeout)
    except MingError as e:
        print(f"ming: {e}", file=sys.stderr)
        return 3
    print(f"wrote {m['returned_layers']} layers to {a.out}/ ({m['seconds']} s, {a.backend})")
    for L in m["layers"]:
        print(f"  {L['file']}  {L['name']:28} bbox% {L['bbox_pct']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
