#!/usr/bin/env python3
"""Deterministic helpers for the Character Design Director node.

This module keeps the dual-input precedence, PG/MS mapping, prompt assembly,
and scoring rules deterministic and testable without calling an external AI image provider.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


LOCK_FIELDS: Tuple[str, ...] = (
    "silhouette",
    "proportion",
    "geometry",
    "face",
    "hair",
    "outfit",
    "line",
    "color",
    "material",
    "composition",
)

HUMAN_SAFETY_LOCKS: Dict[str, str] = {
    "composition": "direction-selected 1:1 square or 2:3 vertical frame, exactly one complete uncropped full-body character in strict straight-on front view (全身正视图), standing facing directly forward towards camera, centered, clear safety margins",
    "line": "clear readable separation of body, hair and garment contours",
    "anatomy": "anatomically correct human structure, exactly 5 fingers per hand, symmetrical eyes, natural joints",
    "empty_hands": "both hands completely empty, open relaxed palms, fully visible 5 fingers each, strictly zero handheld props or held items",
    "anti_photorealism": "high-art stylized character IP artwork, strictly non-photorealistic, bold artistic expression, no real human skin texture, no live-action photograph",
}

CONTEXT_SOURCE_TYPES: Tuple[str, ...] = (
    "local_image",
    "local_path",
    "url",
    "attachment",
    "text_brief",
    "screenshot",
)

INTAKE_STATES: Tuple[str, ...] = (
    "needs_character_context",
    "ready_for_analysis",
    "generic_exploration",
)

SCORE_CRITERIA: Tuple[str, ...] = (
    "character_relevance",
    "silhouette_recognition",
    "facial_memory_hook",
    "outfit_personality_alignment",
    "originality",
    "medium_fit",
)

DIRECTOR_TIERS: Tuple[Tuple[str, str], ...] = (
    ("A", "气场觉醒"),
    ("B", "平行宇宙"),
    ("C", "潮玩先锋"),
)

MIN_DIRECTION_SCORE = 42

DIRECTION_CONCEPT_MODES = {
    "A": "signature-essence",
    "B": "parallel-universe",
    "C": "avant-garde-art",
}
ALLOWED_ASPECT_RATIOS = frozenset({"1:1", "2:3"})
TRANSFORMATION_AXES = frozenset({
    "wardrobe", "palette", "role_context", "era_world",
    "silhouette_proportion", "medium_material",
})
CHARACTER_SYSTEM_FIELDS = (
    "world_role",
    "costume_system",
    "silhouette_motif",
    "palette_logic",
    "material_language",
)

GENERIC_MEMORY_HOOKS = frozenset({
    "cute", "可爱", "好看", "friendly", "友好", "大眼", "big eyes",
    "nice colors", "漂亮配色", "好看的配色", "帅气", "handsome", "beautiful", "普通人",
})


def plan_intake(
    context_sources: Sequence[Mapping[str, Any]] | None = None,
    generic_exploration_requested: bool = False,
) -> Dict[str, Any]:
    """Return the deterministic character-context gate state and input mode.

    Supports dual-input modes:
    - Mode 1: Image input (real person photo / cartoon image)
    - Mode 2: Non-image input (project folder / URL / text description)
    - Hybrid: Both image and text brief
    """

    valid_sources: List[Dict[str, Any]] = []
    rejected_sources: List[Dict[str, Any]] = []
    has_image = False
    has_text_or_context = False

    for raw_source in context_sources or ():
        source = copy.deepcopy(dict(raw_source))
        source_type = source.get("type")
        value = source.get("value")
        usable = (
            source_type in CONTEXT_SOURCE_TYPES
            and isinstance(value, str)
            and bool(value.strip())
            and source.get("available", True) is not False
        )
        if usable:
            valid_sources.append(source)
            if source_type in {"local_image", "attachment", "screenshot"} or any(
                value.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp")
            ):
                has_image = True
            else:
                has_text_or_context = True
        else:
            rejected_sources.append(source)

    if valid_sources:
        status = "ready_for_analysis"
        if has_image and has_text_or_context:
            input_mode = "hybrid"
        elif has_image:
            input_mode = "image"
        else:
            input_mode = "context_text"
    elif generic_exploration_requested:
        status = "generic_exploration"
        input_mode = "context_text"
    else:
        status = "needs_character_context"
        input_mode = "unknown"

    return {
        "status": status,
        "input_mode": input_mode,
        "accepted_source_types": list(CONTEXT_SOURCE_TYPES),
        "context_sources": valid_sources,
        "rejected_sources": rejected_sources,
    }


def build_character_context_request() -> str:
    """Build response when character/project context is missing."""

    return (
        "可以。开始人物 IP 设计前，请先给我任意一种资料：\n"
        "1. **图片输入（推荐）**：真人自拍照、肖像照、生活照或已有卡通图片/草图；\n"
        "2. **项目与人设输入**：本地项目/人设目录路径、产品/品牌/账号网页链接、或 1–3 句人物性格与职业描述。\n"
        "提供其中一种即可，我会先解析特征与身份锁，再直接规划并交付 3 套完整人物 IP 候选。"
    )


def resolve_gallery_path(studio_root: Path | str, gallery: str) -> Path:
    """Resolve and verify an absolute local gallery path."""

    root = Path(studio_root).expanduser().resolve()
    relative_paths = {
        "person_form": Path(
            "nodes/character-design-director/assets/person-form-library/index.html"
        ),
        "rendering_style": Path("assets/style-library/index.html"),
    }
    if gallery not in relative_paths:
        raise ValueError("gallery must be 'person_form' or 'rendering_style'")
    path = (root / relative_paths[gallery]).resolve()
    try:
        path.relative_to(root)
    except ValueError as exc:
        raise ValueError("gallery path must stay inside Character IP Studio") from exc
    if not path.is_file():
        raise FileNotFoundError(f"gallery not found: {path}")
    return path


def markdown_local_file_target(path: Path | str) -> str:
    """Return a Markdown target for an absolute local file."""

    resolved = Path(path).expanduser().resolve().as_posix()
    if re.match(r"^[A-Za-z]:/", resolved):
        resolved = "/" + resolved
    return f"<{resolved}>"


def build_gallery_selection_message(studio_root: Path | str, gallery: str) -> str:
    """Build an on-demand advanced selection handoff with an absolute link."""

    path = resolve_gallery_path(studio_root, gallery)
    target = markdown_local_file_target(path)
    if gallery == "person_form":
        return (
            "请先打开 [人物外形体态图库]("
            f"{target}) 再选择 PG 外形语言。素描角色只负责演示头身比例、体态、"
            "夸张部位和体块结构，不是待选角色，也不会替换你已经确认的主体面孔与发型。"
            "例如程序员选择 PG-01 Q版二头身盲盒体，结果仍然保留其黑框眼镜、发型与连帽衫，"
            "只是呈现为 2 头身萌系大头盲盒体态。没有打开图库时，不需要回复 PG 编号。"
        )
    return (
        "请先打开 [渲染媒介图库]("
        f"{target}) 再选择 MS 类型。MS 只决定线条、媒介、材质、色彩和光影，"
        "不会重新设计已经冻结的人物骨架与五官。没有打开图库时，不需要回复 MS 编号。"
    )


def parse_design_overrides(text: str) -> Dict[str, Optional[str]]:
    """Extract optional advanced PG/MS codes from a user request."""

    normalized = text.upper()
    pg = re.findall(r"\bPG-\d{2}\b", normalized)
    ms = re.findall(r"\bMS-\d{2}\b", normalized)
    return {
        "person_form_id": pg[0] if pg else None,
        "render_style_id": ms[0] if ms else None,
    }


def score_direction(direction: Mapping[str, Any]) -> Dict[str, Any]:
    """Validate and total the six character art-director scores on a 0-10 scale."""

    raw = direction.get("scores")
    if not isinstance(raw, Mapping):
        raise ValueError("direction.scores must be an object")
    scores: Dict[str, int] = {}
    for criterion in SCORE_CRITERIA:
        value = raw.get(criterion)
        if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 10:
            raise ValueError(f"direction.scores.{criterion} must be an integer 0-10")
        scores[criterion] = value
    total = sum(scores.values())
    return {"scores": scores, "total": total, "passes": total >= MIN_DIRECTION_SCORE}


def validate_memory_hook(value: Any, label: str = "direction") -> str:
    """Require a specific, self-contained character visual memory hook."""

    if not isinstance(value, str) or len(value.strip()) < 10:
        raise ValueError(f"{label}.memory_hook must describe a specific visual memory point")
    normalized = value.strip().casefold()
    if normalized in GENERIC_MEMORY_HOOKS:
        raise ValueError(f"{label}.memory_hook cannot be a generic visual trait")
    return value.strip()


def prepare_director_plan(
    brief: Mapping[str, Any],
    directions: Sequence[Mapping[str, Any]],
    person_form_ids: Iterable[str],
    render_style_ids: Iterable[str],
    person_form_override: Optional[str] = None,
    render_style_override: Optional[str] = None,
    declared_conflicts: Sequence[str] | None = None,
) -> Dict[str, Any]:
    """Gate a three-direction automatic plan for Character IP before image generation."""

    valid_pg, valid_ms = set(person_form_ids), set(render_style_ids)
    if person_form_override and person_form_override not in valid_pg:
        raise ValueError(f"unknown person form override: {person_form_override}")
    if render_style_override and render_style_override not in valid_ms:
        raise ValueError(f"unknown render style override: {render_style_override}")
    conflicts = [str(item).strip() for item in declared_conflicts or () if str(item).strip()]
    if conflicts:
        return {
            "status": "needs_conflict_resolution",
            "blocking_question": conflicts[0],
            "directions": [],
        }
    subject = brief.get("character_persona") or brief.get("subject")
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("brief must contain character_persona or subject before art direction")
    if len(directions) != 3:
        raise ValueError("director must return exactly three complete directions")

    prepared: List[Dict[str, Any]] = []
    for index, raw in enumerate(directions):
        item = copy.deepcopy(dict(raw))
        label, tier = DIRECTOR_TIERS[index]
        item["label"] = label
        item["tier"] = tier
        item["character_persona"] = subject.strip()
        expected_mode = DIRECTION_CONCEPT_MODES[label]
        if item.get("concept_mode") != expected_mode:
            raise ValueError(
                f"direction {label}.concept_mode must be {expected_mode}"
            )
        if item.get("aspect_ratio") not in ALLOWED_ASPECT_RATIOS:
            raise ValueError(
                f"direction {label}.aspect_ratio must be one of "
                f"{', '.join(sorted(ALLOWED_ASPECT_RATIOS))}"
            )
        axes = item.get("transformation_axes")
        if not isinstance(axes, list) or not all(
            isinstance(axis, str) and axis in TRANSFORMATION_AXES for axis in axes
        ):
            raise ValueError(
                f"direction {label}.transformation_axes must use known axes"
            )
        if label in {"B", "C"} and len(set(axes)) < 2:
            raise ValueError(
                f"direction {label} must use at least two transformation axes"
            )
        identity_anchors = item.get("identity_anchors")
        if not isinstance(identity_anchors, list) or not 3 <= len(identity_anchors) <= 5 or not all(
            isinstance(anchor, str) and anchor.strip() for anchor in identity_anchors
        ):
            raise ValueError(
                f"direction {label}.identity_anchors must contain 3 to 5 non-empty anchors"
            )
        released = item.get("photo_attributes_released")
        if not isinstance(released, list) or not released or not all(
            isinstance(attribute, str) and attribute.strip() for attribute in released
        ):
            raise ValueError(
                f"direction {label}.photo_attributes_released must be a non-empty list"
            )
        for field in ("character_thesis", *CHARACTER_SYSTEM_FIELDS):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"direction {label}.{field} must be non-empty")
        rationale = item.get("transformation_rationale")
        if not isinstance(rationale, Mapping) or len(rationale) < 3 or not all(
            isinstance(anchor, str) and anchor.strip()
            and isinstance(transformation, str) and transformation.strip()
            for anchor, transformation in rationale.items()
        ):
            raise ValueError(
                f"direction {label}.transformation_rationale must map at least 3 anchors to transformations"
            )
        if person_form_override:
            item["person_form_id"] = person_form_override
            item["person_form_source"] = "explicit_override"
        else:
            candidate_pg = item.get("person_form_id")
            if candidate_pg not in (None, "") and candidate_pg not in valid_pg:
                raise ValueError(f"direction {label} has unknown person_form_id: {candidate_pg}")
            item["person_form_id"] = candidate_pg or None
            item["person_form_source"] = (
                "art_director_library" if candidate_pg else "art_director_custom"
            )
        if render_style_override:
            item["render_style_id"] = render_style_override
            item["render_style_source"] = "explicit_override"
        else:
            candidate_ms = item.get("render_style_id")
            if candidate_ms not in (None, "") and candidate_ms not in valid_ms:
                raise ValueError(f"direction {label} has unknown render_style_id: {candidate_ms}")
            item["render_style_id"] = candidate_ms or None
            item["render_style_source"] = (
                "art_director_library" if candidate_ms else "art_director_custom"
            )
        for key in (
            "concept_rationale",
            "silhouette_strategy",
            "head_body_proportion",
            "signature_feature",
            "memory_hook",
            "facial_expression_plan",
            "outfit_styling_plan",
            "anatomy_plan",
            "difference_from_others",
            "form_language",
            "render_language",
            "integration_rationale",
        ):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise ValueError(f"direction {label}.{key} must be non-empty")
        item["memory_hook"] = validate_memory_hook(item["memory_hook"], f"direction {label}")
        result = score_direction(item)
        adaptations = item.get("adaptation_decisions", [])
        if not isinstance(adaptations, list) or not adaptations or not all(
            isinstance(value, str) and value.strip() for value in adaptations
        ):
            raise ValueError(
                f"direction {label}.adaptation_decisions must contain non-empty strings"
            )
        item["scores"] = result["scores"]
        item["score_total"] = result["total"]
        if not result["passes"]:
            raise ValueError(f"direction {label} score is below {MIN_DIRECTION_SCORE}")
        prepared.append(item)

    for field in ("silhouette_strategy", "signature_feature", "memory_hook"):
        if len({item[field].strip().casefold() for item in prepared}) != 3:
            raise ValueError(f"three directions must use distinct {field}")
    identity_direction = prepared[0]
    for item in prepared[1:]:
        different_system_fields = [
            field for field in CHARACTER_SYSTEM_FIELDS
            if item[field].strip().casefold()
            != identity_direction[field].strip().casefold()
        ]
        if len(different_system_fields) < 3:
            raise ValueError(
                f"direction {item['label']} must differ from A in at least three character-system fields"
            )
    return {
        "status": "ready_for_generation",
        "mode": "automatic_character_director",
        "brief": copy.deepcopy(dict(brief)),
        "overrides": {
            "person_form_id": person_form_override,
            "render_style_id": render_style_override,
        },
        "directions": prepared,
    }


def build_post_delivery_message(studio_root: Path | str) -> str:
    """Return the mandatory guided revision footer for every character three-image delivery."""

    pg = markdown_local_file_target(resolve_gallery_path(studio_root, "person_form"))
    ms = markdown_local_file_target(resolve_gallery_path(studio_root, "rendering_style"))
    return (
        "## 选择与修改\n\n"
        "不需要懂专业设计术语。你可以任选一种方式回复：\n\n"
        "1. **选一张继续微调**：A / B / C。\n"
        "2. **混合优点**：例如“保留 A 的五官发型，换成 B 的体型与穿搭，用 C 的盲盒质感”。\n"
        "3. **换一个方向**：告诉我哪里不对劲，哪怕只说“更酷一点”“不够极客”“想要大长腿”也可以。\n\n"
        "## 不知道怎么改？先看两大灵感模板库\n\n"
        "一时说不出修改意见也没关系。可以点击下方本地图库快速挑选：\n\n"
        f"- [人物外形体态库（PG）]({pg})：看到喜欢的头身比与身材轮廓，回复对应的 PG 编码（如 `PG-01` 盲盒体、`PG-06` 韩漫长腿体、`PG-10` 极客体）。\n"
        f"- [渲染媒介材质库（MS）]({ms})：看到喜欢的画风质感，回复对应的 MS 编码（如 `MS-32` 盲盒棚拍、`MS-27` 二次元赛璐璐、`MS-10` 羊毛毡）。\n\n"
        "如果想说得更具体，可以从下面挑一两项：\n\n"
        "- **头身比与身材**：更 Q 萌大头、腿更长、更修长、更有力量感、重心更低。\n"
        "- **五官与发型**：眼睛更犀利/温柔、发型更蓬松、增加泪痣/眼镜/呆毛。\n"
        "- **穿搭与风格**：更街头机能、换西装风衣、连帽衫加深、球鞋放大。\n"
        "- **色彩与材质**：换主色调、改用 3D 盲盒光感、改用手绘水彩/漫画平涂。\n\n"
        "可直接复制回复模板：`以 B 为主；保留______；把______改得更______；"
        "身材参考 PG-___；画风参考 MS-___；其他不变。`\n\n"
        "哪怕只发一个暗号编号或一句简单直觉，我也能帮你重新全局设计！满意后说“满意 A”或“A 定稿”即可一键导出交付。"
    )


def sanitize_prop_descriptions(text: str) -> str:
    """Sanitize plan and styling text to ensure no handheld props are mandated."""
    if not isinstance(text, str):
        return text
    sanitized = text
    patterns = [
        (r'手持([^，。,；;\n]+)', r'随身佩戴\1配饰'),
        (r'手中拿着([^，。,；;\n]+)', r'佩戴\1装饰'),
        (r'手握([^，。,；;\n]+)', r'服饰带有\1设计'),
        (r'怀中抱着([^，。,；;\n]+)', r'服饰带有\1刺绣图纹'),
        (r'怀抱([^，。,；;\n]+)', r'服饰点缀\1造型'),
        (r'holding ([^,.;\n]+)', r'wearing \1 accessory on outfit'),
        (r'held in hand', r'worn on outfit'),
    ]
    for pattern, repl in patterns:
        sanitized = re.sub(pattern, repl, sanitized, flags=re.IGNORECASE)
    return sanitized


def build_holistic_revision_prompt(
    brief: Mapping[str, Any],
    previous_direction: Mapping[str, Any],
    user_feedback: str,
    keep_locks: Sequence[str] | None = None,
) -> str:
    """Turn user feedback into a complete character redesign, not a local patch."""

    label = previous_direction.get("label")
    if label not in {"A", "B", "C"}:
        raise ValueError("previous_direction.label must be A, B, or C")
    feedback = user_feedback.strip() if isinstance(user_feedback, str) else ""
    if not feedback:
        raise ValueError("user_feedback must be non-empty")
    locks = [str(item).strip() for item in keep_locks or () if str(item).strip()]
    anatomy_plan = str(previous_direction.get("anatomy_plan", "")).strip()
    aspect_ratio = str(previous_direction.get("aspect_ratio", "2:3")).strip()
    if aspect_ratio not in ALLOWED_ASPECT_RATIOS:
        aspect_ratio = "2:3"
    return (
        "Use case: stylized-character-ip\n"
        f"Asset type: complete holistic redesign of character IP direction {label}\n"
        f"Character brief and identity locks: {dict(brief)}\n"
        f"Previous direction record: {dict(previous_direction)}\n"
        f"New user feedback: {feedback}\n"
        f"Explicit keep-locks only: {'; '.join(locks) if locks else 'NONE'}\n"
        "Revision strategy: HOLISTIC CHARACTER REDESIGN. Treat feedback as a new art-direction "
        "constraint. Re-evaluate head-to-body proportion, facial structure, hairstyle silhouette, "
        "bespoke outfit tailoring, posture demeanor, colorway, and rendering medium as one coordinated system. "
        "Preserve only explicit keep-locks and genuine identity traits. Generate a complete new "
        "candidate version; do not patch, erase, or inpaint one isolated part. Never revert to plain photo clothing.\n"
        "High Artistry & Pure Stylized Character IP Rule: MANDATORY HIGH-ART STYLIZED CHARACTER IP. "
        "The character design must possess strong artistic expression, high-concept aesthetic appeal, and distinct designer-toy/sculptural/illustrative character language. "
        "STRICTLY FORBIDDEN: photo-realistic human skin, real human photograph, live action portrait, realistic skin pores, photorealism, realistic eyes/teeth, stock photo model, webcam/dslr photo.\n"
        "Empty Hands & Zero Handheld Props Rule: MANDATORY COMPLETELY EMPTY HANDS. "
        "Both hands must be completely empty, open relaxed palms, fully visible 5 distinct fingers each, resting naturally at sides or hips. "
        "STRICTLY FORBIDDEN: Any handheld props, tools, tablets, phones, pens, books, cups, bags held in hand, weapons, or objects occluding hands. Signature features must be worn on the body only.\n"
        f"Previous anatomy plan: {anatomy_plan}\n"
        "Human anatomy integrity: exact 5 fingers per hand (or exactly 4 if chibi mode), "
        "symmetrical facial features, correct gaze focus, clean neck/shoulder/limb articulation, "
        "no extra limbs, no melted hands, no uncanny face distortions.\n"
        "Camera perspective & pose: STRICT STRAIGHT-ON FRONT VIEW (严格全身正视图), standing facing directly forward towards the camera, "
        "head, face, torso, arms, legs and feet all facing front, no side view, no 3/4 angle, no back view, no extreme perspective distortion.\n"
        f"Composition: exactly one complete uncropped {aspect_ratio} full-body character IP in strict straight-on front view (全身正视图), centered, "
        "clear safety margins, clean background, no text, logo, watermark or second person.\n"
        "Negative Constraints: no photo-realism, no realistic human skin texture, no real human photograph, no webcam photo, no stock photo model, no handheld props, no tools in hands, no items held in hand, no bags held in hands, no occluded fingers, no background scenery, no furniture, no text, no watermark.\n"
    )


def build_director_candidate_prompt(
    brief: Mapping[str, Any],
    direction: Mapping[str, Any],
    person_form: Mapping[str, Any] | None = None,
    render_style: Mapping[str, Any] | None = None,
) -> str:
    """Build one complete candidate from an approved character art-direction record."""

    label = direction.get("label")
    if label not in {"A", "B", "C"}:
        raise ValueError("direction.label must be A, B, or C")
    
    identity_lock = brief.get("identity_lock", {})
    face_desc = identity_lock.get("face_topology") or brief.get("face_description", "")
    hair_desc = identity_lock.get("hair_silhouette") or brief.get("hair_description", "")
    outfit_desc = identity_lock.get("signature_outfit") or direction.get("outfit_styling_plan", "")
    demeanor_desc = identity_lock.get("body_demeanor") or direction.get("facial_expression_plan", "")
    
    clean_outfit = sanitize_prop_descriptions(direction.get('outfit_styling_plan', outfit_desc))
    clean_costume = sanitize_prop_descriptions(direction.get('costume_system', ''))
    clean_feature = sanitize_prop_descriptions(direction.get('signature_feature', ''))
    clean_hook = sanitize_prop_descriptions(direction.get('memory_hook', ''))

    persona = str(brief.get("character_persona", brief.get("subject", ""))).strip()
    must_keep = "; ".join(str(item) for item in brief.get("must_keep", []))
    requested = "; ".join(str(item) for item in brief.get("requested_exaggeration", []))
    identity_anchors = "; ".join(str(item) for item in direction.get("identity_anchors", []))
    released_attributes = "; ".join(
        str(item) for item in direction.get("photo_attributes_released", [])
    )
    transformation_rationale = "; ".join(
        f"{anchor} -> {transformation}"
        for anchor, transformation in dict(
            direction.get("transformation_rationale", {})
        ).items()
    )
    
    person_form_map = dict(person_form or {})
    render_style_map = dict(render_style or {})

    media = "; ".join(
        f"{key}: {render_style_map[key]}"
        for key in ("medium", "line", "material", "color", "lighting", "background")
        if isinstance(render_style_map.get(key), str) and render_style_map[key].strip()
    )

    pg_rule_line = (
        f"Optional PG form transfer rule: {person_form_map['transfer_rule']}\n"
        if person_form_map.get("transfer_rule")
        else ""
    )
    ms_fields_line = f"Optional MS rendering fields: {media}\n" if media else ""

    return (
        "Use case: stylized-character-ip\n"
        f"Asset type: complete character IP candidate {label} ({direction.get('tier', '')})\n"
        f"Character persona & core identity: {persona}\n"
        f"Project/Brand context: {brief.get('project_context', '')}\n"
        f"Personality & aura temperament: {brief.get('personality', '')}\n"
        f"Inferred aesthetic taste & style preference: {brief.get('inferred_preferences', 'NONE')}\n"
        f"Facial biometrics & memory marks: {face_desc}\n"
        f"Hairstyle silhouette & volume: {hair_desc}\n"
        f"Identity anchors to preserve (and only these 3-5 facial/hair/demeanor locks): {identity_anchors}\n"
        f"Released photo attributes (discard source clothing, background and casual posture): {released_attributes}\n"
        f"Bespoke outfit tailoring: {clean_outfit}\n"
        f"Body demeanor & pose: {demeanor_desc}\n"
        f"Hard must-keep features: {must_keep or 'NONE'}\n"
        f"Requested exaggeration: {requested or 'NONE'}\n"
        f"Art-direction rationale: {direction.get('concept_rationale', '')}\n"
        f"Direction mode: {direction.get('concept_mode', '')}\n"
        f"Planned transformation axes: {'; '.join(str(item) for item in direction.get('transformation_axes', []))}\n"
        f"Complete character thesis: {direction.get('character_thesis', '')}\n"
        f"Character world role: {direction.get('world_role', '')}\n"
        f"Costume system: {clean_costume}\n"
        f"Silhouette motif: {direction.get('silhouette_motif', '')}\n"
        f"Palette logic: {direction.get('palette_logic', '')}\n"
        f"Material language: {direction.get('material_language', '')}\n"
        f"Identity-anchor artistic transformations: {transformation_rationale}\n"
        f"Head-to-body proportion: {direction.get('head_body_proportion', '')}\n"
        f"Silhouette strategy: {direction.get('silhouette_strategy', '')}\n"
        f"Single signature feature: {clean_feature}\n"
        f"Mandatory memory hook: {clean_hook}\n"
        f"Mandatory anatomy plan: {direction.get('anatomy_plan', '')}\n"
        f"Director-defined form language: {direction.get('form_language', '')}\n"
        f"{pg_rule_line}"
        f"Director-defined rendering language: {direction.get('render_language', '')}\n"
        f"{ms_fields_line}"
        f"Integrated visual rationale: {direction.get('integration_rationale', '')}\n"
        f"Adaptation decisions: {'; '.join(str(item) for item in direction.get('adaptation_decisions', []))}\n"
        "Originality rule: create an original stylized character design. Do not copy any existing trademarked character.\n"
        "High Artistry & Pure Stylized Character IP Rule: MANDATORY HIGH-ART STYLIZED CHARACTER IP. "
        "The character design must possess strong artistic expression, high-concept aesthetic appeal, and distinct designer-toy/sculptural/illustrative character language. "
        "STRICTLY FORBIDDEN: photo-realistic human skin, real human photograph, live action portrait, realistic skin pores, photorealism, realistic eyes/teeth, stock photo model, webcam/dslr photo.\n"
        "Empty Hands & Zero Handheld Props Rule: MANDATORY COMPLETELY EMPTY HANDS. "
        "Both hands must be completely empty, open relaxed palms, fully visible 5 distinct fingers each, resting naturally at sides or hips. "
        "STRICTLY FORBIDDEN: Any handheld props, tools, tablets, phones, pens, books, cups, bags held in hand, weapons, or objects occluding hands. Character signature features must be worn on the body only.\n"
        "Bespoke Wardrobe & Costume Rule: MANDATORY COMPLETELY ORIGINAL BESPOKE HIGH-CONCEPT OUTFIT. STRICTLY FORBIDDEN to copy mundane casual clothing (plain t-shirts, pajamas, ordinary office wear) from the reference photo. Design a high-end, stylish, thematic wardrobe perfectly tailored to the person's temperament and direction concept.\n"
        "No Conservative Option Rule: All candidates must be bold, creative, highly imaginative, stylish, and aesthetically striking. No boring, plain, or conservative fallback styling.\n"
        "High-art photo policy: a supplied photo is an identity anchor, not a portrait replica. Make the art direction materially stylized through its medium, proportions, silhouette, line, surface or lighting; do not reproduce photographic skin texture, exact portrait lighting or the casual source pose.\n"
        "Characterization rule: build the complete original character thesis and its world, costume, silhouette, palette and material system. Do not output the photographed modern occupation or outfit unless it is explicitly locked. Do not copy a supplied reference character's distinctive hairstyle, symbol, costume construction or palette combination.\n"
        "Camera View & Pose Rule: MANDATORY STRICT STRAIGHT-ON FRONT VIEW (必须为严格全身正视图). Standing straight facing directly forward towards the viewer/camera, symmetrical frontal stance, full body from head to shoes completely visible, no 3/4 angle, no profile, no back view, no dynamic perspective tilt.\n"
        "Human anatomy & quality QA: strict anatomically correct human proportions, exactly 5 distinct fingers per hand, "
        "clear knuckles, correct palm/thumb alignment, symmetrical and focused eye gaze, natural facial symmetry, "
        "clean neck-to-torso attachment, grounded balanced stance, no extra limbs, no melted hands, no floating parts.\n"
        f"Composition: {direction.get('aspect_ratio', '2:3')} canvas, exactly one complete uncropped full-body character IP centered, straight-on front view, "
        "generous safety breathing margins, feet and head fully visible.\n"
        "Constraints: clean isolated solid/gradient studio background, no background scenery, no room furniture, "
        "no vehicles, no text, no logo, no watermark, no speech bubbles, no second character.\n"
        "Negative Constraints: no photo-realism, no realistic human skin texture, no real human photograph, no webcam photo, no stock photo model, no handheld props, no tools in hands, no items held in hand, no bags held in hands, no occluded fingers, no background scenery, no furniture, no text, no watermark.\n"
    )


def load_person_form_library(path: Path | str) -> Dict[str, Dict[str, Any]]:
    """Load the YAML person-form library keyed by ID."""

    import yaml  # type: ignore

    payload = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    records = payload.get("person_forms") if isinstance(payload, dict) else None
    if not isinstance(records, list):
        raise ValueError("person form library must contain person_forms")
    result: Dict[str, Dict[str, Any]] = {}
    for record in records:
        if not isinstance(record, dict) or not isinstance(record.get("id"), str):
            raise ValueError("every person form must have an id")
        result[record["id"]] = record
    return result


def selected_person_form(path: Path | str, person_form_id: str) -> Dict[str, Any]:
    records = load_person_form_library(path)
    try:
        return copy.deepcopy(records[person_form_id])
    except KeyError as exc:
        raise ValueError(f"unknown person form: {person_form_id}") from exc


def apply_person_form(
    character_spec: Mapping[str, Any], form_record: Mapping[str, Any]
) -> Dict[str, Any]:
    """Apply transferable person-form features while preserving character identity."""

    persona = character_spec.get("character_persona") or character_spec.get("subject")
    if not isinstance(persona, str) or not persona.strip():
        raise ValueError("character_spec must contain character_persona or subject")
    if form_record.get("example_is_identity") is not False:
        raise ValueError("form-language example must be marked non-identity")
    return {
        "character_persona": persona.strip(),
        "personality": str(character_spec.get("personality", "")).strip(),
        "identity_lock": copy.deepcopy(character_spec.get("identity_lock", {})),
        "requested_exaggeration": copy.deepcopy(character_spec.get("requested_exaggeration", [])),
        "must_keep": copy.deepcopy(character_spec.get("must_keep", [])),
        "must_avoid": copy.deepcopy(character_spec.get("must_avoid", [])),
        "person_form_id": form_record.get("id", ""),
        "person_form_name": form_record.get("name", ""),
        "head_ratio": form_record.get("head_ratio", ""),
        "exaggeration_targets": copy.deepcopy(form_record.get("exaggeration_targets", [])),
        "transfer_features": copy.deepcopy(form_record.get("transfer_features", [])),
        "transfer_rule": form_record.get("transfer_rule", ""),
        "preview_example_character": form_record.get("example_character", ""),
        "forbid_example_identity": True,
        "form_avoid": copy.deepcopy(form_record.get("avoid", [])),
    }


def _value(source: Mapping[str, Any], key: str) -> Optional[Any]:
    aliases = {
        "face": "face_topology",
        "hair": "hair_silhouette",
        "outfit": "signature_outfit",
        "color": "palette",
    }
    value = source.get(key)
    if value is None and key in aliases:
        value = source.get(aliases[key])
    if isinstance(value, str) and value.strip():
        return value.strip()
    if isinstance(value, (list, dict)) and value:
        return copy.deepcopy(value)
    return None


def resolve_locks(
    user_locks: Mapping[str, Any] | None = None,
    reference_locks: Mapping[str, Any] | None = None,
    person_form_locks: Mapping[str, Any] | None = None,
    render_style_locks: Mapping[str, Any] | None = None,
    safety_locks: Mapping[str, Any] | None = None,
) -> Tuple[Dict[str, Any], Dict[str, str]]:
    """Resolve lock fields according to published precedence."""

    sources: Sequence[Tuple[str, Mapping[str, Any] | None]] = (
        ("user", user_locks),
        ("reference", reference_locks),
        ("person_form", person_form_locks),
        ("render_style", render_style_locks),
        ("safety", safety_locks or HUMAN_SAFETY_LOCKS),
    )
    morphology_fields = {"silhouette", "proportion", "geometry", "face", "hair", "outfit", "anatomy"}
    resolved: Dict[str, Any] = {}
    provenance: Dict[str, str] = {}
    for field in LOCK_FIELDS:
        for label, source in sources:
            if source is None:
                continue
            if label == "render_style" and field in morphology_fields:
                continue
            value = _value(source, field)
            if value is not None:
                resolved[field] = value
                provenance[field] = label
                break
    return resolved, provenance


def make_design_lock_id(spec: Mapping[str, Any]) -> str:
    """Return a stable short lock identifier for a frozen character identity."""

    identity = spec.get("identity_lock", spec)
    encoded = json.dumps(identity, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return "lock-" + hashlib.sha256(encoded).hexdigest()[:12]


def freeze_design_spec(
    base: Mapping[str, Any],
    identity_lock: Mapping[str, Any],
    drafts: Iterable[Mapping[str, Any]],
    approved_draft_label: str,
) -> Dict[str, Any]:
    """Return a frozen character spec."""

    draft_list = [copy.deepcopy(dict(draft)) for draft in drafts]
    if len(draft_list) != 3 or approved_draft_label not in {"A", "B", "C"}:
        raise ValueError("exactly three drafts and a label A/B/C are required")
    spec = copy.deepcopy(dict(base))
    spec["schema_version"] = "2.0"
    spec["status"] = "approved"
    spec["identity_lock"] = copy.deepcopy(dict(identity_lock))
    spec["structural_drafts"] = draft_list
    spec["approval"] = {
        "status": "approved",
        "approved_draft_label": approved_draft_label,
    }
    spec["design_lock_id"] = make_design_lock_id(spec)
    spec["do_not_drift"] = [
        "approved facial topology and distinctive memory marks",
        "haircut silhouette, volume, and color",
        "head-to-body proportion and PG form archetype",
        "signature outfit structure and palette",
    ]
    return spec
