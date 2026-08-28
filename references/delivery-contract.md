# Modular Character IP Delivery Contract

This document defines standard delivery output formats, QA criteria, and target paths for Character IP Studio.

## Target Delivery Output

When explicit final confirmation is provided by the user (e.g. “满意 A”, “A 就这个”, “C 定稿”), the QA-approved candidate is copied to:

```text
<target-project-root>/assets/character-ip/character.png
```

Where `<target-project-root>` is the project/account/folder supplied by the user during intake.
Never write the final image into the installed Skill directory.

## File Specifications

- **Format**: PNG (RGB or RGBA)
- **Aspect Ratio**: Direction-selected `1:1` square or `2:3` vertical. Do not crop or force a square canvas when the vertical silhouette is better served by portrait framing.
- **Recommended Dimensions**: 1536x1536 for square or 1024x1536 for vertical (1024px minimum on the short edge)
- **Subject**: Exactly one complete uncropped full-body character IP.
- **View & Pose**: **STRICT STRAIGHT-ON FRONT VIEW (必须为严格全身正视图)**。角色必须面向镜头站立，面部、五官、躯干、双臂、双腿及双脚完全正面朝向镜头，展现清晰正视剪影，严禁侧身、侧脸、背身、大幅度侧向旋转或俯仰视角。
- **Composition**: Centered with clear safety margins, clear background separation, no cutoff at feet or head.
- **Forbidden Elements**:
  - No photo-realism, realistic human skin pores, or live-action photographic portrait appearance.
  - No handheld props, tools, bags, phones, tablets, pens, books, or weapons in hands (hands must be 100% empty and visible).
  - No text, typography, speech bubbles, watermark, logo or UI frames.
  - No scenery, room interior, complex environmental background, or second character.
  - No disconnected floating props or objects (unless wearable character accessories like glasses, hat, necklace, watch).

## Human IP Visual & Anatomy QA Checklist

1. **Head & Facial Integrity**:
   - Natural head-to-body proportion following the specified PG archetype.
   - Symmetrical eyes with clear, focused gaze.
   - Distinct, well-proportioned nose and mouth.
   - No distorted pupils, melted features, or double faces.
   - If glasses or accessories are present, they must rest naturally on the bridge of the nose and ears.
2. **Hands & Fingers**:
   - Exactly 5 distinct fingers per hand (or exactly 4 if explicitly designed in a 4-finger chibi cartoon style).
   - Natural knuckles and palm structure; correct thumb orientation (pointing inward toward body in standard relaxed pose).
   - **Strictly Empty Hands**: Both hands must be 100% empty and relaxed; no handheld objects, tools, bags, weapons or props.
   - No extra digits, fused/webbed fingers, or missing fingertips.
3. **Limbs & Joints**:
   - Plausible elbow, shoulder, hip, knee, and ankle joint connections.
   - Clean neck-to-torso integration.
   - Grounded posture with realistic balance and weight distribution.
   - No floating limbs, severed limbs, or third legs/arms.
4. **Clothing & Styling QA**:
   - Outfits drape and fold logically according to character posture.
   - Clear separation between skin and fabric edges.
   - **Bespoke High-Concept Wardrobe**: Must be an original, stylish, thematic wardrobe tailored to the direction concept (A 气场觉醒 / B 平行宇宙 / C 潮玩先锋). **Strictly reject candidates that merely copy mundane casual clothing (plain t-shirts, pajamas, everyday office shirts) from the reference photo.**
   - No conservative/boring fallback designs lacking artistic style.
5. **High Artistry & Anti-Photorealism**:
   - Must be an artistic stylized character IP (3D vinyl art toy, stylized sculpture, anime/illustration).
   - **Strictly reject any photo-realistic human skin texture, DSLR camera portraits, or real human photograph look.**
