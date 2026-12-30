"""Reusable WebGL & green-screen layer QA harness for HT25D avatar packages.

Generates:
1. qa_<tag>_layers_green.png  - 2x zoomed green-screen breakdown of key layers
2. qa_<tag>_webgl_poses.png   - 4x zoomed live-background WebGL closeup of idle/greet/cheer/shy
3. qa_<tag>_face_mouth.png    - optional (--face-qa) 4x zoomed face check for surprise + mouth_o

Usage:
  python .agents/skills/ht25d-avatar-pipeline/scripts/qa_render_ht25d.py \
      --build-dir output/hutao-swimsuit-25d/ht25d_build \
      --out-dir output/hutao-swimsuit-25d \
      --tag v8
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import cv2
import numpy as np
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_BG = REPO_ROOT / "frontend/frontend/src/assets/background-liyue.webp"
DEFAULT_ENGINE_TS = REPO_ROOT / "frontend/frontend/src/services/avatar25dEngine.ts"
DEFAULT_ESBUILD = REPO_ROOT / "frontend/frontend/node_modules/.bin/esbuild.cmd"
DEFAULT_CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")


def _imread(path: Path, flags: int = cv2.IMREAD_UNCHANGED) -> np.ndarray:
    return cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), flags)


def _imwrite(path: Path, img: np.ndarray) -> None:
    ok, buf = cv2.imencode(path.suffix or ".png", img)
    if not ok:
        raise RuntimeError(f"Failed to encode {path}")
    path.write_bytes(buf.tobytes())


def render_green_layer_sheet(build_dir: Path, out_path: Path) -> None:
    meta = json.loads((build_dir / "avatar25d.json").read_text(encoding="utf-8"))
    cw = int(meta["canvas"]["width"])
    ch = int(meta["canvas"]["height"])
    parts = {p["id"]: p for p in meta["parts"]}
    names = [n for n in ("character", "arm_l", "arm_r", "hair_back_l", "hair_back_r") if n in parts]
    tiles = []
    y0, y1 = int(ch * 0.225), int(ch * 0.395)
    x0, x1 = int(cw * 0.32), int(cw * 0.68)
    for name in names:
        p = parts[name]
        im = _imread(build_dir / p["file"], cv2.IMREAD_UNCHANGED)
        canvas = np.zeros((ch, cw, 4), dtype=np.uint8)
        b = p["box"]
        canvas[b["y"]:b["y"] + b["h"], b["x"]:b["x"] + b["w"]] = im
        crop = canvas[y0:y1, x0:x1]
        alpha = crop[:, :, 3:4].astype(np.float32) / 255.0
        bg = np.full((crop.shape[0], crop.shape[1], 3), (60, 180, 60), dtype=np.float32)
        comp = (crop[:, :, :3].astype(np.float32) * alpha + bg * (1.0 - alpha)).astype(np.uint8)
        tiles.append(cv2.resize(comp, (comp.shape[1] * 2, comp.shape[0] * 2), interpolation=cv2.INTER_NEAREST))
    out = np.hstack(tiles)
    _imwrite(out_path, out)
    print(f"Saved green-screen layer QA: {out_path} ({out.shape})")


def bundle_engine(work_dir: Path) -> Path:
    bundle_path = work_dir / "avatar25dEngine.mjs"
    esbuild_bin = str(DEFAULT_ESBUILD if DEFAULT_ESBUILD.exists() else "esbuild")
    subprocess.run(
        [esbuild_bin, str(DEFAULT_ENGINE_TS), "--bundle", "--format=esm", f"--outfile={bundle_path}"],
        check=True,
        capture_output=True,
        text=True,
    )
    return bundle_path


def render_webgl_qa(
    build_dir: Path,
    out_dir: Path,
    tag: str,
    bg_path: Path,
    face_qa: bool,
    chrome_path: Path,
) -> None:
    with tempfile.TemporaryDirectory(prefix="ht25d_qa_") as tmp:
        work_dir = Path(tmp)
        bundle_engine(work_dir)
        bg_css = "url('/bg.webp') center/cover no-repeat" if bg_path.is_file() else "#262626"
        html = f"""<!doctype html><html><body style="margin:0;overflow:hidden;background:#222;">
<div id="stage" style="width:600px;height:760px;position:relative;background:{bg_css};">
  <canvas id="c" style="width:600px;height:760px;display:block;"></canvas>
