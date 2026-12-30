---
name: ht25d-avatar-pipeline
description: >-
  End-to-end multi-agent production workflow (Antigravity, Codex, Claude Code, Gemini CLI) for
  designing, generating, rigging, packaging, WebGL-QA verifying, and deploying HT25D (Live2D-like
  2.5D interactive) digital human avatars and wardrobe outfits. Supports Antigravity image-generator
  (Nano Banana), Codex / OpenAI Images (images.edit / images.generate), Gemini Banana Web, or
  user-supplied local images. Use when creating a new 2.5D avatar or outfit, converting illustrations
  or photos into an HT25D zip package, fixing visual/rigging/motion artifacts, or deploying updates.
---

# HT25D 2.5D Digital Human & Outfit Pipeline

Build studio-grade HT25D (`avatar25d.json` inside `.zip`/`.7z`) avatars and wardrobe outfits that render cleanly in `Avatar25dEngine`, pass automated visual + motion WebGL inspection, and deploy cleanly to production. Designed to run seamlessly across **Antigravity**, **Codex**, and other AI coding agents.

## When to Read References

- Before generating or editing character artwork (Antigravity, Codex `images`, or Gemini Banana), read [Art Generation Prompts & Multi-Agent Image Routing](./references/art-prompts.md).
- Before modifying layer segmentation, rigging, weights, motions, or `avatar25dEngine.ts`, read [HT25D Spec & Verified Pitfalls](./references/ht25d-spec-and-pitfalls.md).
- For the next-generation `.ht25d` v2 format & HT25D Studio platform roadmap, see [HT25D Studio Platform Plan](../../../docs/HT25D_STUDIO_PLATFORM_PLAN.md).

## End-to-End Workflow

### Phase 1 — Multi-Agent Artwork Generation & Mandatory Human Review Gate

1. **Inspect references first**: Check existing character portraits in `frontend/frontend/src/assets/` or user-uploaded photos so face geometry, skin texture, blemishes/details, eyes, and hairstyle stay 100% faithful (never over-beautify or airbrush real faces). If more than 2 reference photos exist, composite them into a single side-by-side collage (`ref_collage.jpg`) so image APIs with image-count limits (`maxItems: 3`) still see all angles.
2. **Route image generation by active agent/provider** (see [art-prompts.md](./references/art-prompts.md) for exact parameters & templates):
   - **Antigravity**: Call `image-generator` (Nano Banana) with up to 3 reference images.
   - **Codex / OpenAI Images**: Call `images.edit` (when reference photos exist) or `images.generate` with `model="gpt-image-1"`, `size="1024x1536"` (3:4 portrait, cleanly downsampled to `864×1152`) for standing art and `size="1024x1024"` for the 3×3 expression sheet, `quality="high"`, `background="opaque"` (`#FFFFFF` flat backdrop; or `background="transparent"` if verified clean on dark `#1b1d24`).
   - **Gemini Banana Web / User-Supplied**: If an image API hits quota/capacity limits (HTTP 429 / 503), **do NOT loop retries** — immediately output the ready-to-paste standing + 3×3 prompts and pause for the user to supply the generated images.
3. **Generate the front standing image first (`3:4`, canonical `864×1152`)**:
   - Pure `#FFFFFF` studio backdrop, strictly symmetrical front A-pose, full body head-to-toe with visible shoes, arms angled ~20–25° away from torso with clear white gap all the way down, zero cast shadows.
4. **MANDATORY HUMAN REVIEW STOP #1**: Present the standing image directly to the user and **wait for explicit approval** before generating the expression sheet or starting Phase 2 rigging/packaging. If the user requests changes to likeness, realism/style, skin texture, build, or outfit, regenerate and ask for review again.
5. **Generate the 3×3 expression & lip-sync sheet (`1:1`, `1024×1024` or `2000×2000`)** using the approved standing image as the **sole visual reference** (locking identical face contour, glasses/hair, skin texture, and lighting).
6. **Align & Human Review Stop #2**: Verify OpenCV `matchTemplate` alignment of cell `(0,0)` onto the standing face achieves correlation **≥ 0.94** and confirm the expression sheet with the user before entering Phase 2.

### Phase 2 — Segment Layers, Rig & Build HT25D Package

Use [tools/build_hutao_25d.py](../../../tools/build_hutao_25d.py) as the canonical reference builder (clone/parameterize for new characters or outfits). Enforce these non-negotiable rules:

1. **Background, shoe floor-shadow & RGB edge decontamination (zero white fringe)**:
   - Flood-fill exterior white AND cool neutral studio floor shadows under/behind shoe soles (`y >= 0.90*h`), remove enclosed white pockets down to `area >= 4px` (protecting eye whites, light chest prints, and warm sneaker uppers), shave 1px of white-blended exterior JPEG anti-alias pixels, and run **Voronoi nearest-foreground RGB color decontamination** (`cv2.distanceTransformWithLabels`) so transparent/semi-transparent border texels carry interior foreground RGB instead of `#FFFFFF` (eliminating WebGL bilinear white halos on dark/sunset stages).
