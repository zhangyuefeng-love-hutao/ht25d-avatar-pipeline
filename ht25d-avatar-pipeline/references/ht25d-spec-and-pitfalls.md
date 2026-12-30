# HT25D Format Specification & Verified Pitfall Catalog

## 1. HT25D Package Structure (`.zip` / `.7z`)

Entry manifest file: `avatar25d.json` at package root (validated by `backend/backend/app/services/model_archive.py` `_ht25d_entry` and parsed by `backend/backend/app/services/model_motion_manifest.py`).

```text
<package>.zip
├── avatar25d.json          # Required manifest (format: "ht25d")
├── preview.webp            # Embedded preview extracted automatically when no custom preview is uploaded
├── layers/
│   ├── character.png       # z=30, unified skinned head+neck+sidelocks+torso+legs
│   ├── weights.png         # RGBA bone weights matching character.png box (R=head, G=0, B=0, A=torso)
│   ├── arm_l.png           # z=24, rigid left arm (viewer left) behind character
│   ├── arm_r.png           # z=25, rigid right arm (viewer right) behind character
│   ├── hair_back_l.png     # z=10, pendulum back hair (parent: head)
│   ├── hair_back_r.png     # z=11, pendulum back hair (parent: head)
│   ├── veil_l.png          # z=15, optional cloth physics layer (parent: body)
│   └── veil_r.png          # z=16, optional cloth physics layer (parent: body)
└── expressions/
    ├── eyes_blink.png      # z=42, face-masked eye overlay (parent: head)
    ├── eyes_happy.png
    ├── eyes_wink.png
    ├── eyes_shy.png
    ├── eyes_surprise.png
    ├── mouth_a.png         # z=46, chin-safe elliptical mouth overlay (parent: head)
    ├── mouth_i.png
    └── mouth_o.png
```

### Key Manifest Fields (`avatar25d.json`)

- `format`: `"ht25d"` (required)
- `version`: integer incremented on every revision (used to verify live cache replacement)
- `canvas`: `{ width, height, centerX, feetY, headY }`
- `speaking`: Hu Tao #1 compatible cadence:
  `{ mode: "hutao_v1", smooth: 0.52, pollMs: 35, fallbackMin: 0.30, fallbackSpan: 0.48, fallbackIntervalMs: 115, pauseBlink: true, headNodAmp: 2.8, bodySwayAmp: 1.8 }`
- `parts[]`: `{ id, file, z, box: { x, y, w, h }, pivot: [px, py], mesh: [segX, segY], depth, parent, side?, skinned?, weightsFile?, rig?, breath?, physics? }`
- `overlays`: `{ [key]: { file, box: { x, y, w, h }, parent: "head" } }`
- `crystalSparkles`: keep `[]` by default unless user explicitly asks for animated sparkles.
- `motions[]`: `{ id, name, group, duration, expression, hearts?, keyframes: [{ t, headX, headY, headZ, bodyX, bodyZ, armL, armR, bounce }] }`

---

## 2. Verified Pitfalls & Root-Cause Fixes (v1 -> v8)

Every failure mode below actually occurred in production and has a verified permanent fix:

