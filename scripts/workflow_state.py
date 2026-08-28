"""Fixed output contracts for the modular character IP workflow."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


_OUTPUT_CONTRACT_FIELDS = frozenset(
    {"label", "type", "count", "aspect_ratio", "complete_full_body"}
)

ADAPTIVE_ASPECT_RATIO = "direction_selected"

FORBIDDEN_OUTPUT_TYPES = frozenset(
    {
        "anchor",
        "anchor_image",
        "anchor-image",
        "turnaround",
        "turnaround_sheet",
        "turnaround-sheet",
        "three_view",
        "three-view",
        "avatar",
        "avatar_image",
        "avatar-image",
        "expression",
        "expression_sheet",
        "expression-sheet",
        "expression_grid",
        "expression-grid",
        "sticker",
        "sticker_pack",
        "sticker-pack",
        "intro",
        "intro_animation",
        "intro-animation",
        "wallpaper",
        "derivative",
        "asset_pack",
        "asset-pack",
    }
)


def _normalise_output_type(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"[^a-z0-9]+", "_", value.casefold()).strip("_")


def _is_forbidden_output_type(value: Any) -> bool:
    normalised = _normalise_output_type(value)
    if not normalised:
        return False
    forbidden = {
        _normalise_output_type(item) for item in FORBIDDEN_OUTPUT_TYPES
    }
    if normalised in forbidden:
        return True
    return any(
        token in normalised
        for token in (
            "anchor",
            "turnaround",
            "three_view",
            "avatar",
            "expression",
            "sticker",
            "wallpaper",
            "derivative",
            "asset_pack",
            "intro",
        )
    )


def build_default_output_contract() -> List[Dict[str, Any]]:
    """Return the automatic first-pass contract: A/B/C only."""
    return [
        {
            "label": label,
            "type": "ip_candidate",
            "count": 1,
            "aspect_ratio": ADAPTIVE_ASPECT_RATIO,
            "complete_full_body": True,
        }
        for label in ("A", "B", "C")
    ]


def build_revision_output_contract(label: str) -> List[Dict[str, Any]]:
    if label not in {"A", "B", "C"}:
        raise ValueError("revision label must be A, B, or C")
    return [{
        "label": label,
        "type": "ip_candidate_revision",
        "count": 1,
        "aspect_ratio": ADAPTIVE_ASPECT_RATIO,
        "complete_full_body": True,
    }]


def validate_output_contract(contract: Any, *, revision: bool = False) -> List[str]:
    if not isinstance(contract, list):
        return ["output contract must be a list"]
    errors: List[str] = []
    labels: List[str] = []
    expected_type = "ip_candidate_revision" if revision else "ip_candidate"
    for index, item in enumerate(contract):
        if not isinstance(item, dict):
            errors.append(f"item {index} must be a record")
            continue
        labels.append(item.get("label"))
        output_type = item.get("type")
        if _is_forbidden_output_type(output_type):
            errors.append(f"unsupported output type: {output_type}")
        if output_type != expected_type:
            errors.append(f"item {index} type must be {expected_type}")
        extra_fields = set(item) - _OUTPUT_CONTRACT_FIELDS
        if extra_fields:
            errors.append(
                f"item {index} contains unsupported fields: "
                f"{', '.join(sorted(extra_fields))}"
            )
        if item.get("count") != 1:
            errors.append(f"item {index} count must be 1")
        if item.get("aspect_ratio") != ADAPTIVE_ASPECT_RATIO:
            errors.append(
                f"item {index} aspect_ratio must be {ADAPTIVE_ASPECT_RATIO}"
            )
        if item.get("complete_full_body") is not True:
            errors.append(f"item {index} complete_full_body must be true")
    if revision:
        if len(contract) != 1 or len(labels) != 1 or labels[0] not in {"A", "B", "C"}:
            errors.append("revision output must contain exactly one A/B/C label")
    elif labels != ["A", "B", "C"]:
        errors.append("initial output labels must be exactly A, B, C")
    return errors
