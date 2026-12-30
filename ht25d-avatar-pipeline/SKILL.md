---
name: ht25d-avatar-pipeline
description: >-
  End-to-end production workflow for designing, generating, rigging, packaging, WebGL-QA verifying,
  and deploying HT25D (Live2D-like 2.5D interactive) digital human avatars and wardrobe outfits
  in the duihua system. Use when the user asks to create a new 2.5D avatar or outfit, convert
  character illustrations into an HT25D zip package, fix visual/rigging artifacts (clipping,
  fringing, missing limbs, expression leaks), or atomically replace an outfit on production.
---

# HT25D 2.5D Digital Human & Outfit Pipeline

Build studio-grade HT25D (`avatar25d.json` inside `.zip`/`.7z`) avatars and wardrobe outfits that render cleanly in `Avatar25dEngine`, pass visual WebGL inspection, and integrate with the `/api/chat/motion` and wardrobe (`/outfits`) systems.

## When to Read References

- Before modifying layer segmentation, rigging, weights, motions, or `avatar25dEngine.ts`, read [HT25D Spec & Verified Pitfalls](./references/ht25d-spec-and-pitfalls.md).
- Before generating source character artwork, read [Art Generation Prompts](./references/art-prompts.md).

## End-to-End Workflow

### Phase 1 — Generate Artwork & Mandatory Human Review Gate

1. Inspect any existing character portrait/preview in `frontend/frontend/src/assets/` (or user-provided references) so facial features, skin texture, blemishes/details, eyes, and hairstyle stay 100% faithful to the real person/character (do NOT over-beautify or airbrush real faces).
2. Generate the **front standing illustration (`864×1152`, 3:4)** first (via `image-generator` or user-supplied Nano Banana outputs) using the constraints in [art-prompts.md](./references/art-prompts.md):
   - Pure `#FFFFFF` studio background, strictly symmetrical front A-pose, full body head-to-toe with visible shoes, arms angled ~20–25° away from torso, crisp dark lineart, zero cast shadows.
3. **MANDATORY HUMAN REVIEW STOP**: Present the generated standing illustration directly to the user and **wait for explicit approval** before generating the expression sheet or starting Phase 2 rigging/packaging. If the user requests changes to likeness, skin texture, body build, outfit, or pose, regenerate and ask for review again.
4. After standing-art approval, generate the **3×3 expression & lip-sync sheet (`1024×1024`)** using the approved standing illustration as the sole reference (identical face geometry, skin texture, bangs, lighting, and tone).
5. Verify OpenCV template-match alignment of cell `(0,0)` onto the standing face achieves correlation **≥ 0.94** and **show the expression sheet to the user for confirmation** before packaging. If rejected or misaligned, regenerate before entering Phase 2.

### Phase 2 — Segment Layers, Rig & Build HT25D Package

Use [tools/build_hutao_25d.py](../../../tools/build_hutao_25d.py) as the canonical reference builder (clone/parameterize for new characters or outfits). Enforce these non-negotiable rules:

1. **Background, shoe floor-shadow & RGB edge decontamination (zero white fringe)**:
   - Flood-fill exterior white AND cool neutral studio floor shadows under/behind shoe soles (`y >= 0.90*h`), remove enclosed white pockets down to `area >= 4px` (protecting eye whites, light chest prints, and warm sneaker uppers), shave 1px of white-blended exterior JPEG anti-alias pixels, and run **Voronoi nearest-foreground RGB color decontamination** (`cv2.distanceTransformWithLabels`) so transparent/semi-transparent border texels carry interior foreground RGB instead of `#FFFFFF` (eliminating WebGL bilinear white halos on dark/sunset stages).
2. **Unified torso + independent rigid arms**:
   - Keep head, neck, side-locks, torso, clothes, and legs on a single skinned `character.png` (`z=30`, `32×48` mesh + `weights.png` with `R=head`, `A=torso`, `G=0`, `B=0`).
   - Split `arm_l`/`arm_r` as independent rigid rotating layers (`z=24/25`, strictly **behind** `character`), anchored in the engine to torso-deformed shoulder pivots.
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
6. **Motions, arm discipline & speaking contract**:
   - Include standard motions compatible with `/api/chat/motion` (`greet`, `cheer`, `heart`, `wink`, `shy`, `surprise`, `proud`, `thinking`, `nod`, `sway`).
   - **No arm wobbling/flailing**: Keep arms completely still (`0°`) during `idle` and normal `speaking` (no sinusoidal arm wiggle in engine), keep expression-only motions (`wink`, `shy`, `thinking`, `nod`) at `0°` arm swing, and match gesture arm angles to style — anime avatars may use expressive swings up to `±26°..32°`, while **photorealistic human avatars with rigid shoulder-only arms must stay calm and restrained (`±10°..15°` max)** with smooth ease-in/hold/ease-out and zero rapid back-and-forth oscillation.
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

This uploads via SFTP, extracts with `app.services.model_archive.extract_model`, recomputes `motion_manifest` via `build_motion_manifest` (storing the returned JSON string directly without double-encoding), atomically swaps the outfit directory, verifies `version` and layer SHA256 hashes 100% match local build files, and checks `https://your-domain.example/api/health` returns `200`.

3. **Finalize docs & Git**: Update `AI_UPDATES.md` (and `HANDOFF.md` on releases) with commit hash, backup path (if app deployed), SHA256 hashes, and QA sheet links; commit, push to `origin main`, verify `git status -sb` is clean, and remind the user to hard-refresh (`Ctrl + F5`).