2. **Unified torso + independent multi-joint articulated arms (Shoulder → Elbow → Wrist)**:
   - Keep head, neck, side-locks, torso, clothes, and legs on a single skinned `character.png` (`z=30`, `32×48` mesh + `weights.png` with `R=head`, `A=torso`, `G=0`, `B=0`).
   - Split `arm_l`/`arm_r` as independent multi-joint articulated layers (`z=24/25`, strictly **behind** `character`, fine mesh `[16, 40]`), anchored in the engine to torso-deformed shoulder pivots with **explicit anatomical `joints: { "elbow": [ex, ey], "wrist": [wx, wy] }`**.
   - **Bone-axis projection (ZERO arm thickening / ZERO ballooning)**: Engine rotates the hand around `wrist` along the forearm axis and the forearm+hand around `elbow` along the upper-arm axis so every pixel across the limb cross-section rotates by the exact same angle — keeping upper-arm and forearm width 100% constant during bending, while back hair and veils stay completely independent!
   - Constrain `character` with an explicit head/side-locks/torso/legs polygon AND keep ONLY the **single largest connected component** so stray arm-outline pixels never remain as floating black wireframe arcs on `character.png`.
3. **Arm completion without chest clipping or outer white fringe**:
   - Bridge arm jewelry (`arm_jewelry`) strictly in its true vertical `y` band so shoulder hair never matches red/gold jewelry; never `MORPH_CLOSE` across dark clothing or hair.
   - Synthesize the rounded pure-skin shoulder dome and straight inner-bicep completion strictly on the **inner half** of each arm (≥14px away from outer arm lineart), stopping cleanly **above** any lower chest/cup overhang so zero pixels protrude at idle (`0°`) or clip during motion.
   - Keep the artist's original 1px dark outer arm lineart untouched and apply crisp 1px anti-aliased alpha (never blurry 3px feather) so dark hair/backgrounds show zero white halo (`毛边`/`发白`).
4. **Back hair & cloth completion**:
   - Trim detached flecks (`< 35px`) and keep root tuck strictly above the shoulder top (no shoulder icicles).
   - Inpaint arm-occluded lower hair using a **hair-only row-wise median gradient canvas** + `cv2.inpaint(..., INPAINT_TELEA)` + subtle vertical strand blur so arm skin never bleeds into hair gradients.
5. **Expression & mouth overlays**:
   - Mask strictly inside the V-shaped inner face polygon × eroded (`5×5`) face foreground alpha + smooth ellipse (`mouth_*` strictly above chin contour) to prevent jawline white spots.
6. **Motions, anatomical biomechanics, anti-deformation & speaking contract**:
   - Include standard motions compatible with `/api/chat/motion` (`greet`, `cheer`, `heart`, `wink`, `shy`, `surprise`, `proud`, `thinking`, `nod`, `sway`).
   - **Anatomical Biomechanics & Anti-Deformation (人体力学与防大变形硬性规范)**:
     - **Full-length rigid-bone arm weighting (zero rubber-balloon elbows)**: Arm weights MUST cover the entire anatomical limb from shoulder through elbow, forearm, wrist, and fingertips along the A-pose diagonal — NEVER terminate arm weights mid-forearm/at waist (which pins the hand and balloons the elbow!). Keep torso/waist/hips strictly at `wArm = 0`.
     - **Asymmetric physiological joint ROM (禁止反折与胸腔穿模)**: `armL ∈ [-12°, +26°]`, `armR ∈ [-26°, +12°]` (outward swing natural, inward capped to avoid chest clipping); `elbowL ∈ [-8°, +38°]`, `elbowR ∈ [-38°, +8°]` (human elbow flexes inward/upward only, never hyperextends backward); `headX ∈ [-22°, +22°]`, `headY ∈ [-16°, +16°]`, `headZ ∈ [-14°, +14°]`, `bodyZ ∈ [-4°, +4°]`.
     - **Volume-preserving skinning + soft-body separation**: Never add artificial sine-shear/rubber-bend offsets to arms; pair rigid bone rotation with subtle anatomical clavicle lift (`~5–6px` on outward raise). Keep soft-body secondary motion (hair, ribbons, veils, breathing) decoupled from rigid limb bones.
     - **Interior white-pocket & edge decontamination**: Even for single-image Studio imports, always remove all 4-corner exterior white, enclosed interior white pockets (armpits/waist/hair/leg gaps, protecting the face/eye ellipse), and 1px JPEG white halo before Voronoi RGB decontamination so no white blocks or halos ever appear during motion.
   - **No arm wobbling/flailing**: Keep arms completely still (`0°`) during `idle` and normal `speaking` (no sinusoidal arm wiggle in engine), keep expression-only motions (`wink`, `shy`, `thinking`, `nod`) at `0°` arm swing, and match gesture arm angles to style — anime avatars may use expressive swings up to `±26°`, while **photorealistic human avatars with rigid shoulder-only arms must stay calm and restrained (`±10°..15°` max)** with smooth ease-in/hold/ease-out and zero rapid back-and-forth oscillation.
   - Match Hu Tao #1 speaking cadence (`mode: "hutao_v1"`, `smooth: 0.52`, `pollMs: 35`, `fallbackMin: 0.30`, `fallbackSpan: 0.48`, `fallbackIntervalMs: 115`, `pauseBlink: true`), keep `crystalSparkles: []` unless explicitly requested, and bump `manifest.version` on every revision.

