# Modular Character IP Workflow State Contract

The root Skill owns routing. Specialist nodes own their own work and can also
be called independently when their input contract is satisfied.

The root is the implicit entry point for character/person IP design requests.
It supports two primary input modes:
1. **Image Input (Mode 1)**: Real person photo/portrait or existing cartoon/stylized character image.
2. **Non-Image Input (Mode 2)**: Local folder, project context, web URL, or text description.

## Fixed Character IP Workflow

```text
character_intake (dual-input processing)
  -> direction_planning (internal A/B/C planning with PG form & MS style mapping)
  -> candidate_rendering (renders exactly A, B, C as full-body images using a direction-selected 1:1 or 2:3 canvas)
  -> visual_review (strict human anatomy, 5 fingers, face symmetry, and scope QA)
  -> awaiting_feedback (guided revision footer + PG & MS gallery links)
  -> holistic_revision (when user feedback arrives, re-plans the affected candidate)
  -> candidate_rendering (regenerates affected candidate only)
```

From `awaiting_feedback`, a bare A/B/C selection returns to revision routing;
only an explicit final confirmation such as “满意 A”, “A 就这个” or “C 定稿”
can enter final delivery after QA:

```text
awaiting_feedback
  ├─ A/B/C only -> holistic_revision or continued feedback
  ├─ modification -> holistic_revision -> candidate_rendering (affected label)
  └─ explicit final confirmation -> target/assets/character-ip/character.png (one image)
```

There is no text-direction approval stage between planning and rendering. The
design director plans A/B/C internally, and the renderer creates three separate
complete IP images by default. When readable materials are available,
intake does not ask the user to choose a style, head-to-body ratio, or archetype;
the director decides three distinct role concepts from the evidence.

The orchestrator automatically creates an internal `output_contract` containing
exactly A, B and C as one full-body `ip_candidate` each. The contract permits
the director to select either a 1:1 square or 2:3 vertical canvas for each
direction. This is a guard, not a user-facing approval step. Validate it with
`scripts/workflow_state.py`.

There is no anchor-image, turnaround, three-view, avatar, expression-sheet,
sticker, intro, wallpaper or derivative-asset branch in this project. Do not
inherit such outputs from another Skill. The workflow has no `master` or
`prototype` state.

## Node Handoff Envelope

Each handoff records only what the next node needs:

- `input_mode`: `"image"` | `"context_text"` | `"hybrid"`
- `source_materials`: list of input objects (local paths, URLs, text briefs)
- `identity_lock`: only 3–5 recognition-bearing anchors: facial topology, hair silhouette, signature features and body demeanor. Casual photograph outfit (t-shirts, pajamas, plain office wear), palette, setting and pose are not identity locks and are discarded by default.
- `photo_attributes_released`: source-photo attributes (outfit, setting, pose) deliberately discarded and available for complete bespoke redesign.
- `inferred_preferences`: evidence-based visual and fashion taste hypothesis used by the director to design bespoke wardrobe systems for A (气场觉醒), B (平行宇宙), and C (潮玩先锋).
- `project_context`: product, brand, account or lore background
- `confirmed_brief`: normalized brief with must_keep, must_avoid, requested_exaggeration
- `current_stage`: current workflow stage
- `directions`: 3 validated bold concept records for A (气场觉醒), B (平行宇宙), and C (潮玩先锋) after planning, each including character thesis, identity anchors, released photo attributes, world role, bespoke costume system, silhouette motif, palette logic, material language and transformation rationale. No conservative options.
- `output_contract`: fixed A/B/C output specification
- `candidate_paths`: generated candidate image file paths after rendering
- `qa_results`: anatomy, face, fingers, joints and composition QA status per candidate
- `active_candidate`, `user_feedback`, and explicit keep-locks for revision
- `final_confirmation`: recorded only when the user names a candidate and clearly says
  it is satisfactory, selected for final, or otherwise uses unambiguous final wording

## Confirmation Semantics

The first normal user choice occurs after A/B/C images are delivered. “选 B”
or “第二个可以” means revise or continue from B. It is not final, does not
create a master or prototype, and does not trigger a new asset category. Only
an explicit final confirmation after QA permits copying the selected image to
`<target-project-root>/assets/character-ip/character.png`. The target project is the
folder being designed, never inside the installed Skill directory.

## Failure Recovery

- Missing context/unreadable image -> return to intake with one concise clarifying question.
- Weak or duplicate directions -> redesign internally inside the design-director node.
- Failed anatomy/fingers/face QA -> regenerate only the failing A/B/C candidate.
- User feedback -> route to revision director for whole-character holistic reassessment,
  then regenerate the affected candidate.
- A clear final confirmation -> deliver only the selected QA-approved candidate
  at `<target-project-root>/assets/character-ip/character.png`.
