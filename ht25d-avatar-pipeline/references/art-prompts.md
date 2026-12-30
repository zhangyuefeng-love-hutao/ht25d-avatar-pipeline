# Art Generation Prompts & Multi-Agent Image Routing (HT25D)

> **Human Review Gate**: Always stop after generating the standing image and present it to the user for explicit approval before generating the 3×3 expression sheet or starting rigging/packaging. Repeat the review stop after generating the expression sheet. For real-person portraits, explicitly preserve authentic skin texture, slight blemishes/acne marks, nose/jaw proportions, and faint stubble — never over-beautify or airbrush into a generic smooth anime face.

---

## 0. Multi-Agent Image Provider Routing

| Agent / Environment | Recommended Tool / API | Standing Size | 3×3 Sheet Size | Key Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `image-generator` (Nano Banana) | Native 3:4 (`864×1152`) | Native 1:1 (`1024×1024`) | Max 3 `ImagePaths`; if >2 face refs, stitch a side-by-side collage first. On HTTP 429/503, stop and hand prompts to user. |
| **Codex / OpenAI Images** | `images.edit` (with reference photos) or `images.generate` (`gpt-image-1`) | `1024x1536` (3:4, downsample to `864×1152`) | `1024x1024` | Set `quality="high"`, `input_fidelity="high"` (for real-person likeness), `background="opaque"` (`#FFFFFF` flat backdrop). Pass up to 4 reference photos directly or a clean collage. |
| **Gemini Banana Web** | User browser UI | 3:4 portrait (`1500×2000` / `864×1152`) | 1:1 square (`2000×2000` / `1024×1024`) | Provide ready-to-paste standing + 3×3 prompts; user uploads approved outputs back to workspace. |

### Codex / OpenAI Images Reference Snippet (Python)

```python
from openai import OpenAI
client = OpenAI()

# Step 1: Standing A-pose portrait from reference photo(s)
with open("ref_face.jpg", "rb") as ref:
    res = client.images.edit(
        model="gpt-image-1",
        image=[ref],
        prompt=STANDING_PROMPT,
        size="1024x1536",
        quality="high",
        input_fidelity="high",
        background="opaque",
    )

# Step 2: After user approves standing.png, lock 3x3 expression sheet to standing.png ONLY
with open("01_standing.png", "rb") as standing:
    res_expr = client.images.edit(
        model="gpt-image-1",
        image=[standing],
        prompt=EXPRESSION_SHEET_PROMPT,
        size="1024x1024",
        quality="high",
        input_fidelity="high",
        background="opaque",
    )
```

---

## 1A. Front Standing — Anime / 2D Illustration (`3:4`, `864×1152`)

Required layout rules for clean automatic rigging:
- **Pure `#FFFFFF` flat studio background** (zero gradient, zero floor shadow, zero ambient glow).
- **Strictly front-facing symmetrical A-pose**: head upright and centered, shoulders level, both arms straight and angled cleanly outward ~20–25° away from waist/hips so hands and forearms do not overlap torso/hips/thighs.
- **Full body head-to-toe** with comfortable top margin (~6%) and bottom margin (~3%) so shoes/heels are 100% visible without cropping.
- **Crisp dark-brown anime lineart** with clean color separation between skin, hair, and outfit; avoid soft white mist or floating particles near body edges.

Template prompt:
```text
Full-body front-facing anime character standing illustration in official Genshin Impact cel-shaded art style, strictly matching the exact face, eye shape, pupil motifs, eyebrow curve, and hairstyle of the attached reference character.
Outfit: <detailed outfit & footwear description>.
Pose: strictly symmetrical front-facing standing A-pose, head upright looking straight at camera with a warm gentle smile, shoulders level, both arms straight and angled cleanly outward about 22 degrees away from the waist and hips with relaxed open fingers, legs straight and slightly apart, full shoes fully visible.
Composition: full body from top of head to bottom of shoes centered vertically in 3:4 portrait frame with clean margin above head and below feet.
Background: pure flat #FFFFFF solid white background, zero floor shadow, zero glow, zero particles, crisp clean anime lineart ready for Live2D layer separation.
```

## 1B. Front Standing — Photorealistic Real-Person Studio Photo (`3:4`, `864×1152` / `1024×1536`)

Use when the user wants a **real, unretouched, non-anime** digital human of a real person:
```text
RAW, UNRETOUCHED, PHOTOREALISTIC full-body front-facing studio photograph (3:4 portrait) of the EXACT real person from the attached reference photos.
Style: genuine crisp real-life DSLR photograph ONLY (ZERO anime, ZERO 2D illustration, ZERO comic lineart, ZERO 3D render, ZERO beauty filter, ZERO skin smoothing).
Face & likeness (CRITICAL): faithfully preserve real face shape, jaw/cheeks, nose width, natural lips, eyeglasses (if worn), hairstyle, authentic raw skin texture (pores, light blemishes/acne marks, uneven tone, faint stubble if present), and natural everyday body build.
Outfit: <detailed realistic outfit & footwear description; prefer clean short/long sleeves without loose flapping aprons covering hips/arms>.
Pose & background (STRICT for 2.5D rigging): strictly symmetrical straight-on front standing A-pose, head upright facing straight into camera, shoulders level, both arms straight and angled outward ~22 degrees away from torso and trousers with a clear solid white gap all the way down, empty relaxed hands, legs straight and slightly apart, full head-to-toe including full shoes visible with comfortable top/bottom margins. Flat uniform pure #FFFFFF seamless white studio backdrop, even flat front lighting, ZERO floor shadow, ZERO vignette, ZERO text.
```

## 2. 3×3 Expression & Lip-Sync Sheet (`1:1`, `1024×1024`)

Required layout rules for ≥ 0.94 template alignment onto the standing face:
- Attach the **final approved standing illustration** as the sole visual reference.
- Lock **identical face shape, jaw contour, hairline, bangs, hair accessories, lighting, and skin tone** across all 9 cells so only the eyes, eyebrows, blush, and mouth change.
- Pure `#FFFFFF` background with clean 3×3 grid alignment and zero text labels or borders overlapping the face.

Template prompt:
```text
A clean 3x3 expression and lip-sync sprite sheet (1:1 square, 9 equal cells, pure #FFFFFF solid white background, no text labels, no grid lines touching the character) showing ONLY the head and upper neck of the exact character from the attached standing illustration.
Every single cell MUST keep the exact same camera angle (strictly straight-on front view), head scale, face contour, jawline, bangs, hair accessories, lighting, and skin tone as the attached standing illustration — change ONLY eyes, eyebrows, blush, and mouth:
Row 1: (1) neutral gentle smile matching reference, (2) happy closed curved smiling eyes with soft blush, (3) playful wink with one eye closed and cheerful open smile.
Row 2: (4) shy embarrassed expression with wavy mouth and rosy cheek blush, (5) surprised wide bright eyes with small round open mouth, (6) calm closed-eye blink with neutral closed mouth.
Row 3: (7) lip-sync vowel "A" open oval mouth with neutral open eyes, (8) lip-sync vowel "I" wide smiling slightly open mouth with neutral open eyes, (9) lip-sync vowel "O" small round open mouth with neutral open eyes.
Crisp cel-shaded anime lineart identical to the attached illustration.
```