### Phase 3 — Mandatory Visual WebGL QA (Before Any Delivery or Deploy)

Run the automated QA harness [qa_render_ht25d.py](./scripts/qa_render_ht25d.py) against the built directory:

```powershell
python .agents/skills/ht25d-avatar-pipeline/scripts/qa_render_ht25d.py `
  --build-dir output/<model-dir>/ht25d_build `
  --out-dir output/<model-dir> `
  --tag v1
```

It bundles `frontend/frontend/src/services/avatar25dEngine.ts` with `esbuild` and renders via headless Chrome WebGL (SwiftShader) onto both the real stage background and a dark charcoal audit backdrop (`#1b1d24`), producing three mandatory QA sheets:
- `qa_<tag>_layers_green.png` — 2× zoomed `character`, `arm_l`, `arm_r`, `hair_back_l`, `hair_back_r` on bright green `(60,180,60)`.
- `qa_<tag>_webgl_poses.png` — 4× zoomed live-background renders of `idle`, `greet`, `cheer`, `shy` (plus optional `--face-qa` for `surprise + mouth_o`).
- `qa_<tag>_fullbody_edges.png` — **Dark-backdrop (`#1b1d24`) full-body + 3× zoomed head/hair & feet/shoes white-fringe audit** (any 1px white halo or leftover floor shadow under shoe soles is immediately visible).

Inspect **ALL THREE** images with `read_file` (`MediaResolution="high"`) and verify all 9 gates (including the automated **Motion Audit** printed by `qa_render_ht25d.py`):
1. Zero white background pockets around neck, jawline, hair gaps, or `mouth_o` chin edge.
2. Zero floating dark outlines/arcs on `character` green-screen tile.
3. Zero transparent slits or dark clothing slivers on `arm_l` / `arm_r` green-screen tiles.
4. Zero white fringe / blurry halo along outer arm lineart, hair, clothes, pants, or hands on the dark-backdrop audit sheet.
5. **Zero white/light-gray studio floor shadows or white halo beneath/between shoes and soles** on `qa_<tag>_fullbody_edges.png`.
6. Zero chest/clothing clipping, pointy shoulder corners, or skin triangles poking out in `idle`, `greet`, `cheer`, and `shy`.
7. Full, straight, un-notched inner upper arms/sleeves at gesture peaks and smooth rounded shoulders.
8. Complete, notch-free back hair behind moved arms, upright calm idle posture, and feet clearing the bottom chat button.
9. **Motion & Arm-Stability Audit (`audit_motions`)**: `idle` and `speaking` have zero unsolicited arm wiggle; every motion starts and ends at `0°`; expression-only motions (`nod`, `shy`, `wink`, `thinking`) do not flap arms; arm angular velocity stays smooth (≤ 65 deg/s) and amplitude matches art style (≤ 16° for photorealistic avatars, ≤ 34° for stylized anime).

If any gate fails, fix the builder script, rebuild, and re-run visual QA until all 9 gates pass cleanly.

### Phase 4 — Build, Deploy & Atomic Live Outfit Replacement

1. **If application code changed** (`avatar25dEngine.ts`, Vue components, or backend):
   - Run `Push-Location frontend\frontend; npm.cmd run build; Pop-Location` (must exit 0) and backend `pytest` if backend changed.
   - Update `AI_UPDATES.md`, commit, push to `origin main`, and deploy per `DEPLOYMENT.md` (`check` -> `backup` -> `build --base <prev>` -> `deploy` -> `fetch`, confirm 9/9 checks pass and Docker build cache is cleared).
2. **To atomically replace an existing production outfit** (zero downtime, preserves user memory/persona/preview):

```powershell
python .agents/skills/ht25d-avatar-pipeline/scripts/deploy_outfit_atomic.py `
  --outfit-id 1 `
  --zip output/<model-dir>/<package>.zip `
  --build-dir output/<model-dir>/ht25d_build `
  --expect-version 8
```

This uploads via SFTP, extracts with `app.services.model_archive.extract_model`, recomputes `motion_manifest` via `build_motion_manifest` (storing the returned JSON string directly without double-encoding), atomically swaps the outfit directory, verifies `version` and layer SHA256 hashes 100% match local build files, and checks `https://hutao1314.xyz/api/health` returns `200`.

3. **Finalize docs & Git**: Update `AI_UPDATES.md` (and `HANDOFF.md` on releases) with commit hash, backup path (if app deployed), SHA256 hashes, and QA sheet links; commit, push to `origin main`, verify `git status -sb` is clean, and remind the user to hard-refresh (`Ctrl + F5`).