| # | Symptom | Root Cause | Permanent Fix |
| :- | :--- | :--- | :--- |
| 1 | Textures render **upside down** | `createImageBitmap(blob)` causes Three.js WebGL to ignore `tex.flipY = true` | Load textures via `HTMLImageElement` + `URL.createObjectURL(blob)` with `tex.flipY = true` in `avatar25dEngine.ts`. |
| 2 | Feet hidden behind bottom「开始聊天」button | Viewport fit ignored bottom CTA height | `Avatar25dEngine.resize()` reserves `padBottomFrac = max(0.185, 94 / stageHeight)` when `keepFeetVisible` is true. |
| 3 | White background flash while loading / switching outfits | Async component mount + opaque `avatar-loading-preview` covering stage | Direct-import `Avatar25d` in `AvatarRenderer.vue`, keep persistent outer `stageBackground` shell, call `renderer.setClearColor(0x000000, 0)`, suppress opaque loading preview when `stageBackground` exists. |
| 4 | White pockets around neck / jawline hair gaps | Enclosed white-pocket threshold too large | Lower enclosed white-pocket cleanup threshold to `area >= 4px` (with stronger `dist < 40, sat < 22` pass in `y=216..360`), explicitly protecting eye whites, warm skin, and shoe highlights. |
| 5 | Shoulder splits / rectangular seams during motion | Splitting head/neck/torso into separate rigid layers | Unify head, neck, side-locks, torso, and legs into one skinned `character.png` + `weights.png`; place rigid arms behind `character` (`z=24/25 < 30`). |
| 6 | "Giraffe neck" stretch during head/body motions | Extra vertical lift added to head anchor | Anchor `headAnchor` strictly to the exact torso-transformed `neckPivot` with zero vertical lift; taper 2.5D head perspective to zero at neck base. |
| 7 | Two white spots below chin during `mouth_o` / `surprise` | Rectangular mouth overlay corners extended past V-shaped chin into white sheet background | Mask mouth overlays with a smooth ellipse strictly inside the V-shaped inner face polygon × eroded (`5×5`) face foreground alpha. |
| 8 | Wavy sawtooth inner arm edge & hip accessory pull | Coarse grid skinning across narrow armpit gap | Split `arm_l`/`arm_r` into crisp independent rigid layers (`z=24/25`) anchored to exact torso-deformed shoulder joints; negate arm rotation sign (`-armDeg * DEG`) for Three.js Y-up space. |
| 9 | Distracting constant shoe twinkling | `crystalSparkles` points active during idle | Leave `crystalSparkles: []` unless user requests sparkles. |
| 10 | Constant idle swaying / leaning crooked when mouse moves | Sinusoidal idle rocking + mouse-driven `bodyX`/`bodyZ`/`headZ` | Remove idle body rocking and mouse body tilt; keep upright calm idle + gentle breathing; mouse only steers subtle head gaze `±6.5°`. |
| 11 | Skin triangle poking out beside/below chest cups | Synthesized `inner_bicep` polygon extended down behind/past the lower cup curve (`y=385..412`) | Stop inner-bicep completion strictly above the lower cup curve (`y <= 383`); constrain newly synthesized pixels behind `character` (`cover_mask`) at idle `0°`. |
| 12 | Arms cannot open wide (`±7°` stiff posture) | Engine clamped `targetArmL/R` to `±8°` | Raise engine arm clamp to `±45°` and author expressive wide keyframes (`±20°..34°`). |
| 13 | Concave missing chunks on inner upper arms + floating black arcs | (a) `MORPH_CLOSE` bridged across dark clothing onto arms; (b) unclaimed dark arm-outline pixels fell into `character.png` (`z=30`); (c) eroded `cover_mask` left a transparent slit between arm and chest; (d) red-brown shoulder hair matched `gold_or_ruby` | (a) Bridge `MORPH_CLOSE` ONLY across `skin \| arm_jewelry`; (b) mask `character` with an explicit torso/side-locks polygon + keep ONLY largest connected component; (c) fill `bicep_poly` continuously across the seam without eroded gap; (d) restrict `arm_jewelry` to its true `y` band (`y >= 338`). |
| 14 | Outer upper arm looks fuzzy / jagged / whitish (`毛边` + `发白`) | `bicep_poly` & `dome_mask` crossed past the outer arm contour and painted bright `skin_rgb` over dark brown hair + 3px blurry feather | Confine `bicep_poly` & `dome_mask` strictly to the **inner half** of the arm (`>=14px` from outer arm contour); smooth arm mask (`MORPH_CLOSE 5×5`), keep original 1px dark outer lineart untouched, and use crisp 1px anti-aliased alpha. |
| 15 | Double-encoded `motion_manifest` in DB when scripting live swap | `build_motion_manifest(entry, root)` already returns a JSON `str` | Write `motion_manifest` directly to `digital_human_outfits.motion_manifest` without calling `json.dumps()` again. |
| 16 | White halo around entire silhouette & white/light-gray patches under shoes on dark/sunset stages | (a) Photorealistic white-backdrop JPEGs have 1–2px white-blended anti-alias edge pixels + transparent texels still hold `RGB=(255,255,255)` that WebGL bilinear filtering samples; (b) studio photos cast cool light-gray floor shadows (`BGR 135..235`) beneath/behind shoe soles | (a) Erode exterior silhouette by 1px and run **Voronoi nearest-foreground RGB bleed** (`cv2.distanceTransformWithLabels`) so transparent/border texels inherit interior foreground RGB; (b) include cool neutral light-gray floor shadows (`y >= 0.90*h`, low saturation & low R-G-B spread) in exterior flood-fill; (c) always inspect `qa_<tag>_fullbody_edges.png` on `#1b1d24` dark charcoal before release. |
| 17 | Arms flapping / wobbling awkwardly during speaking or expression motions (`胳膊乱晃`) | (a) `avatar25dEngine.ts` added automatic `Math.sin(t * 2.8) * 1.6` arm wiggle while `status === 'speaking'`; (b) rigid shoulder-only arms on photorealistic avatars swung `±20°..32°` across nearly every motion including `wink`/`thinking`/`shy` | (a) Remove automatic speaking arm wiggle from `avatar25dEngine.ts` (arms move ONLY from explicit motion keyframes); (b) keep expression-only motions (`nod`, `shy`, `wink`, `thinking`) at `0°` arm swing, keep photorealistic gestures calm (`±10°..15°` max, ≤ 65 deg/s), and enforce automated `audit_motions()` in `qa_render_ht25d.py`. |