</div>
<script type="module">
import {{ Avatar25dEngine }} from '/work/avatar25dEngine.mjs';
const canvas = document.getElementById('c');
const ac = new AbortController();
const eng = await Avatar25dEngine.create(canvas, '/model/avatar25d.json', ac.signal);
eng.resize(600, 760, {{ keepFeetVisible: true }});
let elapsed = 0;
function advance(sec, mouthOpen = 0) {{
  const steps = Math.max(1, Math.round(sec / 0.016));
  for (let i = 0; i < steps; i++) {{
    elapsed += 0.016;
    eng.step({{
      dt: 0.016,
      elapsed,
      mouthOpen,
      blinkAmount: 0,
      status: mouthOpen > 0 ? 'speaking' : 'idle',
      pointerX: 0,
      pointerY: 0,
    }});
  }}
}}
advance(0.4);
window.__eng = eng;
window.__advance = advance;
window.__ready = true;
</script></body></html>"""
        (work_dir / "qa.html").write_text(html, encoding="utf-8")

        class Handler(SimpleHTTPRequestHandler):
            extensions_map = {
                **SimpleHTTPRequestHandler.extensions_map,
                ".mjs": "application/javascript",
                ".webp": "image/webp",
            }

            def translate_path(self, path: str) -> str:
                if path == "/qa.html":
                    return str(work_dir / "qa.html")
                if path == "/bg.webp" and bg_path.is_file():
                    return str(bg_path.resolve())
                if path.startswith("/work/"):
                    return str(work_dir / path[len("/work/"):])
                if path.startswith("/model/"):
                    return str(build_dir.resolve() / path[len("/model/"):])
                return super().translate_path(path)

            def log_message(self, *args) -> None:
                pass

        srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = srv.server_address[1]
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()

        try:
            with sync_playwright() as p:
                launch_kwargs: dict = {
                    "args": ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"],
                }
                if chrome_path.is_file():
                    launch_kwargs["executable_path"] = str(chrome_path)
                browser = p.chromium.launch(**launch_kwargs)
                page = browser.new_page(viewport={"width": 600, "height": 760}, device_scale_factor=2)
                page.goto(f"http://127.0.0.1:{port}/qa.html")
                page.wait_for_function("window.__ready === true", timeout=20000)

                shots = []
                shots.append(page.screenshot())  # idle
                for motion in ("greet", "cheer", "shy"):
                    page.evaluate(f"window.__eng.playMotion('{motion}'); window.__advance(0.65);")
                    shots.append(page.screenshot())

                face_shots = []
                if face_qa:
                    page.evaluate("window.__eng.stopMotion(); window.__advance(0.3, 0.85);")
                    face_shots.append(page.screenshot())
                    page.evaluate("window.__eng.playMotion('surprise'); window.__advance(0.55, 0.85);")
                    face_shots.append(page.screenshot())

                # Full-body & feet dark-backdrop white-fringe audit (catches any 1px white halo!)
                page.evaluate("""() => {
                    window.__eng.stopMotion();
                    window.__advance(0.2, 0);
                    document.getElementById('stage').style.background = '#1b1d24';
                }""")
                dark_full_raw = page.screenshot()

                browser.close()
        finally:
            srv.shutdown()

    closeups = []
    for raw in shots:
        arr = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
        crop = arr[265:535, 360:840]
        closeups.append(cv2.resize(crop, (crop.shape[1] * 2, crop.shape[0] * 2), interpolation=cv2.INTER_CUBIC))
    grid = np.vstack([np.hstack(closeups[:2]), np.hstack(closeups[2:])])
    poses_out = out_dir / f"qa_{tag}_webgl_poses.png"
    _imwrite(poses_out, grid)
    print(f"Saved WebGL 4-pose closeup QA: {poses_out} ({grid.shape})")

    # Build full-body + zoomed feet & silhouette dark-backdrop white-fringe audit sheet
    dark_full = cv2.imdecode(np.frombuffer(dark_full_raw, np.uint8), cv2.IMREAD_COLOR)
    h_df, w_df = dark_full.shape[:2]
    full_panel = cv2.resize(dark_full[:, 220:980], (500, 1000), interpolation=cv2.INTER_AREA)
    feet_crop = dark_full[int(h_df * 0.68):int(h_df * 0.88), 320:880]
    feet_panel = cv2.resize(feet_crop, (620, 500), interpolation=cv2.INTER_CUBIC)
    top_crop = dark_full[int(h_df * 0.04):int(h_df * 0.30), 320:880]
    top_panel = cv2.resize(top_crop, (620, 500), interpolation=cv2.INTER_CUBIC)
    edge_sheet = np.hstack([full_panel, np.vstack([top_panel, feet_panel])])
    edge_out = out_dir / f"qa_{tag}_fullbody_edges.png"
    _imwrite(edge_out, edge_sheet)
    print(f"Saved dark-backdrop fullbody & feet edge QA: {edge_out} ({edge_sheet.shape})")

    if face_qa and face_shots:
        f_tiles = []
        for raw in face_shots:
            arr = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
            crop = arr[110:360, 400:800]
            f_tiles.append(cv2.resize(crop, (crop.shape[1] * 2, crop.shape[0] * 2), interpolation=cv2.INTER_CUBIC))
        face_out = out_dir / f"qa_{tag}_face_mouth.png"
        _imwrite(face_out, np.hstack(f_tiles))
        print(f"Saved WebGL face/mouth QA: {face_out}")


def audit_motions(build_dir: Path, max_arm_deg: float = 35.0, max_arm_vel: float = 65.0) -> None:
    """Audit all motions in avatar25d.json for arm stability, smooth velocity, and zero return."""
    meta = json.loads((build_dir / "avatar25d.json").read_text(encoding="utf-8"))
    motions = meta.get("motions") or []
    warnings: list[str] = []
    print(f"Motion Audit ({len(motions)} motions, max_arm={max_arm_deg}deg, max_vel={max_arm_vel}deg/s):")
    for m in motions:
        mid = m.get("id", "?")
        kfs = m.get("keyframes") or []
        if not kfs:
            warnings.append(f"  [WARN] {mid}: empty keyframes")
            continue
        peak_arm = max(max(abs(float(k.get("armL", 0))), abs(float(k.get("armR", 0)))) for k in kfs)
        max_vel = 0.0
        for a, b in zip(kfs, kfs[1:]):
            dt = max(0.05, float(b.get("t", 0)) - float(a.get("t", 0)))
            vl = abs(float(b.get("armL", 0)) - float(a.get("armL", 0))) / dt
            vr = abs(float(b.get("armR", 0)) - float(a.get("armR", 0))) / dt
            max_vel = max(max_vel, vl, vr)
        end_arm = max(abs(float(kfs[-1].get("armL", 0))), abs(float(kfs[-1].get("armR", 0))))
        print(f"  - {mid:10s}: peak_arm={peak_arm:4.1f}deg, max_vel={max_vel:5.1f}deg/s, end_arm={end_arm:.1f}deg")
        if peak_arm > max_arm_deg:
            warnings.append(f"  [WARN] {mid}: peak_arm {peak_arm:.1f}deg exceeds {max_arm_deg}deg")
        if max_vel > max_arm_vel:
            warnings.append(f"  [WARN] {mid}: arm angular velocity {max_vel:.1f}deg/s exceeds {max_arm_vel}deg/s (jerky!)")
        if end_arm > 0.1:
            warnings.append(f"  [WARN] {mid}: does not return arm to 0deg at end ({end_arm:.1f}deg)")
    if warnings:
        print("Motion Audit Warnings:")
        for w in warnings:
            print(w)
    else:
        print("Motion Audit PASSED: all motions smooth, grounded, and return to 0deg.")


def main() -> None:
    parser = argparse.ArgumentParser(description="HT25D green-screen, motion audit & live WebGL QA renderer")
    parser.add_argument("--build-dir", required=True, help="Unpacked HT25D directory containing avatar25d.json")
    parser.add_argument("--out-dir", required=True, help="Directory to write QA PNG sheets")
    parser.add_argument("--tag", default="v1", help="Version tag for output filenames")
    parser.add_argument("--bg", default=str(DEFAULT_BG), help="Stage background image path")
    parser.add_argument("--face-qa", action="store_true", help="Also capture speaking mouth_o & surprise face closeup")
    parser.add_argument("--chrome", default=str(DEFAULT_CHROME), help="Path to local Chrome binary")
    parser.add_argument("--max-arm-deg", type=float, default=35.0, help="Max allowed arm swing angle (use 16 for photorealistic)")
    parser.add_argument("--max-arm-vel", type=float, default=65.0, help="Max allowed arm angular velocity in deg/s")
    args = parser.parse_args()

    build_dir = Path(args.build_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    audit_motions(build_dir, max_arm_deg=args.max_arm_deg, max_arm_vel=args.max_arm_vel)
    render_green_layer_sheet(build_dir, out_dir / f"qa_{args.tag}_layers_green.png")
    render_webgl_qa(build_dir, out_dir, args.tag, Path(args.bg), args.face_qa, Path(args.chrome))


if __name__ == "__main__":
    main()
